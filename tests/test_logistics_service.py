from logistics_service import ProofOfDelivery, ShipmentEvent, ShipmentRequest, record_shipment


class RecordingClient:
    def __init__(self):
        self.captured = []

    def ingest_log(self, event):
        raise ValueError("carrier event rejected")

    def capture_exception(self, payload):
        self.captured.append(payload)
        return {}


def test_carrier_rejection_becomes_an_auditable_exception():
    request = ShipmentRequest(
        "SHP-9",
        "Osaka",
        ShipmentEvent("SHP-9", "arrived", "Osaka", "2026-01-01T00:00:00+00:00", None),
    )
    client = RecordingClient()

    result = record_shipment(client, request)

    assert result["status"] == "exception_captured"
    assert client.captured[0]["context"] == {"shipment_id": "SHP-9", "event_type": "arrived"}
