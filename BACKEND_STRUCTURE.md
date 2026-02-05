# BACKEND_STRUCTURE.md (SmartTraffic AI)

## 1. Architecture Overview
**Pattern**: Monolithic Edge Application.
- **Core Engine**: `main.py` (Python Loop) -> Handles Detection, Counting, Signals.
- **Data Layer**: SQLite (Embedded) -> Stores logs locally.
- **Presentation**: Streamlit -> Reads directly from SQLite (Read-Only access).
- **Hardware**: Serial Comm (UART) -> Sends byte commands to Arduino/ESP32.

## 2. Database Schema (SQLite)
**File**: `traffic_data.db`

### Table: `traffic_stats`
Stores high-frequency density logs (every 5 seconds) for analytics.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique Log ID |
| `timestamp` | DATETIME | DEFAULT CURRENT_TIMESTAMP | Time of record |
| `lane_id` | TEXT | NOT NULL | e.g., "Lane 1", "Lane 2" |
| `vehicle_count` | INTEGER | NOT NULL | Number of vehicles detected |

### Table: `incidents`
Stores critical events (Accidents, Low Visibility).

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique Incident ID |
| `timestamp` | DATETIME | DEFAULT CURRENT_TIMESTAMP | Time of event |
| `type` | TEXT | NOT NULL | "COLLISION", "LOW_VISIBILITY" |
| `description` | TEXT | - | Human-readable details |
| `snapshot_path` | TEXT | - | Path to saved image (`data/accident_X.jpg`) |
| `is_verified` | INTEGER | DEFAULT 0 | 0=Pending, 1=Confirmed (Human) |

## 3. Data Flow Contracts

### Write Path (AI Engine)
- **Source**: `AccidentDetector` and `main.py`.
- **Action**: Uses `DatabaseManager` class to execute INSERT queries.
- **Concurrency**: SQLite handles concurrent writes effectively for this volume; `check_same_thread=False` may be needed if threading is expanded.

### Read Path (Dashboard)
- **Source**: `dashboard.py` (Streamlit).
- **Action**: Polling (every `refresh_rate` seconds).
- **Query**:
  - `SELECT * FROM traffic_stats ORDER BY timestamp DESC LIMIT 50` (Live Graph)
  - `SELECT * FROM incidents ORDER BY timestamp DESC LIMIT 10` (Alert Feed)

## 4. Hardware Interface (Serial)
Communication with the Traffic Light Controller (Arduino).

- **Connection**: USB Serial (`/dev/ttyUSB0` or `COM3`).
- **Baud Rate**: 9600.
- **Protocol**: ASCII String over UART.
  - Format: `{LaneID}:{State}\n`
  - Example: `Lane 1:G\n` (Turn Lane 1 Green)
  - Example: `Lane 2:R\n` (Turn Lane 2 Red)

## 5. Security & Validation
- **Input Validation**: `config.py` validates Environment Variables (types).
- **Snapshot Integrity**: Images are saved with strictly generated timestamps to prevent overwrites.
- **Failsafe**: If DB is locked/corrupt, the Main Engine logs to Console and **continues running** (Traffic Control is prioritized over Logging).
