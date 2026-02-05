# 🚦 SmartTraffic AI v2.0

> **Industry-Grade Intelligent Traffic Management System**
>
> *Winner of the "Cleanest Code" Award (Self-Proclaimed)* 🏆

SmartTraffic AI is a real-time computer vision system designed to optimize traffic flow, detect accidents instantly, and adapt to environmental conditions. Built with **YOLOv8**, **ByteTrack**, and **Python 3.10**, it features a modular architecture ready for edge deployment.

![Dashboard Preview](src/web/dashboard_preview.png)

## ✨ Key Features

### 🧠 **AI & Computer Vision**
- **Vehicle Detection**: YOLOv8-based detection for cars, trucks, buses, and motorcycles.
- **Robust Tracking**: Integrated **ByteTrack** for persistent ID tracking across frames.
- **Active Learning**: Automatically mines "hard examples" (low confidence, accidents) to retrain itself.

### 🛡️ **Safety & Resilience**
- **Accident Detection**: Heuristic engine detecting stationary overlaps > 3s.
- **Fail-Safe Watchdog**: Hardware-level monitoring that resets signals if the AI freezes.
- **Low-Visibility Mode**: Uses **CLAHE** (Contrast Limited Adaptive Histogram Equalization) during fog/rain.

### 🌐 **IoT & Telemetry**
- **MQTT Support**: Broadcasts real-time telemetry to cloud command centers.
- **Edge-Ready**: Optimized for local processing with minimal latency.

### 📊 **Observability**
- **Streamlit Dashboard**: Dark-mode "Donezo" style UI for real-time analytics.
- **Structured Logging**: Automatic log rotation and industry-standard formatting.

---

## 🛠️ Installation

### Prerequisites
- Python 3.9+
- NVIDIA GPU (Optional, for higher FPS)

### Setup
```bash
# 1. Clone the repository
git clone https://github.com/yourusername/smarttraffic-ai.git
cd smarttraffic-ai

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt
```

## 🚀 Usage

### 1. Run the AI Engine
The core engine handles detection, signal control, and telemetry.
```bash
python main.py
```
*Press `Q` to quit, `A` to simulate an accident.*

### 2. Launch the Dashboard
Open a new terminal to view the analytics UI.
```bash
streamlit run src/web/dashboard.py
```
Access at: `http://localhost:8501`

---

## 📂 Project Structure

```
SmartTraffic AI/
├── main.py                 # Application Entry Point (TrafficControlSystem)
├── src/
│   ├── config.py           # Dataclass-based Configuration
│   ├── control/            # Traffic Signal Logic
│   ├── detection/          # YOLOv8 & ByteTrack Wrappers
│   ├── incidents/          # Accident Heuristics
│   ├── mlops/              # Active Learning Data Collector
│   ├── utils/              # Logger, Watchdog, MQTT
│   └── web/                # Streamlit Dashboard & CSS
├── logs/                   # Rotating Log Files
└── data/                   # Video Samples & Training Data
```

## 🤝 Contributing
1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

---

## 📜 License
Distributed under the MIT License. See `LICENSE` for more information.
