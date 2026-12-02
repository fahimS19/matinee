"""What to do with one message. Knows nothing about pika, so tests use fakes.

The consumer turns the Outcome into an ack, a reject or a nack.
"""

import logging
from collections import OrderedDict
from enum import Enum

from notification_svc.event import InvalidEvent, parse_event
from notification_svc.metrics import Metrics
from notification_svc.sender import Sender, SendError
from notification_svc.ticket import mask_email

DEFAULT_SEEN_LIMIT = 10_000

logger = logging.getLogger("notification_svc")


class Outcome(Enum):
    ACK = "ack"  # done (sent, or already sent before)
    REJECT = "reject"  # can never work: dead-letter it now
    RETRY = "retry"  # may work later: put it back in the queue


class SeenEvents:
    """eventIds already handled, newest last, at most `limit` of them.

    Kept in memory only: after a restart an event that RabbitMQ redelivers (for
    example because the pod stopped between sending and acking) is emailed once
    more. Delivery is at-least-once anyway (ADR-038), so this is accepted.
    """

    def __init__(self, limit: int = DEFAULT_SEEN_LIMIT) -> None:
        self.limit = limit
        self._ids: OrderedDict[str, None] = OrderedDict()  # an ordered set

    def __contains__(self, event_id: str) -> bool:
        return event_id in self._ids

    def add(self, event_id: str) -> None:
        self._ids[event_id] = None
        if len(self._ids) > self.limit:
            self._ids.popitem(last=False)  # forget the oldest


class Handler:
    def __init__(self, sender: Sender, metrics: Metrics, seen: SeenEvents) -> None:
        self.sender = sender
        self.metrics = metrics
        self.seen = seen

    def handle(self, body: bytes) -> Outcome:
        try:
            event = parse_event(body)
        except InvalidEvent as err:
            logger.warning("event rejected", extra={"fields": {"reason": str(err)}})
            self.metrics.count_notification("rejected")
            return Outcome.REJECT

        fields = {"event_id": event.event_id, "booking_id": event.booking_id}
        if event.event_id in self.seen:
            logger.info("duplicate event, already sent", extra={"fields": fields})
            self.metrics.count_notification("duplicate")
            return Outcome.ACK

        try:
            self.sender.send(event)
        except SendError as err:
            logger.warning(
                "e-ticket send failed, will retry", extra={"fields": fields | {"error": str(err)}}
            )
            self.metrics.count_notification("failed")
            return Outcome.RETRY

        self.seen.add(event.event_id)
        logger.info("e-ticket sent", extra={"fields": fields | {"to": mask_email(event.email)}})
        self.metrics.count_notification("sent")
        return Outcome.ACK
