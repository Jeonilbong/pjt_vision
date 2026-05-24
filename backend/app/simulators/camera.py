import asyncio
import time

from app.domain.models import CameraFrame


class SimulatedCamera:
    def __init__(self, camera_id: str, interval_sec: float) -> None:
        self.camera_id = camera_id
        self.interval_sec = interval_sec
        self.frame_id = 0

    async def capture(self) -> CameraFrame:
        await asyncio.sleep(self.interval_sec)
        self.frame_id += 1
        product_id = f"LOT-A-{self.frame_id // 4:04d}"
        return CameraFrame(
            camera_id=self.camera_id,
            frame_id=self.frame_id,
            product_id=product_id,
            timestamp=time.time(),
        )
