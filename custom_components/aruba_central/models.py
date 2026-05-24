"""Data models for Aruba Central (New) integration."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ArubaCentralDevice:
    serial: str
    name: str
    device_type: str
    status: str
    site: Optional[str] = None
    group: Optional[str] = None
    ip_address: Optional[str] = None
    mac_address: Optional[str] = None
    model: Optional[str] = None
    firmware_version: Optional[str] = None
    cpu_utilization: Optional[float] = None
    mem_utilization: Optional[float] = None
    uplink_bps: Optional[float] = None
    num_clients: Optional[int] = None
    uptime: Optional[int] = None
    labels: list[str] = field(default_factory=list)

    @staticmethod
    def from_api(data: dict) -> "ArubaCentralDevice":
        return ArubaCentralDevice(
            serial=data.get("serial", ""),
            name=data.get("name") or data.get("hostname", ""),
            device_type=data.get("device_type", ""),
            status=data.get("status", ""),
            site=data.get("site"),
            group=data.get("group_name"),
            ip_address=data.get("ip_address"),
            mac_address=data.get("macaddr"),
            model=data.get("model"),
            firmware_version=data.get("firmware_version"),
            cpu_utilization=_float_or_none(data.get("cpu_utilization")),
            mem_utilization=_float_or_none(data.get("mem_utilization")),
            uplink_bps=_float_or_none(data.get("uplink_speed")),
            num_clients=data.get("client_count"),
            uptime=data.get("uptime"),
            labels=data.get("labels") or [],
        )


@dataclass
class ArubaCentralClient:
    mac_address: str
    name: Optional[str] = None
    ip_address: Optional[str] = None
    associated_device: Optional[str] = None
    site: Optional[str] = None
    network: Optional[str] = None
    last_seen: Optional[int] = None
    client_type: Optional[str] = None  # "WIRELESS" or "WIRED"
    connection_type: Optional[str] = None
    signal_db: Optional[int] = None

    @staticmethod
    def from_api(data: dict) -> "ArubaCentralClient":
        return ArubaCentralClient(
            mac_address=data.get("macaddr", ""),
            name=data.get("name") or data.get("hostname"),
            ip_address=data.get("ip_address"),
            associated_device=data.get("associated_device"),
            site=data.get("site"),
            network=data.get("network"),
            last_seen=data.get("last_connection_time"),
            client_type=data.get("client_type"),
            connection_type=data.get("connection"),
            signal_db=_int_or_none(data.get("signal_db")),
        )


def _float_or_none(value) -> Optional[float]:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _int_or_none(value) -> Optional[int]:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None
