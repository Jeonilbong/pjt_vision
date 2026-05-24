# Architecture

This document describes the runtime structure of the Vision Operations Reference
backend and dashboard.

The system is built around a simple operational loop:

1. A client selects a recipe.
2. The operator starts the run.
3. Simulated cameras produce frames.
4. A worker processes frames into inspection results.
5. A simulated PLC receives output decisions.
6. The dashboard receives inspection events and telemetry over WebSocket.

## Runtime Overview

```mermaid
flowchart LR
  Dashboard["Browser dashboard"] -->|"choose_recipe / PLAY / PAUSE / STOP"| API["FastAPI app"]
  API --> Service["VisionService"]
  Service --> Worker["VisionWorker"]

  subgraph Pipeline["Worker pipeline"]
    Cameras["SimulatedCamera tasks"] --> FrameQ["asyncio frame_queue"]
    FrameQ --> Inspector["SimulatedInspector"]
    Inspector --> ResultQ["asyncio result_queue"]
    ResultQ --> PLC["SimulatedPlc"]
  end

  Worker -->|"inspection_result"| Dashboard
  Worker -->|"telemetry"| Dashboard
```

## Components

### FastAPI App

File: `backend/app/main.py`

Responsibilities:

- serve the browser dashboard
- expose recipe and health endpoints
- accept WebSocket clients
- route WebSocket messages to `VisionService`

Endpoints:

- `GET /`
- `GET /recipes`
- `GET /health`
- `WS /ws`

### VisionService

File: `backend/app/domain/service.py`

Responsibilities:

- load sanitized recipe configuration
- maintain high-level service state
- handle operator commands
- create and control the worker lifecycle
- return command acknowledgements with the current state

Supported commands:

- `choose_recipe`
- `PLAY`
- `PAUSE`
- `STOP`

### VisionWorker

File: `backend/app/domain/worker.py`

Responsibilities:

- start and stop async producer/consumer tasks
- coordinate frame acquisition, inspection, result handling, and telemetry
- maintain counters for frames and decisions
- expose a health snapshot for `/health`

Internal queues:

- `frame_queue`: frames captured by simulated cameras
- `result_queue`: inspection results waiting to be streamed and converted into output decisions

### Simulators

Files:

- `backend/app/simulators/camera.py`
- `backend/app/simulators/inference.py`
- `backend/app/simulators/plc.py`

Responsibilities:

- replace hardware-specific integrations with deterministic, testable behavior
- generate frame metadata, anomaly scores, decisions, overlays, and output state
- keep the runtime flow close to a real operations system without requiring devices

### Browser Dashboard

File: `backend/app/static/index.html`

Responsibilities:

- connect to `/ws`
- send operator commands
- show service state, frame count, queue depths, latest PLC output, and camera cards
- render generated SVG overlays from inspection events

The dashboard intentionally has no build step. It is kept as plain HTML, CSS, and
JavaScript so the reference can run with only the Python backend.

## State Flow

```mermaid
stateDiagram-v2
  [*] --> IDLE
  IDLE --> RECIPE_SELECTED: choose_recipe
  RECIPE_SELECTED --> RUNNING: PLAY
  RUNNING --> PAUSED: PAUSE
  PAUSED --> RUNNING: PLAY
  RUNNING --> STOPPED: STOP
  PAUSED --> STOPPED: STOP
  STOPPED --> RECIPE_SELECTED: choose_recipe
```

The browser displays command states from `command_response` messages. Runtime
telemetry is streamed separately so UI state updates do not depend on inspection
results arriving.

## Message Types

### Command Response

Sent after an operator command is handled.

```json
{
  "type": "command_response",
  "action": "PLAY",
  "ok": true,
  "state": "RUNNING"
}
```

### Inspection Result

Sent when one simulated camera frame has been inspected.

```json
{
  "type": "inspection_result",
  "result": {
    "camera_id": "side1",
    "frame_id": 12,
    "product_id": "LOT-A-0003",
    "decision": "PASS",
    "anomaly_score": 0.742,
    "latency_ms": 91.4
  },
  "plc_output": "PASS"
}
```

### Telemetry

Sent periodically by the worker.

```json
{
  "type": "telemetry",
  "telemetry": {
    "state": "RUNNING",
    "recipe": "demo_cups",
    "uptime_sec": 24.5,
    "frames_seen": 180,
    "decisions": {"PASS": 124, "REWASH": 39, "DISCARD": 17},
    "queue_depths": {"frames": 0, "results": 0},
    "plc_last_output": "PASS"
  }
}
```

## Design Boundaries

This repository keeps production-facing concerns behind simulator interfaces.

| Concern | Reference implementation |
| --- | --- |
| Frame acquisition | `SimulatedCamera` |
| Inspection and scoring | `SimulatedInspector` |
| Output decision interface | `SimulatedPlc` |
| Operator UI | Plain browser dashboard |
| Recipe configuration | Sanitized JSON files |

This structure makes it possible to replace a simulator with a real integration
without changing the control-plane shape:

- replace `SimulatedCamera` with a hardware camera adapter
- replace `SimulatedInspector` with a model inference service
- replace `SimulatedPlc` with a real output adapter
- keep `VisionService`, command handling, and WebSocket telemetry stable

## Operational Notes

- The worker uses `asyncio` tasks instead of OS threads to keep the demo portable.
- Queues are bounded to make backpressure visible during development.
- Telemetry is emitted independently of inspection results.
- The dashboard treats command responses and streaming telemetry as separate message types.
- The demo does not persist images or results. Generated overlays are transmitted in memory.
