import time
from threading import Thread

class Watchdog:
    def __init__(self, timeout=10, check_interval=1, callback=None):
        self.timeout = timeout
        self.check_interval = check_interval
        self.last_kick = time.time()
        self.running = False
        self.callback = callback
        
        self.monitor_thread = Thread(target=self._monitor)
        self.monitor_thread.daemon = True
        
    def start(self):
        self.running = True
        self.last_kick = time.time()
        self.monitor_thread.start()
        print("[Watchdog] Started. Timeout={}s".format(self.timeout))

    def kick(self):
        """Reset the timer."""
        self.last_kick = time.time()

    def _monitor(self):
        while self.running:
            time.sleep(self.check_interval)
            elapsed = time.time() - self.last_kick
            
            if elapsed > self.timeout:
                print(f"[Watchdog] ALERT: System frozen for {elapsed:.1f}s!")
                if self.callback:
                    self.callback()
                # In a real hardware system, we would trigger a GPIO reset here.
                # For now, we just keep alerting or try to restart logic.
                self.kick() # Reset to prevent spamming callback instantly

    def stop(self):
        self.running = False
