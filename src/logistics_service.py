"""A shipment workflow with delivery evidence and exception handling."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

from infrai_client import InfraiClient


@dataclass(frozen=True)
class ProofOfDelivery:
    object_name: str
    content_type: str
    sha256: str


@dataclass(frozen=True)
class ShipmentEvent:
    shipment_id: str
    event_type: str
    location: str
    occurred_at: str
    proof: ProofOfDelivery | None = None


@dataclass(frozen=True)
class ShipmentRequest:
    shipment_id: str
    destination: str
    event: ShipmentEvent


def record_shipment(client: InfraiClient, request: ShipmentRequest) -> dict:
    """Ingest one event and make the exception path visible to the caller."""
    event = asdict(request.event)
    event["shipment_id"] = request.shipment_id
    event["destination"] = request.destination
    event["message"] = f"Shipment {request.shipment_id} {request.event.event_type}"
    event["level"] = "info"
    event["event_id"] = hashlib.sha256(json.dumps(event, sort_keys=True).encode()).hexdigest()
    try:
        result = client.ingest_log(event)
        return {"status": "recorded", "event_id": event["event_id"], "data": result}
    except Exception as exc:
        client.capture_exception({
            "title": "shipment event rejected",
            "message": str(exc),
            "level": "error",
            "exception": type(exc).__name__,
            "context": {"shipment_id": request.shipment_id, "event_type": request.event.event_type},
        })
        return {"status": "exception_captured", "event_id": event["event_id"]}


def delivered_request(shipment_id: str, destination: str, document: bytes) -> ShipmentRequest:
    """Build a deterministic delivery event from a proof-of-delivery file."""
    proof = ProofOfDelivery(
        object_name=f"{shipment_id}.pod.pdf",
        content_type="application/pdf",
        sha256=hashlib.sha256(document).hexdigest(),
    )
    event = ShipmentEvent(
        shipment_id=shipment_id,
        event_type="delivered",
        location=destination,
        occurred_at=datetime.now(timezone.utc).isoformat(),
        proof=proof,
    )
    return ShipmentRequest(shipment_id, destination, event)


def search_shipment(client: InfraiClient, shipment_id: str) -> dict:
    return client.search_logs(shipment_id)


if __name__ == "__main__":
    client = InfraiClient.from_environment()
    print(client.whoami())
    request = delivered_request("SHP-1007", "Rotterdam", b"signed delivery receipt")
    print(record_shipment(client, request))
    print(search_shipment(client, request.shipment_id))
