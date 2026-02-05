#!/usr/bin/env python3
"""
SmartTraffic AI - Main Application Entry Point

This module orchestrates the real-time traffic monitoring and control system.
It integrates computer vision, adaptive signal control, and IoT telemetry.

Author: SmartTraffic AI Team
Version: 2.0.0
"""
from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

# Internal imports
from src.config import Config, config
from src.utils.logger import get_logger, setup_logger
from src.utils.video_stream import VideoStream
from src.utils.mqtt_client import MQTTPublisher
from src.utils.watchdog import Watchdog
from src.detection.detector import VehicleDetector, VisibilityMonitor
from src.detection.lane_counter import LaneCounter
from src.control.traffic_manager import TrafficSignalController
from src.incidents.accident_logic import AccidentDetector
from src.database.db_manager import DatabaseManager
from src.mlops.collector import DataCollector, TriggerType

# Initialize logger
logger = setup_logger(level=config.system.log_level)

# Constants
WINDOW_NAME = "SmartTraffic AI - Monitor"
VERSION = "2.0.0"


@dataclass
class SystemState:
    """Tracks the runtime state of the traffic system."""
    frame_count: int = 0
    fps: float = 0.0
    collision_score: float = 0.0
    accident_alert_active: bool = False
    accident_alert_start: float = 0.0
    last_telemetry_time: float = field(default_factory=time.time)
    fps_calculation_start: float = field(default_factory=time.time)


