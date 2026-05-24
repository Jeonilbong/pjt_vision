from enum import Enum
from pydantic import BaseModel, Field


class RunState(str, Enum):
    idle = "IDLE"
    recipe_selected = "RECIPE_SELECTED"
    running = "RUNNING"
    paused = "PAUSED"
    stopped = "STOPPED"


class Decision(str, Enum):
    pass_ = "PASS"
    rewash = "REWASH"
    discard = "DISCARD"


class Recipe(BaseModel):
    name: str
    cameras: list[str]
    frame_interval_sec: float = 0.8
    anomaly_rate: float = Field(default=0.12, ge=0.0, le=1.0)
    rewash_rate: float = Field(default=0.18, ge=0.0, le=1.0)


class CameraFrame(BaseModel):
    camera_id: str
    frame_id: int
    product_id: str
    timestamp: float


class InspectionResult(BaseModel):
    camera_id: str
    frame_id: int
    product_id: str
    decision: Decision
    anomaly_score: float
    overlay_svg: str
    latency_ms: float


class TelemetrySnapshot(BaseModel):
    state: RunState
    recipe: str | None
    uptime_sec: float
    frames_seen: int
    decisions: dict[str, int]
    queue_depths: dict[str, int]
    plc_last_output: str | None
