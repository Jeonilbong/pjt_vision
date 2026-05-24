import asyncio
import json
import time
from pathlib import Path

from app.domain.models import Recipe, RunState
from app.domain.worker import VisionWorker
from app.services.websocket_manager import WebSocketManager


class VisionService:
    def __init__(self, ws_manager: WebSocketManager):
        self.ws_manager = ws_manager
        self.state = RunState.idle
        self.selected_recipe: Recipe | None = None
        self.worker: VisionWorker | None = None
        self.started_at: float | None = None
        self._recipes = self._load_recipes()

    def recipe_names(self) -> list[str]:
        return sorted(self._recipes.keys())

    def health_snapshot(self) -> dict:
        if self.worker is None:
            return {
                "state": self.state,
                "recipe": self.selected_recipe.name if self.selected_recipe else None,
                "uptime_sec": 0,
                "frames_seen": 0,
                "decisions": {"PASS": 0, "REWASH": 0, "DISCARD": 0},
                "queue_depths": {},
                "plc_last_output": None,
            }
        return self.worker.telemetry().model_dump()

    async def handle_message(self, message: str) -> dict | None:
        try:
            payload = json.loads(message)
        except json.JSONDecodeError:
            return {"type": "error", "message": "invalid_json"}

        action = payload.get("action")
        contents = payload.get("action_contents")

        if action == "choose_recipe":
            return await self.choose_recipe(contents)
        if action == "PLAY":
            return await self.play()
        if action == "PAUSE":
            return await self.pause()
        if action == "STOP":
            return await self.stop()
        if action == "ping":
            return {"type": "pong", "ts": time.time()}

        return {"type": "error", "message": f"unknown_action:{action}"}

    async def choose_recipe(self, recipe_name: str) -> dict:
        if self.state == RunState.running:
            return {"type": "command_response", "action": "choose_recipe", "ok": False, "state": self.state, "reason": "running"}
        recipe = self._recipes.get(recipe_name)
        if recipe is None:
            return {"type": "command_response", "action": "choose_recipe", "ok": False, "state": self.state, "reason": "recipe_not_found"}
        self.selected_recipe = recipe
        self.state = RunState.recipe_selected
        return {"type": "command_response", "action": "choose_recipe", "ok": True, "state": self.state, "recipe": recipe.name}

    async def play(self) -> dict:
        if self.selected_recipe is None:
            return {"type": "command_response", "action": "PLAY", "ok": False, "state": self.state, "reason": "choose_recipe_first"}
        if self.worker is None or self.worker.done:
            self.worker = VisionWorker(self.selected_recipe, self.ws_manager)
        self.state = RunState.running
        self.started_at = time.time()
        await self.worker.start()
        return {"type": "command_response", "action": "PLAY", "ok": True, "state": self.state}

    async def pause(self) -> dict:
        if self.worker:
            await self.worker.pause()
        self.state = RunState.paused
        return {"type": "command_response", "action": "PAUSE", "ok": True, "state": self.state}

    async def stop(self) -> dict:
        if self.worker:
            await self.worker.stop()
        self.state = RunState.stopped
        return {"type": "command_response", "action": "STOP", "ok": True, "state": self.state}

    def _load_recipes(self) -> dict[str, Recipe]:
        recipe_dir = Path(__file__).parents[2] / "config"
        recipes = {}
        for path in recipe_dir.glob("*.json"):
            recipe = Recipe.model_validate_json(path.read_text())
            recipes[recipe.name] = recipe
        return recipes
