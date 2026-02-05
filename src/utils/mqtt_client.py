"""
SmartTraffic AI - MQTT Telemetry Client

Provides asynchronous, resilient MQTT publishing for real-time
telemetry and alert broadcasting to cloud command centers.
"""
from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

import paho.mqtt.client as mqtt

from src.utils.logger import get_logger

logger = get_logger("mqtt")


@dataclass
class ConnectionState:
    """Tracks MQTT connection health."""
    connected: bool = False
    last_connect_attempt: float = 0.0
    reconnect_count: int = 0
    last_error: Optional[str] = None


class MQTTPublisher:
    """
    Asynchronous MQTT client for publishing telemetry data.
    
    Features:
    - Non-blocking background connection
    - Automatic reconnection with exponential backoff
    - Thread-safe message publishing
    - Graceful error handling (fails silently to not disrupt main loop)
    """
    
    # Reconnection settings
    INITIAL_BACKOFF_SECONDS = 1
    MAX_BACKOFF_SECONDS = 60
    KEEPALIVE_SECONDS = 60
    
    def __init__(
        self,
        broker: str,
        port: int,
        topic: str,
        client_id: Optional[str] = None,
        on_connect_callback: Optional[Callable] = None
    ):
        """
        Initialize MQTT publisher.
        
        Args:
            broker: MQTT broker hostname
            port: MQTT broker port
            topic: Default topic for publishing
            client_id: Optional client identifier
            on_connect_callback: Optional callback when connected
        """
        self.broker = broker
        self.port = int(port)
        self.topic = topic
        self.client_id = client_id or f"smart_traffic_{int(time.time())}"
        self.on_connect_callback = on_connect_callback
        
        self.state = ConnectionState()
        self._lock = threading.Lock()
        self._message_queue: list = []
        
        # Initialize MQTT client
        self.client = mqtt.Client(client_id=self.client_id)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        
        # Start connection in background
        self._start_async_connection()
    
    def _start_async_connection(self) -> None:
        """Initiate connection in a non-blocking manner."""
        logger.info(f"Connecting to MQTT broker: {self.broker}:{self.port}")
        
        try:
            self.client.connect_async(
                self.broker,
                self.port,
                keepalive=self.KEEPALIVE_SECONDS
            )
            self.client.loop_start()
            self.state.last_connect_attempt = time.time()
        except Exception as e:
            logger.error(f"MQTT connection failed: {e}")
            self.state.last_error = str(e)
    
    def _on_connect(
        self,
        client: mqtt.Client,
        userdata: Any,
        flags: Dict,
        rc: int
    ) -> None:
        """Handle successful connection."""
        if rc == 0:
            logger.info(f"Connected to MQTT broker: {self.broker}")
            self.state.connected = True
            self.state.reconnect_count = 0
            
            # Flush queued messages
            self._flush_queue()
            
            if self.on_connect_callback:
                self.on_connect_callback()
        else:
            error_msg = mqtt.connack_string(rc)
            logger.error(f"MQTT connection failed: {error_msg}")
            self.state.last_error = error_msg
    
    def _on_disconnect(
        self,
        client: mqtt.Client,
        userdata: Any,
        rc: int
    ) -> None:
        """Handle disconnection."""
        self.state.connected = False
        
        if rc != 0:
            logger.warning(f"Unexpected MQTT disconnect (code: {rc})")
            self.state.reconnect_count += 1
    
    def _on_message(
        self,
        client: mqtt.Client,
        userdata: Any,
        msg: mqtt.MQTTMessage
    ) -> None:
        """Handle incoming messages (for future bidirectional commands)."""
        logger.debug(f"Received: {msg.topic} -> {msg.payload.decode()}")
    
    def _flush_queue(self) -> None:
        """Publish any queued messages."""
        with self._lock:
            while self._message_queue:
                payload = self._message_queue.pop(0)
                self._do_publish(payload)
    
    def _do_publish(self, payload: str) -> bool:
        """Internal publish implementation."""
        try:
            result = self.client.publish(self.topic, payload, qos=1)
            return result.rc == mqtt.MQTT_ERR_SUCCESS
        except Exception as e:
            logger.error(f"Publish failed: {e}")
            return False
    
    def publish(self, data: Dict[str, Any], topic: Optional[str] = None) -> bool:
        """
        Publish data to MQTT broker.
        
        Thread-safe. If not connected, message is queued for later delivery.
        
        Args:
            data: Dictionary to publish as JSON
            topic: Optional override topic
            
        Returns:
            True if published/queued successfully
        """
        try:
            payload = json.dumps(data, default=str)
        except (TypeError, ValueError) as e:
            logger.error(f"JSON serialization failed: {e}")
            return False
        
        if self.state.connected:
            return self._do_publish(payload)
        else:
            # Queue for later
            with self._lock:
                if len(self._message_queue) < 100:  # Prevent unbounded growth
                    self._message_queue.append(payload)
                    logger.debug(f"Message queued (queue size: {len(self._message_queue)})")
                    return True
                else:
                    logger.warning("Message queue full, dropping message")
                    return False
    
    def stop(self) -> None:
        """Gracefully disconnect and stop the client."""
        logger.info("Stopping MQTT client")
        self.client.loop_stop()
        self.client.disconnect()
        self.state.connected = False
    
    @property
    def is_connected(self) -> bool:
        """Check if currently connected to broker."""
        return self.state.connected
