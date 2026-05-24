# Vision Operations Reference

A public reference implementation of an industrial vision inspection operations
system.

This project models the control and monitoring loop around a multi-camera
inspection line: recipe selection, simulated acquisition, simulated inspection,
PLC-style output decisions, runtime telemetry, and a browser-based operator
dashboard.

The repository is intentionally hardware-free and data-free. It does not include
production source code, customer data, real device settings, camera SDK bindings,
cloud credentials, model weights, or proprietary business logic.

## What This Project Demonstrates

- FastAPI control plane with REST and WebSocket endpoints
- Stateful operation flow: recipe selection, play, pause, and stop
- Simulated multi-camera frame producers
- Queue-based worker pipeline for frame processing and result streaming
- Simulated inspection decisions with anomaly scores and generated overlays
- Simulated PLC/DAQ output behavior
- Runtime telemetry for system state, frame counts, queue depths, decisions, and latest output
- Browser dashboard for live monitoring without a separate frontend build step
- Clear separation between hardware-facing interfaces and testable application logic

## Architecture

```mermaid
flowchart LR
  Dashboard["Browser dashboard"] -->|"WebSocket commands"| API["FastAPI app"]
  API --> Service["VisionService"]
  Service --> Worker["VisionWorker"]
  Worker --> Cameras["Simulated cameras"]
  Cameras --> FrameQ["Frame queue"]
  FrameQ --> Inspector["Simulated inspector"]
  Inspector --> ResultQ["Result queue"]
  ResultQ --> PLC["Simulated PLC output"]
  Worker --> Telemetry["Telemetry snapshots"]
  ResultQ --> Dashboard
  Telemetry --> Dashboard
```

Additional notes are in [docs/architecture.md](docs/architecture.md).

## Repository Structure

```text
backend/
  app/
    domain/          # service, worker, and shared data models
    services/        # WebSocket connection manager
    simulators/      # camera, inspection, and PLC simulators
    static/          # browser dashboard
    main.py          # FastAPI entry point
  config/            # sanitized demo recipes
  requirements.txt
docs/
  architecture.md
```

## Run Locally

```bash
cd backend
python -m venv jib_vision
source jib_vision/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8777
```

Open http://localhost:8777 in a browser.

Useful endpoints:

- `GET /` - browser dashboard
- `GET /recipes` - available demo recipes
- `GET /health` - current service health snapshot
- `WS /ws` - control commands, inspection events, and telemetry stream

## WebSocket Control Flow

The dashboard sends commands as JSON messages:

```json
{"action": "choose_recipe", "action_contents": "demo_cups"}
{"action": "PLAY"}
{"action": "PAUSE"}
{"action": "STOP"}
```

The backend responds with command acknowledgements:

```json
{
  "type": "command_response",
  "action": "PLAY",
  "ok": true,
  "state": "RUNNING"
}
```

During operation, the backend streams inspection results:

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

Telemetry snapshots are also streamed periodically:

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

## Sanitization And Non-Goals

This repository is a clean-room reference, not a production deployment.

Production-specific dependencies were intentionally replaced:

| Production-facing concern | Public reference replacement |
| --- | --- |
| Hardware camera SDK | `SimulatedCamera` |
| DAQ / PLC device calls | `SimulatedPlc` |
| Deep learning model weights | `SimulatedInspector` |
| Device-specific recipes | Sanitized demo recipes |
| Local or cloud image storage | Generated SVG overlays in memory |
| Full operator application | Minimal browser dashboard |

Non-goals:

- real image acquisition
- real equipment control
- model training or model serving
- cloud upload or external storage
- production authentication and authorization

## Verification

The current demo flow has been checked locally:

- dashboard loads at `http://localhost:8777`
- WebSocket connects
- recipe selection changes state to `RECIPE_SELECTED`
- play changes state to `RUNNING`
- simulated frames and camera cards appear
- pause changes state to `PAUSED`
- stop changes state to `STOPPED`
