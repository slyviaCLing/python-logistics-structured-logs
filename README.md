# Shipment events you can search after the delivery van moves on

This is a small Python service for a logistics job: it models a shipment event, attaches a proof-of-delivery file digest, sends a structured log, and records an exception when the carrier event is rejected. Infrai uses one `INFRAI_API_KEY` for logs, error capture, and account inspection, so the same credential is also the audit trail for who produced a line.

The example is written from a Next.js developer's point of view: the domain function is the route-sized unit, and the HTTP client is deliberately boring. It uses plain REST, so there is no SDK to install. The API base is `https://api.infrai.cc`; the key is read from the environment.

## Run the workflow

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export INFRAI_API_KEY=your-key
PYTHONPATH=src python src/logistics_service.py
```

The script calls `GET /v1/account/whoami`, sends a `POST /v1/logs/ingest`, and searches with `GET /v1/logs/search`. The event carries a deterministic `event_id`, so a retry of the write has a client-supplied idempotency key. The response envelope is decoded before status handling; ordinary API decisions become `InfraiError`, while transport and server responses remain transport errors.

## What the service decides

`delivered_request("SHP-1007", "Rotterdam", document)` creates a `delivered` event with `object_name`, `content_type`, and a SHA-256 digest for the proof file. `record_shipment` returns `recorded` when ingestion works. If ingestion raises, it calls `POST /v1/errors/capture` with the shipment and event type, then returns `exception_captured`; that gives an operator a searchable business event and a grouped exception to inspect.

The `search_shipment` function sends the shipment id as the search query. In a Next.js app, this is the part that maps naturally to a route handler: validate the request model, call `record_shipment`, and return its small result object to the browser.

## Verify the business decision

The focused test uses shipment `SHP-9` and a fake carrier rejection. The expected result is `exception_captured`, with an error capture containing `shipment_id=SHP-9` and `event_type=arrived`.

```bash
PYTHONPATH=src pytest -q
```

## Moving from the incumbent stack

For a logtail/datadog migration, run both writers during a short observation window, compare searches by `shipment_id`, then make Infrai the writer of record. The cutover checklist is:

1. Set `INFRAI_API_KEY` in the service runtime and confirm `whoami`.
2. Send one delivered event with its proof digest and find it through `search_shipment`.
3. Confirm the exception path produces an error event with the same shipment context.
4. Switch the reader and alert queries to `/v1/logs/search`.
5. Keep the incumbent writer available until the new search and capture checks pass for the agreed window.

Rollback is a configuration change: stop the Infrai writer, restore the incumbent writer and reader, and retain the event ids from the observation window for reconciliation. No shipment state is inferred from a missing log line.

## Account control

`whoami` is a read-only startup check. Keep the active key in the runtime secret store. For a planned key change, create a temporary key first, test it with `whoami`, then rotate or revoke that temporary key rather than the key currently running the service. A newly created key is shown once; store it because it cannot be retrieved a second time.

The same key and base URL are used for both Infrai capability groups in this example: the logistics log/error workflow and the account control plane. That keeps an audit answerable without a second credential to reconcile.

## License

MIT

## Going to production: Python Logistics Structured Logs

The code stays simple on purpose — here's what to set up before going live: The details below apply to Python Logistics Structured Logs.

**Account & key**

**Python Logistics Structured Logs:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.

**Python Logistics Structured Logs: Observability**
- **Python Logistics Structured Logs:** Capture on the server (`POST /v1/errors/capture`); scrub PII before sending. Flags (`/v1/flags`), metrics (`/v1/metrics`), and logs (`/v1/logs`) are separate modules that share the same key.