class DiagnosticOverlay:
    """Renders diagnostic information onto video frames."""
    
    COLORS = {
        "GREEN": (0, 255, 0),
        "YELLOW": (0, 255, 255),
        "RED": (0, 0, 255),
        "WHITE": (255, 255, 255),
        "CYAN": (255, 255, 0),
    }
    
    @classmethod
    def draw(
        cls,
        frame: np.ndarray,
        lane_counts: Dict[str, int],
        signal_states: Dict[str, str],
        collision_score: float,
        fps: float
    ) -> np.ndarray:
        """
        Render diagnostic HUD overlay onto frame.
        
        Args:
            frame: Input video frame
            lane_counts: Vehicle counts per lane
            signal_states: Current signal state per lane
            collision_score: Normalized collision risk (0.0-1.0)
            fps: Current processing FPS
            
        Returns:
            Frame with diagnostic overlay
        """
        h, w = frame.shape[:2]
        
        # Semi-transparent background
        overlay = frame.copy()
        cv2.rectangle(overlay, (10, 10), (360, 190), (20, 20, 20), -1)
        cv2.addWeighted(overlay, 0.7, frame, 0.3, 0, frame)
        
        # Header
        cv2.putText(frame, f"SMART TRAFFIC AI v{VERSION}", (20, 35),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, cls.COLORS["CYAN"], 2)
        cv2.putText(frame, f"FPS: {fps:.1f}", (280, 35),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, cls.COLORS["WHITE"], 1)
        
        # Lane status table
        y_offset = 65
        for lane, count in lane_counts.items():
            signal = signal_states.get(lane, "UNKNOWN")
            color = cls.COLORS.get(signal, cls.COLORS["WHITE"])
            
            cv2.putText(frame, f"{lane}: {count:2d} vehicles | {signal}",
                        (20, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)
            y_offset += 25
        
        # Collision risk indicator
        risk_color = (
            cls.COLORS["GREEN"] if collision_score < 0.3 else
            cls.COLORS["YELLOW"] if collision_score < 0.7 else
            cls.COLORS["RED"]
        )
        cv2.putText(frame, f"Collision Risk: {collision_score:.0%}",
                    (20, y_offset + 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, risk_color, 1)
        
        # Controls hint
        cv2.putText(frame, "Controls: [A] Simulate Accident | [Q] Quit",
                    (10, h - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (180, 180, 180), 1)
        
        return frame


class TrafficControlSystem:
    """
    Main orchestrator for the SmartTraffic AI system.
    
    Manages the complete pipeline: video capture -> detection -> 
    lane counting -> signal control -> accident detection -> telemetry.
    """
    
    def __init__(self):
        """Initialize all system components."""
        logger.info("=" * 60)
        logger.info("  SmartTraffic AI - Initializing System")
        logger.info("=" * 60)
        
        # Core components
        self.db = DatabaseManager()
        self.stream = VideoStream(Config.VIDEO_SOURCE)
        self.detector = VehicleDetector(Config.MODEL_PATH, Config.CONFIDENCE_THRESHOLD)
        self.controller: Optional[TrafficSignalController] = None
        self.lane_counter: Optional[LaneCounter] = None
        self.accident_detector: Optional[AccidentDetector] = None
        
        # Telemetry
        self.mqtt = MQTTPublisher(
            Config.MQTT_BROKER,
            Config.MQTT_PORT,
            Config.MQTT_TOPIC
        ) if config.mqtt.enabled else None
        
        # MLOps - Active Learning
        self.data_collector = DataCollector(enabled=True)
        
        # Safety
        self.watchdog: Optional[Watchdog] = None
        
        # Runtime state
        self.state = SystemState()
        self.frame_dimensions: Tuple[int, int] = (0, 0)
        self._running = False
    
    def _wait_for_stream(self) -> bool:
        """Block until video stream produces a frame."""
        logger.info("Waiting for video stream...")
        self.stream.start()
        
        timeout = 30  # seconds
        start = time.time()
        
        while time.time() - start < timeout:
            frame = self.stream.read()
            if frame is not None:
                self.frame_dimensions = (frame.shape[1], frame.shape[0])
                logger.info(f"Video stream ready: {self.frame_dimensions[0]}x{self.frame_dimensions[1]}")
                return True
            time.sleep(0.1)
        
        logger.error("Timeout waiting for video stream")
        return False
    
    def _initialize_components(self) -> None:
        """Initialize components that require video dimensions."""
        w, h = self.frame_dimensions
        
        self.lane_counter = LaneCounter(w, h)
        self.controller = TrafficSignalController(Config)
        self.accident_detector = AccidentDetector(self.db)
        
        # Watchdog with failsafe callback
        def on_watchdog_timeout():
            logger.critical("Watchdog timeout! Activating failsafe mode.")
            if self.controller:
                self.controller.update({}, disaster_mode=True)
        
        self.watchdog = Watchdog(
            timeout=config.system.watchdog_timeout,
            callback=on_watchdog_timeout
        )
        self.watchdog.start()
        
        logger.info("All components initialized successfully")
    
    def _process_frame(self, frame: np.ndarray) -> Tuple[np.ndarray, Dict, Dict]:
        """
        Execute the full processing pipeline on a single frame.
        
        Returns:
            Tuple of (processed_frame, lane_counts, signal_states)
        """
        # Visibility check
        is_visible, contrast = VisibilityMonitor.check_visibility(frame)
        
        if not is_visible:
            cv2.putText(frame, "LOW VISIBILITY - FAILSAFE MODE", (10, 50),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)
            self.controller.update({}, disaster_mode=True)
            
            # Collect low visibility sample for training
            self.data_collector.collect(
                frame, [], TriggerType.LOW_VISIBILITY,
                {"contrast": contrast}
            )
            return frame, {}, {}
        
        # Adaptive enhancement
        if Config.ENABLE_CLAHE or contrast < config.video.clahe_threshold:
            frame = VisibilityMonitor.apply_clahe(frame)
        
        # Detection + Tracking
        detections = self.detector.detect(frame)
        
        # Lane counting
        lane_counts = self.lane_counter.count_vehicles(detections)
        self.lane_counter.draw_lanes(frame, lane_counts)
        
        # Signal control
        self.controller.update(lane_counts)
        signal_states = self.controller.get_signal_states()
        
        # Accident detection
        accident = self.accident_detector.detect(detections, frame)
        self.state.collision_score = min(1.0, len(self.accident_detector.candidates) / 3.0)
        
        if accident:
            self._handle_accident(accident)
            # Collect accident frame for training
            self.data_collector.collect(
                frame, detections, TriggerType.ACCIDENT,
                {"location": accident.get("location")}
            )
        
        # Collect low confidence samples for active learning
        if self.data_collector.should_collect_low_confidence(detections):
            self.data_collector.collect(
                frame, detections, TriggerType.LOW_CONFIDENCE,
                {"avg_conf": sum(d.get("conf", 0) for d in detections) / max(1, len(detections))}
            )
        
        # Draw detections with tracking IDs
        self._draw_detections(frame, detections)
        
        return frame, lane_counts, signal_states
    
    def _handle_accident(self, accident: dict) -> None:
        """Handle detected accident event."""
        self.state.accident_alert_active = True
        self.state.accident_alert_start = time.time()
        
        logger.warning(f"ACCIDENT DETECTED at {accident.get('location', 'unknown')}")
        
        if self.mqtt:
            self.mqtt.publish({
                "type": "ACCIDENT",
                "location": accident.get("location"),
                "timestamp": time.time()
            })
    
    def _draw_detections(self, frame: np.ndarray, detections: List[dict]) -> None:
        """Draw bounding boxes and labels for all detections."""
        for det in detections:
            x1, y1, x2, y2 = det["box"]
            
            # Build label
            label = det.get("class_name", "vehicle")
            if det.get("track_id", -1) != -1:
                label += f" #{det['track_id']}"
            
            color = (255, 255, 0) if "lane" in det else (0, 255, 0)
            
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, label, (x1, y1 - 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)
    
    def _render_accident_alert(self, frame: np.ndarray) -> None:
        """Render pulsing accident alert overlay."""
        w, h = self.frame_dimensions
        
        if int(time.time() * 5) % 2 == 0:
            cv2.rectangle(frame, (0, 0), (w, h), (0, 0, 255), 25)
        
        cv2.putText(frame, "!!! ACCIDENT DETECTED !!!",
                    (w // 2 - 250, 100), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 255), 4)
        
        # Auto-dismiss after 5 seconds
        if time.time() - self.state.accident_alert_start > 5:
            self.state.accident_alert_active = False
    
    def _update_telemetry(self, lane_counts: Dict, signal_states: Dict) -> None:
        """Send telemetry to database and MQTT broker."""
        self.db.log_density(lane_counts)
        
        if self.mqtt:
            self.mqtt.publish({
                "type": "TELEMETRY",
                "timestamp": time.time(),
                "lanes": lane_counts,
                "signals": signal_states,
                "collision_risk": self.state.collision_score
            })
        
        logger.debug(f"Telemetry sent: {lane_counts}")
    
    def _handle_keypress(self, key: int) -> bool:
        """
        Process keyboard input.
        
        Returns:
            True if should continue, False if should exit
        """
        if key == ord("q"):
            logger.info("Quit command received")
            return False
        
        if key == ord("a"):
            logger.warning("Manual accident trigger activated")
            self.state.accident_alert_active = True
            self.state.accident_alert_start = time.time()
            self.db.log_incident("MANUAL_TEST", "User triggered test accident via 'a' key")
        
        return True
    
    def run(self) -> int:
        """
        Execute the main processing loop.
        
        Returns:
            Exit code (0 for success, 1 for error)
        """
        try:
            if not self._wait_for_stream():
                return 1
            
            self._initialize_components()
            
            cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
            cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_TOPMOST, 1)
            
            logger.info("Entering main processing loop")
            self._running = True
            
            while self._running:
                # Heartbeat
                if self.watchdog:
                    self.watchdog.kick()
                
                # Read frame
                frame = self.stream.read()
                if frame is None:
                    time.sleep(0.01)
                    continue
                
                self.state.frame_count += 1
                
                # FPS calculation
                if self.state.frame_count % 30 == 0:
                    elapsed = time.time() - self.state.fps_calculation_start
                    self.state.fps = 30 / elapsed if elapsed > 0 else 0
                    self.state.fps_calculation_start = time.time()
                
                # Process frame
                frame, lane_counts, signal_states = self._process_frame(frame)
                
                # Accident visualization
                if self.state.accident_alert_active:
                    self._render_accident_alert(frame)
                
                # Diagnostic overlay
                frame = DiagnosticOverlay.draw(
                    frame, lane_counts, signal_states,
                    self.state.collision_score, self.state.fps
                )
                
                # Periodic logging
                if self.state.frame_count % config.system.diagnostic_interval == 0:
                    logger.info(
                        f"Frame {self.state.frame_count} | "
                        f"FPS: {self.state.fps:.1f} | "
                        f"Vehicles: {sum(lane_counts.values())} | "
                        f"Risk: {self.state.collision_score:.0%}"
                    )
                
                # Telemetry
                if time.time() - self.state.last_telemetry_time > config.system.telemetry_interval:
                    self._update_telemetry(lane_counts, signal_states)
                    self.state.last_telemetry_time = time.time()
                
                # Display
                cv2.imshow(WINDOW_NAME, frame)
                
                # Input handling
                key = cv2.waitKey(1) & 0xFF
                if not self._handle_keypress(key):
                    break
            
            return 0
            
        except KeyboardInterrupt:
            logger.info("Shutdown requested (Ctrl+C)")
            return 0
        except Exception as e:
            logger.exception(f"Critical error: {e}")
            return 1
        finally:
            self._cleanup()
    
    def _cleanup(self) -> None:
        """Release all resources gracefully."""
        logger.info("Cleaning up resources...")
        
        self._running = False
        
        if self.watchdog:
            self.watchdog.stop()
        if self.stream:
            self.stream.stop()
        if self.controller:
            self.controller.cleanup()
        if self.mqtt:
            self.mqtt.stop()
        
        cv2.destroyAllWindows()
        logger.info("Shutdown complete")


def main() -> int:
    """Application entry point."""
    logger.info(f"SmartTraffic AI v{VERSION}")
    logger.info("Controls: [A] Simulate Accident | [Q] Quit")
    
    system = TrafficControlSystem()
    return system.run()


if __name__ == "__main__":
    sys.exit(main())
