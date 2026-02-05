"""
SmartTraffic AI - MLOps Data Collector

Implements Active Learning by automatically collecting high-value
training samples from edge cases during inference.

This module enables the system to "learn" by mining:
- Low confidence detections (model uncertainty)
- Accident events (rare, critical data)
- Low visibility conditions (weather adaptation)
"""
from __future__ import annotations

import json
import os
import queue
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from src.utils.logger import get_logger

logger = get_logger("mlops.collector")


class TriggerType(Enum):
    """Classification of why a sample was collected."""
    LOW_CONFIDENCE = "low_confidence"
    ACCIDENT = "accident"
    LOW_VISIBILITY = "low_visibility"
    MANUAL = "manual"


@dataclass
class CollectionSample:
    """Represents a single collected training sample."""
    frame: np.ndarray
    detections: List[dict]
    trigger: TriggerType
    timestamp: float = field(default_factory=time.time)
    metadata: Dict = field(default_factory=dict)
    
    @property
    def sample_id(self) -> str:
        """Generate unique ID based on timestamp."""
        return f"{self.trigger.value}_{int(self.timestamp * 1000)}"


class DataCollector:
    """
    Collects high-value training samples during inference.
    
    Uses a background thread to avoid blocking the main processing loop.
    Implements rate limiting to prevent storage overflow.
    
    Output Format (YOLO-compatible):
        data/training_collection/
        ├── images/
        │   └── {sample_id}.jpg
        ├── labels/
        │   └── {sample_id}.txt
        └── metadata/
            └── {sample_id}.json
    """
    
    # Rate limiting
    MIN_INTERVAL_SECONDS = 2.0  # Minimum time between saves
    MAX_QUEUE_SIZE = 50  # Maximum pending samples
    
    # Confidence thresholds for "confusion" detection
    CONFUSION_MIN = 0.30
    CONFUSION_MAX = 0.55
    
    def __init__(
        self,
        output_dir: str = "data/training_collection",
        enabled: bool = True
    ):
        """
        Initialize the data collector.
        
        Args:
            output_dir: Base directory for collected samples
            enabled: Whether collection is active
        """
        self.output_dir = Path(output_dir)
        self.enabled = enabled
        self.last_save_time = 0.0
        
        # Create directory structure
        (self.output_dir / "images").mkdir(parents=True, exist_ok=True)
        (self.output_dir / "labels").mkdir(parents=True, exist_ok=True)
        (self.output_dir / "metadata").mkdir(parents=True, exist_ok=True)
        
        # Background processing
        self._queue: queue.Queue = queue.Queue(maxsize=self.MAX_QUEUE_SIZE)
        self._running = False
        self._worker_thread: Optional[threading.Thread] = None
        
        # Statistics
        self.stats = {
            TriggerType.LOW_CONFIDENCE: 0,
            TriggerType.ACCIDENT: 0,
            TriggerType.LOW_VISIBILITY: 0,
            TriggerType.MANUAL: 0
        }
        
        self._start_worker()
        logger.info(f"DataCollector initialized. Output: {self.output_dir}")
    
    def _start_worker(self) -> None:
        """Start background worker thread."""
        self._running = True
        self._worker_thread = threading.Thread(
            target=self._worker_loop,
            name="DataCollectorWorker",
            daemon=True
        )
        self._worker_thread.start()
    
    def _worker_loop(self) -> None:
        """Background loop that processes the save queue."""
        while self._running:
            try:
                sample = self._queue.get(timeout=1.0)
                self._save_sample(sample)
                self._queue.task_done()
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Worker error: {e}")
    
    def _save_sample(self, sample: CollectionSample) -> None:
        """Save a single sample to disk in YOLO format."""
        sample_id = sample.sample_id
        
        # 1. Save image
        img_path = self.output_dir / "images" / f"{sample_id}.jpg"
        cv2.imwrite(str(img_path), sample.frame)
        
        # 2. Save YOLO annotations
        label_path = self.output_dir / "labels" / f"{sample_id}.txt"
        h, w = sample.frame.shape[:2]
        
        with open(label_path, "w") as f:
            for det in sample.detections:
                # Convert box to YOLO format (normalized center_x, center_y, width, height)
                x1, y1, x2, y2 = det["box"]
                cx = ((x1 + x2) / 2) / w
                cy = ((y1 + y2) / 2) / h
                bw = (x2 - x1) / w
                bh = (y2 - y1) / h
                class_id = det.get("class", 2)  # Default to car
                
                f.write(f"{class_id} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}\n")
        
        # 3. Save metadata
        meta_path = self.output_dir / "metadata" / f"{sample_id}.json"
        metadata = {
            "trigger": sample.trigger.value,
            "timestamp": sample.timestamp,
            "datetime": datetime.fromtimestamp(sample.timestamp).isoformat(),
            "detection_count": len(sample.detections),
            "confidences": [d.get("conf", 0) for d in sample.detections],
            **sample.metadata
        }
        
        with open(meta_path, "w") as f:
            json.dump(metadata, f, indent=2)
        
        self.stats[sample.trigger] += 1
        logger.debug(f"Saved sample: {sample_id} ({sample.trigger.value})")
    
    def collect(
        self,
        frame: np.ndarray,
        detections: List[dict],
        trigger: TriggerType,
        metadata: Optional[Dict] = None
    ) -> bool:
        """
        Queue a frame for collection.
        
        Args:
            frame: The video frame
            detections: List of detection dictionaries
            trigger: Why this sample is being collected
            metadata: Optional additional metadata
            
        Returns:
            True if queued successfully
        """
        if not self.enabled:
            return False
        
        # Rate limiting
        now = time.time()
        if now - self.last_save_time < self.MIN_INTERVAL_SECONDS:
            return False
        
        try:
            sample = CollectionSample(
                frame=frame.copy(),
                detections=detections,
                trigger=trigger,
                metadata=metadata or {}
            )
            
            self._queue.put_nowait(sample)
            self.last_save_time = now
            return True
            
        except queue.Full:
            logger.warning("Collection queue full, dropping sample")
            return False
    
    def should_collect_low_confidence(self, detections: List[dict]) -> bool:
        """
        Check if any detection shows model uncertainty.
        
        A detection in the "confusion zone" (30-55% confidence)
        indicates the model is unsure and this is valuable data.
        """
        for det in detections:
            conf = det.get("conf", 1.0)
            if self.CONFUSION_MIN <= conf <= self.CONFUSION_MAX:
                return True
        return False
    
    def get_stats(self) -> Dict[str, int]:
        """Return collection statistics."""
        return {k.value: v for k, v in self.stats.items()}
    
    def stop(self) -> None:
        """Stop the background worker."""
        self._running = False
        if self._worker_thread:
            self._worker_thread.join(timeout=5.0)
        logger.info(f"DataCollector stopped. Total samples: {sum(self.stats.values())}")
