import asyncio
import time
from collections import Counter

from app.domain.models import Decision, InspectionResult, Recipe, RunState, TelemetrySnapshot
from app.services.websocket_manager import WebSocketManager
from app.simulators.camera import SimulatedCamera
from app.simulators.inference import SimulatedInspector
from app.simulators.plc import SimulatedPlc


class VisionWorker:
    def __init__(self, recipe: Recipe, ws_manager: WebSocketManager):
        self.recipe = recipe
        self.ws_manager = ws_manager
        self.frame_queue: asyncio.Queue = asyncio.Queue(maxsize=256)
        self.result_queue: asyncio.Queue = asyncio.Queue(maxsize=256)
        self.stop_event = asyncio.Event()
        self.pause_event = asyncio.Event()
        self.pause_event.set()
        self.tasks: list[asyncio.Task] = []
        self.done = True
        self.started_at = time.time()
        self.frames_seen = 0
        self.decisions = Counter({"PASS": 0, "REWASH": 0, "DISCARD": 0})
        self.plc = SimulatedPlc()
        self.inspector = SimulatedInspector(recipe)

    async def start(self) -> None:
        if self.tasks and not self.done:
            self.pause_event.set()
            return

        self.done = False
        self.stop_event.clear()
        self.pause_event.set()
        cameras = [SimulatedCamera(cam_id, self.recipe.frame_interval_sec) for cam_id in self.recipe.cameras]
        self.tasks = [
            *(asyncio.create_task(self._camera_loop(camera), name=f"camera:{camera.camera_id}") for camera in cameras),
            asyncio.create_task(self._inference_loop(), name="inference"),
            asyncio.create_task(self._result_loop(), name="result"),
            asyncio.create_task(self._telemetry_loop(), name="telemetry"),
        ]

    async def pause(self) -> None:
        self.pause_event.clear()

    async def stop(self) -> None:
        self.stop_event.set()
        self.pause_event.set()
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        self.tasks.clear()
        self.done = True

    def telemetry(self) -> TelemetrySnapshot:
        return TelemetrySnapshot(
            state=RunState.stopped if self.done else RunState.running,
            recipe=self.recipe.name,
            uptime_sec=round(time.time() - self.started_at, 1),
            frames_seen=self.frames_seen,
            decisions=dict(self.decisions),
            queue_depths={
                "frames": self.frame_queue.qsize(),
                "results": self.result_queue.qsize(),
            },
            plc_last_output=self.plc.last_output,
        )

    async def _camera_loop(self, camera: SimulatedCamera) -> None:
        while not self.stop_event.is_set():
            await self.pause_event.wait()
            frame = await camera.capture()
            await self.frame_queue.put(frame)

    async def _inference_loop(self) -> None:
        while not self.stop_event.is_set():
            await self.pause_event.wait()
            frame = await self.frame_queue.get()
            result = await self.inspector.inspect(frame)
            self.frames_seen += 1
            await self.result_queue.put(result)

    async def _result_loop(self) -> None:
        while not self.stop_event.is_set():
            await self.pause_event.wait()
            result: InspectionResult = await self.result_queue.get()
            self.decisions[result.decision.value] += 1
            if result.decision in {Decision.rewash, Decision.discard}:
                await self.plc.output(result.decision)
            else:
                await self.plc.output(Decision.pass_)
            await self.ws_manager.broadcast({
                "type": "inspection_result",
                "result": result.model_dump(),
                "plc_output": self.plc.last_output,
            })

    async def _telemetry_loop(self) -> None:
        while not self.stop_event.is_set():
            await self.pause_event.wait()
            await self.ws_manager.broadcast({
                "type": "telemetry",
                "telemetry": self.telemetry().model_dump(),
            })
            await asyncio.sleep(2)
