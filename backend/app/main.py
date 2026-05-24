from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.domain.service import VisionService
from app.services.websocket_manager import WebSocketManager


ws_manager = WebSocketManager()
service = VisionService(ws_manager)

app = FastAPI(title="Vision Operations Reference")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/")
async def dashboard():
    return FileResponse("app/static/index.html")


@app.get("/recipes")
async def recipes():
    return service.recipe_names()


@app.get("/health")
async def health():
    return service.health_snapshot()


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            message = await websocket.receive_text()
            response = await service.handle_message(message)
            if response is not None:
                await websocket.send_json(response)
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
