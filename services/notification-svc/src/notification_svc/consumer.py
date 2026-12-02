"""RabbitMQ consumer (pika BlockingConnection): topology, reconnect, ack/nack.

All message logic lives in Handler; this file only talks to RabbitMQ.
"""

import logging
import threading
from collections.abc import Callable
from typing import Any

import pika
import pika.exceptions

from notification_svc.handler import Handler, Outcome

EXCHANGE = "matinee.events"  # declared the same way by booking-svc
ROUTING_KEY = "booking.confirmed"
QUEUE = "notification.booking-confirmed"
DLX = "matinee.dlx"
DLQ = "notification.booking-confirmed.dlq"
DELIVERY_LIMIT = 5  # RabbitMQ dead-letters a message returned more often than this

RETRY_DELAY_SECONDS = 2.0  # pause before putting a failed message back
MIN_BACKOFF_SECONDS = 1.0
MAX_BACKOFF_SECONDS = 30.0
POLL_SECONDS = 1.0  # how often the consume loop checks for a stop request

logger = logging.getLogger("notification_svc")


def declare_topology(channel: Any) -> None:
    """Create the exchanges, queues and bindings. Declaring is idempotent: an
    object that already exists with the same settings is left as it is; one with
    different settings makes RabbitMQ close the channel (PRECONDITION_FAILED)."""
    # Same arguments as booking-svc: durable topic, not auto-deleted.
    channel.exchange_declare(EXCHANGE, exchange_type="topic", durable=True)
    # Dead-lettered messages keep their routing key (booking.confirmed).
    channel.exchange_declare(DLX, exchange_type="topic", durable=True)
    channel.queue_declare(DLQ, durable=True)
    channel.queue_bind(DLQ, DLX, routing_key=ROUTING_KEY)
    # A quorum queue counts how often each message was returned, which is what
    # makes x-delivery-limit possible; classic queues can't do that.
    channel.queue_declare(
        QUEUE,
        durable=True,
        arguments={
            "x-queue-type": "quorum",
            "x-dead-letter-exchange": DLX,
            "x-delivery-limit": DELIVERY_LIMIT,
        },
    )
    channel.queue_bind(QUEUE, EXCHANGE, routing_key=ROUTING_KEY)


def handle_delivery(
    channel: Any,
    delivery_tag: int,
    body: bytes,
    handler: Handler,
    sleep: Callable[[float], None],
    retry_delay: float = RETRY_DELAY_SECONDS,
) -> None:
    """Run the handler and answer RabbitMQ. Separate from Consumer so tests can
    pass a fake channel."""
    outcome = handler.handle(body)
    if outcome is Outcome.ACK:
        channel.basic_ack(delivery_tag)
    elif outcome is Outcome.REJECT:
        channel.basic_reject(delivery_tag, requeue=False)  # → DLX → DLQ
    else:
        # Wait a little, so a short SMTP outage doesn't use up all deliveries
        # within milliseconds. After DELIVERY_LIMIT returns RabbitMQ moves the
        # message to the DLQ by itself.
        # basic_reject, not basic_nack: since RabbitMQ 4.3 a nack with requeue
        # does not count towards x-delivery-limit, so the message would be
        # retried forever; a reject with requeue does count (ADR-040).
        sleep(retry_delay)
        channel.basic_reject(delivery_tag, requeue=True)


class Consumer:
    def __init__(
        self,
        url: str,
        handler: Handler,
        stop: threading.Event,
        retry_delay: float = RETRY_DELAY_SECONDS,
    ) -> None:
        self.params = pika.URLParameters(url)
        self.params.client_properties = {"connection_name": "notification-svc"}  # RabbitMQ UI
        self.handler = handler
        self.stop = stop
        self.retry_delay = retry_delay
        self._ready = threading.Event()  # read by the HTTP thread for /readyz

    def is_ready(self) -> bool:
        return self._ready.is_set()

    def run(self) -> None:
        """Consume until `stop` is set. If RabbitMQ is down or the connection
        drops, wait 1 s, 2 s, 4 s … up to 30 s and connect again."""
        backoff = MIN_BACKOFF_SECONDS
        while not self.stop.is_set():
            connection = None
            try:
                connection = pika.BlockingConnection(self.params)
                channel = connection.channel()
                declare_topology(channel)
                channel.basic_qos(prefetch_count=1)  # one unacked message at a time
                tag = channel.basic_consume(QUEUE, self._on_message)  # manual ack
                self._ready.set()
                backoff = MIN_BACKOFF_SECONDS
                logger.info("consuming", extra={"fields": {"queue": QUEUE}})

                # Message callbacks run inside process_data_events. Returning
                # every second lets us notice a stop request; a message being
                # handled is always finished first.
                while not self.stop.is_set():
                    connection.process_data_events(time_limit=POLL_SECONDS)
                channel.basic_cancel(tag)  # stop deliveries before closing
            except (pika.exceptions.AMQPError, OSError) as err:
                if self.stop.is_set():
                    break
                logger.warning(
                    "rabbitmq unavailable, will reconnect",
                    extra={"fields": {"error": repr(err), "retry_in_s": backoff}},
                )
                self._ready.clear()
                self.stop.wait(backoff)  # returns at once on shutdown
                backoff = min(backoff * 2, MAX_BACKOFF_SECONDS)
            finally:
                self._ready.clear()
                if connection is not None and connection.is_open:
                    try:
                        connection.close()
                    except pika.exceptions.AMQPError, OSError:
                        pass  # already broken; nothing left to close

    def _on_message(self, channel: Any, method: Any, _properties: Any, body: bytes) -> None:
        # connection.sleep keeps answering RabbitMQ heartbeats while it waits.
        handle_delivery(
            channel,
            method.delivery_tag,
            body,
            self.handler,
            channel.connection.sleep,
            self.retry_delay,
        )
