"""
SmartTraffic AI - Industry-Grade Dashboard
Clean, dark-mode dashboard with real-time traffic monitoring.
"""
import streamlit as st
import sqlite3
import pandas as pd
import time
import os
from pathlib import Path

# === PAGE CONFIG (Must be first) ===
st.set_page_config(
    layout="wide",
    page_title="SmartTraffic AI",
    page_icon="🚦",
    initial_sidebar_state="expanded"
)

# === LOAD CSS ===
def inject_css():
    css_path = Path(__file__).parent / "styles.css"
    if css_path.exists():
        with open(css_path) as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

inject_css()

# === DATABASE ===
DB_PATH = "traffic_data.db"

@st.cache_data(ttl=2)
def load_traffic_data():
    if not os.path.exists(DB_PATH):
        return pd.DataFrame(), pd.DataFrame()
    try:
        conn = sqlite3.connect(DB_PATH)
        incidents = pd.read_sql_query(
            "SELECT * FROM incidents ORDER BY timestamp DESC LIMIT 5", conn
        )
        stats = pd.read_sql_query(
            "SELECT * FROM traffic_stats ORDER BY timestamp DESC LIMIT 100", conn
        )
        conn.close()
        return incidents, stats
    except Exception as e:
        st.error(f"Database error: {e}")
        return pd.DataFrame(), pd.DataFrame()

# === COMPONENTS ===
def render_kpi_card(label: str, value: str, trend: str = None, trend_up: bool = True):
    trend_html = ""
    if trend:
        trend_class = "trend-up" if trend_up else "trend-down"
        arrow = "↗" if trend_up else "↘"
        trend_html = f'<div class="kpi-trend {trend_class}">{arrow} {trend}</div>'
    
    st.markdown(f"""
    <div class="bento-card">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{value}</div>
        {trend_html}
    </div>
    """, unsafe_allow_html=True)

def render_status_badge(has_incident: bool):
    if has_incident:
        st.markdown("""
        <div style="display: flex; align-items: center; margin-bottom: 20px;">
            <span class="status-dot status-alert"></span>
            <span style="color: #ef4444; font-weight: 600; font-size: 14px;">INCIDENT DETECTED</span>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div style="display: flex; align-items: center; margin-bottom: 20px;">
            <span class="status-dot status-normal"></span>
            <span style="color: #10b981; font-weight: 600; font-size: 14px;">ALL SYSTEMS NORMAL</span>
        </div>
        """, unsafe_allow_html=True)

def render_alert_card(alert_type: str, timestamp, description: str):
    if isinstance(timestamp, str):
        # Handle ISO strings
        try:
            dt = pd.to_datetime(timestamp)
            time_str = dt.strftime('%H:%M:%S')
        except:
            time_str = "Unknown Time"
    else:
        # Handle float/int unix timestamps
        try:
            time_str = time.strftime('%H:%M:%S', time.localtime(timestamp))
        except:
            time_str = "Unknown Time"
            
    st.markdown(f"""
    <div class="alert-card">
        <div class="alert-title">🚨 {alert_type}</div>
        <div class="alert-time">{time_str}</div>
        <div class="alert-desc">{description}</div>
    </div>
    """, unsafe_allow_html=True)

# === SIDEBAR ===
with st.sidebar:
    st.markdown("# 🚦 SmartTraffic")
    st.markdown("---")
    page = st.radio(
        "Navigation",
        ["📊 Dashboard", "📈 Analytics", "⚙️ Settings"],
        label_visibility="collapsed"
    )
    st.markdown("---")
    st.markdown("##### System Info")
    st.caption(f"Last Updated: {time.strftime('%H:%M:%S')}")
    st.caption("Version: 2.0.0")

# === MAIN CONTENT ===
incidents, stats = load_traffic_data()

# Header
st.markdown("# Traffic Command Center")
# Convert timestamp to float (handle both unix epoch and ISO string)
try:
    ts_val = incidents.iloc[0]['timestamp']
    if isinstance(ts_val, str):
        # Convert ISO string to unix timestamp
        latest_ts = pd.to_datetime(ts_val).timestamp()
    else:
        latest_ts = float(ts_val)
except:
    latest_ts = 0

has_recent_incident = not incidents.empty and time.time() - latest_ts < 300
render_status_badge(has_recent_incident)

# KPI Row
col1, col2, col3, col4 = st.columns(4)

total_vehicles = int(stats['vehicle_count'].sum()) if not stats.empty else 0
avg_count = int(stats['vehicle_count'].mean()) if not stats.empty else 0
incident_count = len(incidents) if not incidents.empty else 0

with col1:
    render_kpi_card("Total Vehicles", f"{total_vehicles:,}", "+12% today", True)
with col2:
    render_kpi_card("Avg per Lane", f"{avg_count}", "Stable", True)
with col3:
    render_kpi_card("Active Incidents", f"{incident_count}", "Action Req" if incident_count > 0 else "None", incident_count == 0)
with col4:
    render_kpi_card("System Health", "98%", "+2%", True)

st.markdown("<br>", unsafe_allow_html=True)

# Main Grid
col_chart, col_alerts = st.columns([2, 1])

with col_chart:
    st.markdown("### 📈 Live Traffic Density")
    st.markdown('<div class="bento-card">', unsafe_allow_html=True)
    if not stats.empty:
        chart_data = stats.pivot_table(
            index='timestamp', 
            columns='lane_id', 
            values='vehicle_count', 
            fill_value=0
        )
        st.line_chart(chart_data, use_container_width=True)
    else:
        st.info("Awaiting traffic data...")
    st.markdown('</div>', unsafe_allow_html=True)

with col_alerts:
    st.markdown("### 🚨 Recent Alerts")
    if not incidents.empty:
        for _, row in incidents.iterrows():
            render_alert_card(
                row['type'],
                row['timestamp'],
                row['description']
            )
    else:
        st.markdown("""
        <div class="bento-card" style="text-align: center; padding: 40px;">
            <div style="font-size: 48px; margin-bottom: 10px;">✅</div>
            <div style="color: #9ca3af;">No active alerts</div>
        </div>
        """, unsafe_allow_html=True)

# Footer
st.markdown("---")
st.markdown("""
<div style="text-align: center; color: #6b7280; font-size: 12px;">
    SmartTraffic AI v2.0 • Real-time Traffic Monitoring System
</div>
""", unsafe_allow_html=True)

# Auto-refresh
time.sleep(3)
st.rerun()
