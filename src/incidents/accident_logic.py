import numpy as np
import cv2
import time

class AccidentDetector:
    def __init__(self, db_manager):
        self.db = db_manager
        # Track potential accidents: { id: { 'frames_stationary': 0, 'last_pos': (x,y), 'start_time': t } }
        self.candidates = {}
        self.verification_frames = 90 # 3 seconds @ 30fps
        self.min_overlap_area = 500 # minimum overlap area in pixels to consider collision
        self.last_alert_time = 0
        self.alert_cooldown = 30 # seconds

    def detect(self, detections, frame):
        """
        Scan detections for overlapping boxes + stationary behavior.
        Returns: True if accident confirmed (to trigger UI alert), incident_info dict or None
        """
        
        # 1. Identify Overlapping Boxes
        overlaps = self._find_overlaps(detections)
        
        if not overlaps:
            self.candidates.clear()
            return None

        confirmed_accident = None

        # 2. Track stationery behavior for overlaps
        # Simple ID tracking is hard without a Tracker (Sort/DeepSort).
        # For MVP/heuristic, we assume if we see an overlap in roughly the same spot for 3s, it's a crash.
        
        # Current simplified logic: taking the center of the overlap region as a "hash"
        current_overlaps = {}
        
        for ov in overlaps:
            # Overlap signature: (center_x // 20, center_y // 20) -> coarse grid to allow jitter
            cx, cy = ov['center']
            key = (cx // 20, cy // 20) 
            current_overlaps[key] = ov

        # Update candidates
        active_keys = set(current_overlaps.keys())
        existing_keys = set(self.candidates.keys())
        
        # New Candidates
        for k in active_keys - existing_keys:
            self.candidates[k] = {
                'frames': 1,
                'start_time': time.time(),
                'box': current_overlaps[k]['box']
            }

        # Existing Candidates -> Increment
        for k in active_keys & existing_keys:
            self.candidates[k]['frames'] += 1
            
            # Check Verification Buffer
            if self.candidates[k]['frames'] >= self.verification_frames:
                # Trigger Alert if cooldown passed
                if time.time() - self.last_alert_time > self.alert_cooldown:
                    self.last_alert_time = time.time()
                    confirmed_accident = self._trigger_alert(current_overlaps[k], frame)

        # Remove Old
        for k in existing_keys - active_keys:
            del self.candidates[k]
            
        return confirmed_accident

    def _find_overlaps(self, detections):
        overlaps = []
        for i in range(len(detections)):
            for j in range(i + 1, len(detections)):
                box1 = detections[i]['box']
                box2 = detections[j]['box']
                
                area, intersection_box = self._calculate_intersection(box1, box2)
                
                if area > self.min_overlap_area:
                    # Check velocity vector? (Requires tracker)
                    # For MVP, overlap is the primary trigger for potential crash
                    cx = (intersection_box[0] + intersection_box[2]) // 2
                    cy = (intersection_box[1] + intersection_box[3]) // 2
                    overlaps.append({
                        'box': intersection_box,
                        'center': (cx, cy),
                        'area': area
                    })
        return overlaps

    def _calculate_intersection(self, b1, b2):
        # b = [x1, y1, x2, y2]
        x_left = max(b1[0], b2[0])
        y_top = max(b1[1], b2[1])
        x_right = min(b1[2], b2[2])
        y_bottom = min(b1[3], b2[3])

        if x_right < x_left or y_bottom < y_top:
            return 0.0, None

        area = (x_right - x_left) * (y_bottom - y_top)
        return area, [x_left, y_top, x_right, y_bottom]

    def _trigger_alert(self, overlap_info, frame):
        print("[AccidentDetector] *** ACCIDENT CONFIRMED ***")
        
        # Save snapshot
        timestamp = int(time.time())
        filename = f"data/accident_{timestamp}.jpg"
        cv2.imwrite(filename, frame)
        
        # Log to DB
        self.db.log_incident("COLLISION", "Vehicles overlapping and stationary > 3s", filename)
        
        # TODO: Send Email/SMS hook
        
        return {
            'location': overlap_info['center'],
            'snapshot': filename
        }
