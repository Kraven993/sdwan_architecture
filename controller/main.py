import asyncio
import datetime
import json
import logging
from typing import Dict, List, Optional
from enum import Enum
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("SDWAN-Controller")

# --- Models ---

class DeviceStatus(str, Enum):
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    DEGRADED = "DEGRADED"

class LinkStats(BaseModel):
    latency_ms: float
    jitter_ms: float
    packet_loss_pct: float
    bandwidth_usage_mbps: float

class Link(BaseModel):
    link_id: str
    type: str # MPLS, INTERNET, LTE
    provider: str
    status: str
    stats: LinkStats

class TelemetryData(BaseModel):
    device_id: str
    timestamp: datetime.datetime
    cpu_usage: float
    memory_usage: float
    links: List[Link]

class DeviceRegister(BaseModel):
    site_id: str
    device_id: str
    display_name: str
    location: str

class Device(DeviceRegister):
    status: DeviceStatus = DeviceStatus.OFFLINE
    last_heartbeat: Optional[datetime.datetime] = None
    last_telemetry: Optional[TelemetryData] = None

# --- State Management ---

class DeviceManager:
    def __init__(self):
        self._devices: Dict[str, Device] = {}
        self._lock = asyncio.Lock()

    async def register_device(self, device_in: DeviceRegister) -> Device:
        async with self._lock:
            device = Device(
                **device_in.dict(),
                status=DeviceStatus.ONLINE,
                last_heartbeat=datetime.datetime.now()
            )
            self._devices[device_in.device_id] = device
            logger.info(f"Devices Registered: {device.display_name}")
            return device

    async def update_heartbeat(self, device_id: str, telemetry: TelemetryData) -> bool:
        async with self._lock:
            if device_id not in self._devices:
                return False # Device unknown, needs re-registration
            
            device = self._devices[device_id]
            device.last_heartbeat = datetime.datetime.now()
            device.last_telemetry = telemetry
            device.status = DeviceStatus.ONLINE
            
            # Simple logic to detect degradation
            for link in telemetry.links:
                if link.stats.latency_ms > 100 or link.stats.packet_loss_pct > 1.0:
                    device.status = DeviceStatus.DEGRADED
                    break
            
            return True

    async def get_all_devices(self) -> List[Device]:
        async with self._lock:
            return list(self._devices.values())

    async def check_health(self):
        """Background task to mark devices offline if no heartbeat."""
        while True:
            await asyncio.sleep(5)
            async with self._lock:
                now = datetime.datetime.now()
                for d in self._devices.values():
                    if d.last_heartbeat and (now - d.last_heartbeat).total_seconds() > 15:
                        if d.status != DeviceStatus.OFFLINE:
                            d.status = DeviceStatus.OFFLINE
                            await connection_manager.broadcast("device_status_change", d.dict())

# --- WebSocket Manager ---

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"Client connected. Total: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            logger.info(f"Client disconnected. Total: {len(self.active_connections)}")

    async def broadcast(self, event_type: str, data: dict):
        message = jsonable_encoder({"type": event_type, "data": data})
        to_remove = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                to_remove.append(connection)
        
        for c in to_remove:
            self.disconnect(c)

# --- App Setup ---

device_manager = DeviceManager()
connection_manager = ConnectionManager()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Start health checker
    task = asyncio.create_task(device_manager.check_health())
    yield
    # Shutdown
    task.cancel()

app = FastAPI(title="SD-WAN Controller", version="2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- APIs ---

@app.get("/")
async def health():
    return {"status": "running", "devices": len(await device_manager.get_all_devices())}

@app.post("/api/register", response_model=Device)
async def register(device_in: DeviceRegister):
    device = await device_manager.register_device(device_in)
    await connection_manager.broadcast("device_registered", device.dict())
    return device

@app.post("/api/telemetry/{device_id}")
async def telemetry(device_id: str, data: TelemetryData):
    success = await device_manager.update_heartbeat(device_id, data)
    if not success:
        # Critical: Tell agent to re-register
        raise HTTPException(status_code=404, detail="Device not found. Re-register required.")
    
    await connection_manager.broadcast("telemetry_update", data.dict())
    return {"status": "processed"}

@app.websocket("/ws/dashboard")
async def websocket_endpoint(websocket: WebSocket):
    await connection_manager.connect(websocket)
    try:
        # Send Initial State
        devices = await device_manager.get_all_devices()
        await websocket.send_json(jsonable_encoder({
            "type": "init",
            "data": {"devices": [d.dict() for d in devices]}
        }))
        
        while True:
            await websocket.receive_text() # Keep connection open
    except WebSocketDisconnect:
        connection_manager.disconnect(websocket)
