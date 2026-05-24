import asyncio

from app.domain.models import Decision


class SimulatedPlc:
    def __init__(self) -> None:
        self.last_output: str | None = None

    async def output(self, decision: Decision) -> None:
        await asyncio.sleep(0.01)
        self.last_output = decision.value
