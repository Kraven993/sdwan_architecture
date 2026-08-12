from enum import Enum
from typing import List, Optional, Dict
from pydantic import BaseModel, Field
import datetime

class DeviceStatus(str, Enum):
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    DEGRADED = "DEGRADED"

class LinkType(str, Enum):
    MPLS = "MPLS"
    INTERNET = "INTERNET"
    LTE = "LTE"

class DeviceRegister(BaseModel):
    site_id: str
    device_id: str
    display_name: str
    location: str

class Device(DeviceRegister):
    status: DeviceStatus = DeviceStatus.OFFLINE
    last_heartbeat: Optional[datetime.datetime] = None
    ip_address: Optional[str] = None
    version: str = "1.0.0"

class LinkStats(BaseModel):
    latency_ms: float
    jitter_ms: float
    packet_loss_pct: float
    bandwidth_usage_mbps: float

class Link(BaseModel):
    link_id: str
    type: LinkType
    provider: str
    status: str = "UP"
    stats: LinkStats

class TelemetryData(BaseModel):
    device_id: str
    timestamp: datetime.datetime
    links: List[Link]
    cpu_usage: float
    memory_usage: float

class Policy(BaseModel):
    policy_id: str
    name: str
    priority: int
    match_app: str
    action_path: LinkType
