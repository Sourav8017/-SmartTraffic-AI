import cv2
import numpy as np

class LaneCounter:
    def __init__(self, frame_width=640, frame_height=480):
        # Define 4 lanes (Quadrants for simplicity in MVP)
        # Ideally, these should be configurable via a config file or UI
        mid_x = frame_width // 2
        mid_y = frame_height // 2
        
        # Lane 1: Top-Left, Lane 2: Top-Right, Lane 3: Bottom-Left, Lane 4: Bottom-Right
        self.lanes = {
            "Lane 1": np.array([[0,0], [mid_x, 0], [mid_x, mid_y], [0, mid_y]]),
            "Lane 2": np.array([[mid_x,0], [frame_width, 0], [frame_width, mid_y], [mid_x, mid_y]]),
            "Lane 3": np.array([[0,mid_y], [mid_x, mid_y], [mid_x, frame_height], [0, frame_height]]),
            "Lane 4": np.array([[mid_x,mid_y], [frame_width, mid_y], [frame_width, frame_height], [mid_x, frame_height]])
        }

    def count_vehicles(self, detections):
        """
        Counts vehicles in each lane based on the center point of their bounding box.
        Returns: Dict { 'Lane 1': count, ... }
        """
        counts = {lane: 0 for lane in self.lanes}
        
        for det in detections:
            x1, y1, x2, y2 = det['box']
            center_x = (x1 + x2) // 2
            center_y = (y1 + y2) // 2
            center_point = (center_x, center_y)
            
            for lane_name, polygon in self.lanes.items():
                # Check if point is inside polygon
                # measureDist=False returns +1 if inside, -1 if outside, 0 if on edge
                result = cv2.pointPolygonTest(polygon, center_point, False)
                if result >= 0:
                    counts[lane_name] += 1
                    det['lane'] = lane_name # Tag detection with lane
                    break # Assume vehicle is in only one lane
                    
        return counts

    def draw_lanes(self, frame, counts):
        """Draws lane boundaries and counts on the frame."""
        overlay = frame.copy()
        alpha = 0.3
        
        colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]
        
        for i, (lane_name, polygon) in enumerate(self.lanes.items()):
            color = colors[i % len(colors)]
            
            # Draw polygon
            cv2.polylines(overlay, [polygon], True, color, 2)
            
            # Draw semi-transparent fill
            cv2.fillPoly(overlay, [polygon], color)
            
            # Draw Label
            cx, cy = np.mean(polygon, axis=0).astype(int)
            label = f"{lane_name}: {counts[lane_name]}"
            cv2.putText(frame, label, (cx - 50, cy), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            
        cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)
        return frame
