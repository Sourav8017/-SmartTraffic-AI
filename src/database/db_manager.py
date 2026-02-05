import sqlite3
import datetime
from src.config import Config

class DatabaseManager:
    def __init__(self):
        self.db_path = Config.DB_PATH
        self.init_db()

    def init_db(self):
        """Creates tables if they don't exist."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Traffic Stats Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS traffic_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                lane_id TEXT,
                vehicle_count INTEGER
            )
        ''')
        
        # Incidents Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                type TEXT,
                description TEXT,
                snapshot_path TEXT,
                is_verified INTEGER DEFAULT 0
            )
        ''')
        
        conn.commit()
        conn.close()
        print("[DB] Database initialized.")

    def log_density(self, lane_counts):
        """lane_counts: dict {'Lane 1': 5, ...}"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            timestamp = datetime.datetime.now()
            
            for lane, count in lane_counts.items():
                cursor.execute('INSERT INTO traffic_stats (timestamp, lane_id, vehicle_count) VALUES (?, ?, ?)', 
                               (timestamp, lane, count))
            
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"[DB] Error logging density: {e}")

    def log_incident(self, incident_type, description, snapshot_path=""):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            timestamp = datetime.datetime.now()
            
            cursor.execute('INSERT INTO incidents (timestamp, type, description, snapshot_path) VALUES (?, ?, ?, ?)',
                           (timestamp, incident_type, description, snapshot_path))
            
            conn.commit()
            conn.close()
            print(f"[DB] Incident logged: {incident_type}")
        except Exception as e:
            print(f"[DB] Error logging incident: {e}")
