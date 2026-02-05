"""
SmartTraffic AI - Configuration Module

This module provides a centralized, type-safe configuration system using
Python dataclasses and environment variables.
"""
import os
from dataclasses import dataclass, field
from typing import Optional, Union
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


def _get_env(key: str, default: str = "", cast_type: type = str):
    """Helper to get environment variable with type casting."""
    value = os.getenv(key, default)
    if cast_type == bool:
        return value.lower() in ("true", "1", "yes")
    return cast_type(value) if value else cast_type(default)


@dataclass(frozen=True)
class VideoConfig:
    """Configuration for video input sources."""
    camera_id: int = field(default_factory=lambda: _get_env("CAMERA_ID", "0", int))
    source: Union[str, int] = field(default_factory=lambda: (
        _get_env("VIDEO_SOURCE", "0", str) 
        if not _get_env("VIDEO_SOURCE", "0", str).isdigit() 
        else int(_get_env("VIDEO_SOURCE", "0", str))
    ))
    enable_clahe: bool = field(default_factory=lambda: _get_env("ENABLE_CLAHE", "false", bool))
    clahe_threshold: int = 40  # Contrast threshold for auto-CLAHE


@dataclass(frozen=True)
class ModelConfig:
    """Configuration for AI/ML models."""
    path: str = field(default_factory=lambda: _get_env("MODEL_PATH", "yolov8n.pt"))
    confidence_threshold: float = field(default_factory=lambda: _get_env("CONFIDENCE_THRESHOLD", "0.5", float))
    vehicle_classes: tuple = (2, 3, 5, 7)  # COCO: car, motorcycle, bus, truck


@dataclass(frozen=True)
class HardwareConfig:
    """Configuration for hardware interfaces (GPIO, Serial)."""
    serial_port: Optional[str] = field(default_factory=lambda: os.getenv("SERIAL_PORT") or None)
    baud_rate: int = field(default_factory=lambda: _get_env("BAUD_RATE", "9600", int))


@dataclass(frozen=True)
class MQTTConfig:
    """Configuration for MQTT telemetry."""
    broker: str = field(default_factory=lambda: _get_env("MQTT_BROKER", "test.mosquitto.org"))
    port: int = field(default_factory=lambda: _get_env("MQTT_PORT", "1883", int))
    topic: str = field(default_factory=lambda: _get_env("MQTT_TOPIC", "smart_traffic/telemetry"))
    enabled: bool = field(default_factory=lambda: _get_env("MQTT_ENABLED", "true", bool))


@dataclass(frozen=True)
class AlertConfig:
    """Configuration for alerting services (Twilio, Email)."""
    twilio_sid: Optional[str] = field(default_factory=lambda: os.getenv("TWILIO_SID"))
    twilio_auth_token: Optional[str] = field(default_factory=lambda: os.getenv("TWILIO_AUTH_TOKEN"))
    twilio_phone_number: Optional[str] = field(default_factory=lambda: os.getenv("TWILIO_PHONE_NUMBER"))
    emergency_contact: Optional[str] = field(default_factory=lambda: os.getenv("EMERGENCY_CONTACT"))


@dataclass(frozen=True)
class SystemConfig:
    """System-wide configuration."""
    db_path: str = "traffic_data.db"
    log_level: str = field(default_factory=lambda: _get_env("LOG_LEVEL", "INFO"))
    diagnostic_interval: int = 30  # Frames between diagnostic logs
    telemetry_interval: float = 5.0  # Seconds between MQTT/DB updates
    watchdog_timeout: int = 10  # Seconds before watchdog triggers failsafe


@dataclass
class AppConfig:
    """
    Root configuration container.
    
    Usage:
        config = AppConfig()
        print(config.video.source)
        print(config.model.confidence_threshold)
    """
    video: VideoConfig = field(default_factory=VideoConfig)
    model: ModelConfig = field(default_factory=ModelConfig)
    hardware: HardwareConfig = field(default_factory=HardwareConfig)
    mqtt: MQTTConfig = field(default_factory=MQTTConfig)
    alerts: AlertConfig = field(default_factory=AlertConfig)
    system: SystemConfig = field(default_factory=SystemConfig)


# Legacy compatibility - singleton instance
# This allows old code using `Config.VIDEO_SOURCE` to still work
class Config:
    """Legacy configuration interface for backward compatibility."""
    _instance = AppConfig()
    
    VIDEO_SOURCE = _instance.video.source
    CAMERA_ID = _instance.video.camera_id
    ENABLE_CLAHE = _instance.video.enable_clahe
    
    MODEL_PATH = _instance.model.path
    CONFIDENCE_THRESHOLD = _instance.model.confidence_threshold
    
    SERIAL_PORT = _instance.hardware.serial_port
    BAUD_RATE = _instance.hardware.baud_rate
    
    MQTT_BROKER = _instance.mqtt.broker
    MQTT_PORT = _instance.mqtt.port
    MQTT_TOPIC = _instance.mqtt.topic
    
    DB_PATH = _instance.system.db_path


# Export the new config instance
config = AppConfig()
