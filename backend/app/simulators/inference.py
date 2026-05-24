import asyncio
import random
import time
from html import escape

from app.domain.models import CameraFrame, Decision, InspectionResult, Recipe


class SimulatedInspector:
    def __init__(self, recipe: Recipe) -> None:
        self.recipe = recipe
        self.random = random.Random(42)

    async def inspect(self, frame: CameraFrame) -> InspectionResult:
        start = time.perf_counter()
        await asyncio.sleep(self.random.uniform(0.04, 0.16))
        anomaly_score = self.random.random()
        if anomaly_score < self.recipe.anomaly_rate:
            decision = Decision.discard
        elif anomaly_score < self.recipe.anomaly_rate + self.recipe.rewash_rate:
            decision = Decision.rewash
        else:
            decision = Decision.pass_

        latency_ms = (time.perf_counter() - start) * 1000
        return InspectionResult(
            camera_id=frame.camera_id,
            frame_id=frame.frame_id,
            product_id=frame.product_id,
            decision=decision,
            anomaly_score=round(anomaly_score, 3),
            overlay_svg=self._overlay(frame, decision, anomaly_score),
            latency_ms=round(latency_ms, 1),
        )

    def _overlay(self, frame: CameraFrame, decision: Decision, score: float) -> str:
        color = {
            Decision.pass_: "#1f9d55",
            Decision.rewash: "#d97706",
            Decision.discard: "#dc2626",
        }[decision]
        label = escape(f"{frame.camera_id} {decision.value} score={score:.3f}")
        return (
            "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 640 360'>"
            "<rect width='640' height='360' fill='#111827'/>"
            "<g opacity='0.38'>"
            "<circle cx='170' cy='175' r='84' fill='#374151'/>"
            "<circle cx='320' cy='175' r='84' fill='#4b5563'/>"
            "<circle cx='470' cy='175' r='84' fill='#374151'/>"
            "</g>"
            f"<rect x='34' y='30' width='572' height='300' rx='16' fill='none' stroke='{color}' stroke-width='12'/>"
            f"<text x='48' y='76' fill='{color}' font-size='30' font-family='monospace'>{label}</text>"
            f"<text x='48' y='316' fill='#d1d5db' font-size='22' font-family='monospace'>product={frame.product_id} frame={frame.frame_id}</text>"
            "</svg>"
        )
