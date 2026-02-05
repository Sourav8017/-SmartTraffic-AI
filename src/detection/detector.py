"""
SmartTraffic AI - Vehicle Detection Module

Provides YOLOv8-based vehicle detection with ByteTrack tracking,
and visibility monitoring for environmental resilience.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import cv2
import numpy as np
from ultralytics import YOLO

from src.utils.logger import get_logger

logger = get_logger("detection")


@dataclass
class Detection:
    """Represents a single detected vehicle."""
    box: Tuple[int, int, int, int]  # x1, y1, x2, y2
    class_id: int
    class_name: str
    confidence: float
    track_id: int = -1
    lane: Optional[str] = None
    
    def to_dict(self) -> dict:
        """Convert to dictionary for compatibility with legacy code."""
        return {
            "box": list(self.box),
            "class": self.class_id,
            "class_name": self.class_name,
            "conf": self.confidence,
            "track_id": self.track_id,
            "lane": self.lane
        }


class VehicleDetector:
    """
    YOLOv8-based vehicle detector with ByteTrack tracking.
    
    Filters detections to only include relevant vehicle classes
    and provides persistent object tracking across frames.
    """
    
    # COCO dataset class IDs for vehicles
    VEHICLE_CLASSES = {
        2: "car",
        3: "motorcycle",
        5: "bus",
        7: "truck"
    }
    
    def __init__(self, model_path: str, conf_threshold: float = 0.5):
        """
        Initialize the detector with a YOLO model.
        
        Args:
            model_path: Path to YOLOv8 weights file
            conf_threshold: Minimum confidence for detections
        """
        logger.info(f"Loading YOLO model: {model_path}")
        self.model = YOLO(model_path)
        self.conf_threshold = conf_threshold
        
        # Warm up the model
        logger.debug("Warming up model...")
        dummy = np.zeros((640, 640, 3), dtype=np.uint8)
        self.model(dummy, verbose=False)
        logger.info("Model loaded and ready")
    
    def detect(self, frame: np.ndarray) -> List[dict]:
        """
        Run detection and tracking on a frame.
        
        Args:
            frame: BGR image as numpy array
            
        Returns:
            List of detection dictionaries for legacy compatibility
        """
        # Run inference with tracking enabled
        results = self.model.track(
            frame,
            verbose=False,
            conf=self.conf_threshold,
            persist=True  # Maintain track IDs across frames
        )[0]
        
        detections = []
        
        for box in results.boxes:
            class_id = int(box.cls[0])
            
            # Filter to vehicle classes only
            if class_id not in self.VEHICLE_CLASSES:
                continue
            
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            confidence = float(box.conf[0])
            track_id = int(box.id[0]) if box.id is not None else -1
            
            detection = Detection(
                box=(x1, y1, x2, y2),
                class_id=class_id,
                class_name=self.VEHICLE_CLASSES[class_id],
                confidence=confidence,
                track_id=track_id
            )
            
            detections.append(detection.to_dict())
        
        return detections


class VisibilityMonitor:
    """
    Monitors environmental visibility conditions.
    
    Detects low-light, fog, or camera obstruction scenarios
    to trigger failsafe modes.
    """
    
    # Thresholds for visibility detection
    CONTRAST_THRESHOLD = 50
    BRIGHTNESS_MIN = 20
    CLAHE_CLIP_LIMIT = 2.0
    CLAHE_GRID_SIZE = (8, 8)
    
    @classmethod
    def check_visibility(
        cls,
        frame: np.ndarray,
        threshold: float = None
    ) -> Tuple[bool, float]:
        """
        Analyze frame for visibility issues.
        
        Uses RMS contrast and mean brightness to detect:
        - Low light conditions
        - Fog/haze
        - Camera obstruction
        
        Args:
            frame: Input BGR frame
            threshold: Optional custom contrast threshold
            
        Returns:
            Tuple of (is_visible, contrast_score)
        """
        if frame is None:
            return False, 0.0
        
        threshold = threshold or cls.CONTRAST_THRESHOLD
        
        # Convert to grayscale for analysis
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Calculate image statistics
        contrast = float(gray.std())
        brightness = float(gray.mean())
        
        # Visibility requires both adequate contrast and brightness
        is_visible = contrast > threshold and brightness > cls.BRIGHTNESS_MIN
        
        return is_visible, contrast
    
    @classmethod
    def apply_clahe(cls, frame: np.ndarray) -> np.ndarray:
        """
        Apply Contrast Limited Adaptive Histogram Equalization.
        
        Enhances local contrast for improved detection in
        low-light or hazy conditions without amplifying noise.
        
        Args:
            frame: Input BGR frame
            
        Returns:
            Enhanced BGR frame
        """
        if frame is None:
            return frame
        
        # Convert to LAB color space
        lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
        l_channel, a_channel, b_channel = cv2.split(lab)
        
        # Apply CLAHE to luminance channel only
        clahe = cv2.createCLAHE(
            clipLimit=cls.CLAHE_CLIP_LIMIT,
            tileGridSize=cls.CLAHE_GRID_SIZE
        )
        enhanced_l = clahe.apply(l_channel)
        
        # Reconstruct color image
        enhanced_lab = cv2.merge((enhanced_l, a_channel, b_channel))
        
        return cv2.cvtColor(enhanced_lab, cv2.COLOR_LAB2BGR)
