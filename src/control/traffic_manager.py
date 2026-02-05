import time
from enum import Enum
from src.control.gpio_adapter import GPIOFactory
# from src.config import Config (Implicit dependency via main usually, but good to import if needed)

class SignalState(Enum):
    RED = "RED"
    GREEN = "GREEN"
    YELLOW = "YELLOW"

class TrafficSignalController:
    def __init__(self, config):
        self.gpio = GPIOFactory.create(config.SERIAL_PORT)
        self.lanes = ["Lane 1", "Lane 2", "Lane 3", "Lane 4"]
        self.current_lane_idx = 0
        self.state_start_time = time.time()
        
        # Timing Configuration (seconds)
        self.min_green_time = 10
        self.max_green_time = 60
        self.yellow_time = 3
        self.current_green_duration = self.min_green_time

        # Init: Start Lane 1 Green
        self.current_state = SignalState.GREEN
        self.gpio.set_signal(self.lanes[0], "GREEN")
        for i in range(1, 4):
            self.gpio.set_signal(self.lanes[i], "RED")

    def update(self, lane_counts, disaster_mode=False):
        """
        Main logic loop called every frame (or periodically).
        lane_counts: dict {'Lane 1': 5, ...}
        """
        if disaster_mode:
             self._flash_amber()
             return

        now = time.time()
        elapsed = now - self.state_start_time
        
        current_lane = self.lanes[self.current_lane_idx]
        
        # State Machine
        if self.current_state == SignalState.GREEN:
            # Check if we should switch
            if elapsed >= self.current_green_duration:
                # Switch to Yellow
                self.gpio.set_signal(current_lane, "YELLOW")
                self.current_state = SignalState.YELLOW
                self.state_start_time = now
                print(f"[Signal] {current_lane} -> YELLOW")

        elif self.current_state == SignalState.YELLOW:
            if elapsed >= self.yellow_time:
                # Switch to Red
                self.gpio.set_signal(current_lane, "RED")
                print(f"[Signal] {current_lane} -> RED")
                
                # Move to next Lane
                self.current_lane_idx = (self.current_lane_idx + 1) % len(self.lanes)
                next_lane = self.lanes[self.current_lane_idx]
                
                # Calculate Duration for Next Lane based on density
                count = lane_counts.get(next_lane, 0)
                self.current_green_duration = self._calculate_duration(count)
                
                # Switch Next Lane to Green
                self.gpio.set_signal(next_lane, "GREEN")
                self.current_state = SignalState.GREEN
                self.state_start_time = now
                print(f"[Signal] {next_lane} -> GREEN (Duration: {self.current_green_duration}s, Cars: {count})")
    
    def _calculate_duration(self, vehicle_count):
        """Adaptive Algorithm: more cars = more time"""
        # Base time + 2s per car, capped at max
        duration = self.min_green_time + (vehicle_count * 2)
        return min(duration, self.max_green_time)

    def _flash_amber(self):
        # Implementation for "Caution Mode"
        # Just log for now to avoid spamming console in loop
        # In real system, this would toggle state every second
        pass

    def get_signal_states(self):
        """Returns a dict of signal states for UI display."""
        states = {}
        for i, lane in enumerate(self.lanes):
            if i == self.current_lane_idx:
                states[lane] = self.current_state.value
            else:
                states[lane] = "RED"
        return states

    def cleanup(self):
        self.gpio.cleanup()
