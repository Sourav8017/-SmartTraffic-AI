import time

class AbstractGPIO:
    def setup(self):
        raise NotImplementedError
    
    def set_signal(self, lane, state):
        """State: 'RED', 'GREEN', 'YELLOW', 'OFF'"""
        raise NotImplementedError
    
    def cleanup(self):
        raise NotImplementedError

class MockGPIO(AbstractGPIO):
    def setup(self):
        print("[MockGPIO] Initialized. Ready to engage virtual signals.")

    def set_signal(self, lane, state):
        print(f"[MockGPIO] SIGNAL UPDATE: {lane} -> {state}")

    def cleanup(self):
        print("[MockGPIO] Cleanup complete.")

class RealGPIO(AbstractGPIO):
    def __init__(self, port, baud_rate=9600):
        self.port = port
        self.baud_rate = baud_rate
        self.serial_conn = None

    def setup(self):
        try:
            import serial
            self.serial_conn = serial.Serial(self.port, self.baud_rate, timeout=1)
            time.sleep(2) # Wait for Arduino reset
            print(f"[RealGPIO] Connected to {self.port}")
        except Exception as e:
            print(f"[RealGPIO] Error connecting: {e}")
            raise e

    def set_signal(self, lane, state):
        if self.serial_conn and self.serial_conn.is_open:
            # Protocol: "L1:G\n" (Lane 1 Green)
            msg = f"{lane}:{state[0]}\n" # taking first char G/R/Y
            self.serial_conn.write(msg.encode())
            print(f"[RealGPIO] Sent: {msg.strip()}")

    def cleanup(self):
        if self.serial_conn and self.serial_conn.is_open:
            self.serial_conn.close()

class GPIOFactory:
    @staticmethod
    def create(port=None):
        if port:
            try:
                gpio = RealGPIO(port)
                gpio.setup()
                return gpio
            except Exception:
                print("Falling back to MockGPIO due to connection failure.")
                pass
        
        gpio = MockGPIO()
        gpio.setup()
        return gpio
