"""Integration tests against a real RabbitMQ, skipped unless TEST_RABBITMQ_URL is set.

They use the real queue names and purge both queues first, so run them while
notification-svc is stopped and nothing in those queues is needed.
"""

import json
import os
import threading
import time
import uuid

import pika
import pytest

from notification_svc.consumer import DLQ, EXCHANGE, QUEUE, ROUTING_KEY, Consumer, declare_topology
from notification_svc.handler import Handler, SeenEvents
from notification_svc.metrics import Metrics
from notification_svc.sender import SendError

URL = os.environ.get("TEST_RABBITMQ_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_RABBITMQ_URL not set")


class RecordingSender:
    def __init__(self, fail: bool = False) -> None:
        self.sent: list[str] = []
        self.attempts = 0
        self.fail = fail

    def send(self, event) -> None:
        self.attempts += 1
        if self.fail:
            raise SendError("SMTP down (test)")
        self.sent.append(event.event_id)


def event_body(event_id: str) -> bytes:
    return json.dumps(
        {
            "eventId": event_id,
            "eventType": "booking.confirmed",
            "occurredAt": "2026-12-10T06:00:00Z",
            "bookingId": str(uuid.uuid4()),
            "userId": str(uuid.uuid4()),
            "email": "test@example.com",
            "movieTitle": "Integration",
            "showStartsAt": "2026-12-10T18:00:00+06:00",
            "seats": ["A1"],
            "amountCents": 50000,
            "currency": "BDT",
        }
    ).encode()


@pytest.fixture
def channel():
    connection = pika.BlockingConnection(pika.URLParameters(URL))
    ch = connection.channel()
    declare_topology(ch)
    ch.queue_purge(QUEUE)
    ch.queue_purge(DLQ)
    yield ch
    connection.close()


def publish(ch, body: bytes) -> None:
    ch.basic_publish(
        EXCHANGE,
        ROUTING_KEY,
        body,
        pika.BasicProperties(content_type="application/json", delivery_mode=2),
    )


def ready_count(ch, queue: str) -> int:
    return ch.queue_declare(queue, passive=True).method.message_count


def wait_for(condition, seconds: float = 30) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.2)
    return False


def start_consumer(sender: RecordingSender, retry_delay: float = 2.0):
    stop = threading.Event()
    consumer = Consumer(URL, Handler(sender, Metrics(), SeenEvents()), stop, retry_delay)
    thread = threading.Thread(target=consumer.run, daemon=True)
    thread.start()
    assert wait_for(consumer.is_ready, 10), "consumer did not connect"
    return stop, thread


def test_published_event_is_consumed_and_acked(channel) -> None:
    sender = RecordingSender()
    stop, thread = start_consumer(sender)
    try:
        event_id = str(uuid.uuid4())
        publish(channel, event_body(event_id))
        assert wait_for(lambda: sender.sent == [event_id])
    finally:
        stop.set()
        thread.join(10)
    # Acked: nothing is back in the queue after the consumer disconnected.
    assert ready_count(channel, QUEUE) == 0
    assert ready_count(channel, DLQ) == 0


def test_poison_message_goes_to_the_dlq(channel) -> None:
    sender = RecordingSender()
    stop, thread = start_consumer(sender)
    try:
        publish(channel, b"this is not json")
        assert wait_for(lambda: ready_count(channel, DLQ) == 1)
    finally:
        stop.set()
        thread.join(10)
    method, props, body = channel.basic_get(DLQ, auto_ack=True)
    assert body == b"this is not json"
    assert props.headers["x-death"][0]["reason"] == "rejected"
    assert sender.attempts == 0
    assert ready_count(channel, QUEUE) == 0


def test_failing_send_is_retried_then_dead_lettered(channel) -> None:
    sender = RecordingSender(fail=True)
    stop, thread = start_consumer(sender, retry_delay=0.1)
    try:
        publish(channel, event_body(str(uuid.uuid4())))
        assert wait_for(lambda: ready_count(channel, DLQ) == 1)
    finally:
        stop.set()
        thread.join(10)
    _, props, _ = channel.basic_get(DLQ, auto_ack=True)
    assert props.headers["x-death"][0]["reason"] == "delivery_limit"
    # First delivery + 5 returns allowed by x-delivery-limit 5.
    assert sender.attempts == 6
