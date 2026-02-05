# IMPLEMENTATION_PLAN.md (SmartTraffic AI)

## 1. Phase 1: Foundation & Core Detection
**Goal**: Get the camera running and detecting vehicles.

- [ ] **Step 1.1: Project Setup**
  - Initialize Git repository.
  - Create Virtual Environment (`python -m venv venv`).
  - Create `requirements.txt` (ultralytics, opencv, etc.).
  - Run `pip install -r requirements.txt`.
- [ ] **Step 1.2: Configuration Infrastructure**
  - Create `.env.example` and `.env`.
  - Implement `src/config.py` using `python-dotenv`.
  - **Test**: Run `python -c "from src.config import Config; print(Config.CAMERA_ID)"`.
- [ ] **Step 1.3: Video Stream Component**
  - Implement `src/utils/video_stream.py`.
  - Feature: Reconnection logic for lost feeds.
  - **Validation**: Display live feed in a simple OpenCV window.
- [ ] **Step 1.4: Object Detection Wrapper**
  - Implement `src/detection/detector.py` class `VehicleDetector`.
  - Load YOLOv8n model.
  - Filter classes for Vehicles only (Car, Bus, Truck, Motorcycle).
  - **Validation**: Draw bounding boxes on the live feed.
- [ ] **Step 1.5: Visibility Monitor**
  - Add `VisibilityMonitor` class to `detector.py`.
  - Logic: Histogram/Contrast check for fog/darkness.

## 2. Phase 2: Traffic Logic & Hardware Abstraction
**Goal**: Count cars and decide signal states.

- [ ] **Step 2.1: Lane Logic**
  - Implement `src/detection/lane_counter.py`.
  - Define 4 quadrants/polygons.
  - Logic: Ray-casting (`cv2.pointPolygonTest`) to map car center -> Lane ID.
- [ ] **Step 2.2: Hardware Interface (GPIO)**
  - Implement `src/control/gpio_adapter.py`.
  - Create `AbstractGPIO`, `MockGPIO` (Print statements), `RealGPIO` (PySerial to Arduino).
  - Factory pattern to select based on `.env` config.
- [ ] **Step 2.3: Signal Controller**
  - Implement `src/control/traffic_manager.py`.
  - State Machine: RED -> GREEN -> YELLOW -> RED.
  - Adaptive Logic: `calculate_wait_weight(density)` to adjust Green duration.

## 3. Phase 3: Data & Incidents
**Goal**: Persist data and detect crashes.

- [ ] **Step 3.1: Database Layer**
  - Implement `src/database/db_manager.py`.
  - Setup SQLite tables: `traffic_stats` (time series), `incidents` (events).
- [ ] **Step 3.2: Accident Heuristics**
  - Implement `src/incidents/accident_logic.py`.
  - Logic A: Overlapping Bounding Boxes > Threshold.
  - Logic B: **Verification Buffer** (Objects stationary for > 3 seconds).
- [ ] **Step 3.3: Incident Logging**
  - On confirmed accident: Save Snapshot frame to `data/`.
  - Insert record into `incidents` table.

## 4. Phase 4: Integration
**Goal**: Connect the loops.

- [ ] **Step 4.1: Main Loop**
  - Create `main.py`.
  - Sequence: Read Frame -> Detect -> Count -> Update Signals -> Check Accidents -> Log -> Display.
  - **Failsafe**: If Visibility is low, force Signal Controller to "Disaster Mode".

## 5. Phase 5: Dashboard & UX
**Goal**: User Interface for TMC.

- [ ] **Step 5.1: Streamlit Dashboard**
  - Create `src/web/dashboard.py`.
  - Layout: `st.metric` for densities, `st.image` for accident snapshots.
  - Data: Auto-refresh from SQLite every 2s.
- [ ] **Step 5.2: Startup Script**
  - Create `start_system.bat` to launch `main.py` in venv.

## 6. Verification & Quality Assurance
- [ ] **Test Case 1**: Block camera -> Verify Console prints "Low Visibility".
- [ ] **Test Case 2**: Show traffic video -> Verify Console logs signal changes ("Lane 1 -> GREEN").
- [ ] **Test Case 3**: Simulate crash (Video) -> Verify `traffic_data.db` has new Incident row.
