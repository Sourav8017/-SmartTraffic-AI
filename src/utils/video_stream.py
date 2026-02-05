import cv2
import time
from threading import Thread

class VideoStream:
    def __init__(self, src=0, name="VideoStream"):
        self.src = src
        self.name = name
        self.stream = None
        self.stopped = False
        self.grabbed = False
        self.frame = None
        self.reconnect_delay = 5 # seconds
        
        self.playlist = []
        self.playlist_index = 0
        
        import os
        if isinstance(self.src, str) and os.path.isdir(self.src):
            # Create playlist from directory
            valid_exts = (".mp4", ".avi", ".mov", ".mkv")
            self.playlist = [os.path.join(self.src, f) for f in os.listdir(self.src) 
                             if f.lower().endswith(valid_exts)]
            self.playlist.sort()
            if not self.playlist:
                print(f"[{self.name}] No video files found in {self.src}")
                self.src = 0 # Fallback
            else:
                print(f"[{self.name}] Loaded playlist with {len(self.playlist)} videos.")
                self.src = self.playlist[self.playlist_index]
        
        self.connect()

    def connect(self):
        """Attempts to connect to the video source."""
        print(f"[{self.name}] Connecting to source: {self.src}")
        if self.stream is not None:
            self.stream.release()
            
        self.stream = cv2.VideoCapture(self.src)
        if not self.stream.isOpened():
            print(f"[{self.name}] Failed to open source. Retrying in {self.reconnect_delay}s...")
            return False
        
        self.grabbed, self.frame = self.stream.read()
        if not self.grabbed:
            print(f"[{self.name}] Source opened but failed to read frame.")
            return False
            
        print(f"[{self.name}] Connection successful.")
        return True

    def start(self):
        """Starts the thread to read frames from the video stream."""
        t = Thread(target=self.update, name=self.name, args=())
        t.daemon = True
        t.start()
        return self

    def update(self):
        """Keep looping infinitely until the thread is stopped."""
        while True:
            if self.stopped:
                return

            if not self.stream.isOpened():
                if not self.connect():
                    time.sleep(self.reconnect_delay)
                    continue

            (grabbed, frame) = self.stream.read()
            
            if not grabbed:
                # Video ended or Camera disconnected
                if self.playlist:
                    # Move to next video in playlist
                    print(f"[{self.name}] Video ended. Switching to next in playlist.")
                    self.playlist_index = (self.playlist_index + 1) % len(self.playlist)
                    self.src = self.playlist[self.playlist_index]
                    self.connect()
                    continue
                elif isinstance(self.src, str) and not self.src.startswith("rtsp"):
                     # Single file loop
                     print(f"[{self.name}] End of file, looping...")
                     self.stream.set(cv2.CAP_PROP_POS_FRAMES, 0)
                     continue
                else:
                    self.grabbed = False
                    print(f"[{self.name}] Connection lost. Reconnecting...")
                    self.stream.release()
                    time.sleep(self.reconnect_delay)
                    continue

            self.grabbed = grabbed
            self.frame = frame

    def read(self):
        """Return the most recently read frame."""
        return self.frame

    def stop(self):
        """Indicate that the thread should be stopped."""
        self.stopped = True

    def is_opened(self):
        return self.stream and self.stream.isOpened()
