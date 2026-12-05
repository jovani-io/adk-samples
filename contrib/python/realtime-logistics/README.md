# Real-time Logistics Disruption Agent

An event-driven ADK agent that watches a live delivery fleet. When weather,
road closures or stock changes put delivery SLAs at risk, it works out what to
do, streams its reasoning to a live dashboard and **proposes** reroutes, depot
dispatches and customer messages. A dispatcher approves them before anything
happens.

The recipe runs fully on a laptop with no cloud setup. It uses an in-memory
event bus and a simulated fleet, and falls back to a deterministic planner when
no Gemini credentials are set. To use Gemini, add an API key.

<img src="realtime-logistics.webp" alt="Live dispatch dashboard" width="800"/>

## Agent Details

| Feature | Description |
| --- | --- |
| **Interaction Type** | Workflow (event-triggered) + Conversational |
| **Complexity** | Medium |
| **Agent Type** | Single Agent |
| **Components** | Function tools, event bus, event filter, human-in-the-loop, WebSocket, SSE |
| **Vertical** | Logistics & Supply Chain |

## Architecture

Each real-time pattern sits at the layer where it fits:

```
 SOURCES (ingestion edge)                     BUS                          AGENT / UI
 ────────────────────────                     ───                          ──────────
 Truck GPS   ──stream (MQTT-style)──┐
 Weather API ──poll + diff──────────┼──► raw.events ──► EventRouter ──► agent.triggers ──► AgentWorker (ADK)
 Traffic     ──webhook POST─────────┤                   apply to world     (rare)          │   tools read LIVE world
 Inventory   ──CDC change event─────┘                   detect SLA flips                    │   propose_* only queue
                                                        debounce/aggregate                  ▼
                                                                            agent.updates ──SSE──► agent panel
                                       world.updates / agent.actions ──WebSocket──► map + approvals
                                                                            ◄── approve / reject / chat / inject
```

| Layer | File | Pattern |
| --- | --- | --- |
| Ingestion | `app/sources.py` | streaming GPS, **polling** weather API (publishes diffs only), **webhook** traffic closures, **CDC** inventory |
| Backbone | `app/bus.py` | **pub/sub** topics; `InMemoryBus` locally, `PubSubBus` for Google Cloud Pub/Sub |
| Filter | `app/router.py` | applies events to the world snapshot; triggers the agent only on SLA *transitions*, aggregated over a 1.5 s window |
| Agent | `app/agent.py`, `app/tools.py`, `app/worker.py` | ADK `LlmAgent`; read tools query the live world, propose tools queue actions |
| Human in the loop | `app/actions.py` | idempotent proposals, re-validated against live state when approved |
| Delivery | `app/fast_api_app.py`, `app/static/index.html` | **WebSocket** for map and commands, **SSE** for the agent's reasoning stream |

Design rules in the code:

1. **An event is a trigger, not the truth.** The agent's first tool call
   (`get_situation`) re-reads live state. The executor checks again on approval:
   a reroute fails cleanly if the truck has moved on or the new road has closed.
2. **Filter before the LLM.** Thousands of GPS pings become a handful of agent
   runs. The header shows `raw events` against `agent triggers`.
3. **The agent proposes and a human approves.** Duplicate proposals are
   de-duplicated, a newer proposal for the same target supersedes the old one,
   and approving twice does nothing.
4. **Stale plans get re-planned.** A stock change that invalidates a pending
   dispatch publishes a `plan.invalidated` trigger.

## Setup

You need Python 3.11 or later and [uv](https://docs.astral.sh/uv/).

```bash
cd contrib/python/realtime-logistics
cp .env.example .env
uv sync
```

The demo runs offline by default. For LLM mode, set `GOOGLE_API_KEY` (or
`GOOGLE_GENAI_USE_VERTEXAI=1` with `GOOGLE_CLOUD_PROJECT` and
`GOOGLE_CLOUD_LOCATION`) and `MODEL_NAME` in `.env`.

## Run

```bash
uv run uvicorn app.fast_api_app:app --port 8080
```

Open http://localhost:8080. The header shows `mode: llm` or `mode: rules`.

To run it as a container:

```bash
docker build -t realtime-logistics .
docker run -p 8080:8080 --env-file .env realtime-logistics
```

You can also talk to the agent alone with `adk web`. Its tools need the running
simulation, so the dashboard is the intended entry point.

## Demo script (about 3 minutes)

1. **Normal operations.** Ten trucks move across Northern California, and the
   raw event counter climbs while agent triggers stay at 0.
2. Click **Snowstorm on I-80**. The weather API changes and the poller notices
   on its next poll (up to 3 s, so polling latency is visible). Donner Pass
   turns red, the affected trucks turn red, and one aggregated trigger fires.
3. Watch the **agent stream**: `get_situation`, then `find_reroute_options` and
   `check_depot_stock` for each truck, followed by proposals and a summary of
   the penalty exposure.
4. **Approve** a reroute. The truck turns around onto US-50 through South Lake
   Tahoe, and its shipment changes from *at risk* to *in transit*.
5. Click **Crash on CA-99**. This arrives through the webhook path and is
   handled the same way.
6. Click **Depot B stock-out** while a dispatch from Depot B is pending. The
   CDC event invalidates the plan and the agent re-plans.
7. Ask the agent: *"What if Depot B runs out of PUMP-200?"* or *"Which
   customer has the most penalty exposure?"*

You can also send a closure with curl:

```bash
curl -X POST localhost:8080/webhooks/traffic -H 'content-type: application/json' \
  -d '{"a":"Oakland","b":"Sacramento","closed":true,"reason":"bridge inspection"}'
```

## Tests

```bash
uv run pytest
```

The tests run offline. They cover routing around closures, poll diffing, raw
event to trigger aggregation, the rules agent proposing actions and approval
executing them, de-duplication of proposals, failure of stale proposals,
invalidation on a stock-out, and ADK wiring.

## Going to production on Google Cloud

| Local demo | Production |
| --- | --- |
| `InMemoryBus` | Pub/Sub (`BUS=pubsub`, one subscription per consumer) |
| `FleetSimulator` | Telematics over MQTT, bridged to Pub/Sub |
| `WeatherPoller` | Cloud Scheduler triggering a Cloud Run job |
| `/webhooks/traffic` | Cloud Run behind Eventarc or API Gateway |
| Inventory CDC | Datastream or Debezium from the ERP database |
| `EventRouter` | Dataflow or Cloud Run consumer; state in Memorystore |
| `World` snapshot | Firestore or Memorystore |
| `AgentWorker` | Cloud Run or Agent Engine, triggered by a Pub/Sub push subscription |
| Approvals | Durable workflow (Cloud Workflows or Temporal) waiting on a dispatcher |
| `SSE` / `WebSocket` | Cloud Run service, or Firestore listeners in the UI |

Ideas for extending the recipe: split the agent into planner and
customer-comms sub-agents, add an LLM-judged severity score in the router, or
replace the fallback SMS with Twilio.

## Disclaimer

This agent recipe is provided for illustrative purposes only and is not
intended for production use. The road network, fleet and timings are
simulated.

## Author

Jovani ([jovani-io](https://github.com/jovani-io))
