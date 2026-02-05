# SmartTraffic AI - Frontend Design System ("Donezo" Theme)

A clean, card-based "Bento" aesthetic focusing on rounded corners, soft shadows, and a unified green accent palette.

## 1. Core Layout
- **Structure**: Fixed left sidebar for navigation, fluid grid for content.
- **Card Design**:
    - Border Radius: `16px`
    - Shadow: `0px 4px 6px rgba(0,0,0,0.05)`
    - Padding: `24px`
    - Background: Pure White (`#FFFFFF`) in Light Mode.

## 2. Color Palette

### Light Mode
- **Background**: `#F9FAFB` (Cool Gray 50)
- **Primary Accent**: `#106E3E` (Donezo Green)
- **Text Primary**: `#111827` (Gray 900)
- **Text Secondary**: `#6B7280` (Gray 500)
- **Card Border**: `1px solid #E5E7EB`

### Dark Mode
- **Background**: `#121212` (Deep Charcoal)
- **Primary Accent**: `#2D5A3F` (Sage Green)
- **Text Primary**: `#F9FAFB` (Gray 50)
- **Card Background**: `#1E1E1E` (Slate Grey)
- **Card Border**: `None`

## 3. Typography
- **Font Family**: 'Inter', sans-serif.
- **KPI Numbers**: Bold, 32px+.
- **Labels**: Medium, 14px, Uppercase tracking.

## 4. Components

### KPI Card
A rounded card displaying a single key metric.
- **Content**: Label (Top Left), Big Number (Center Left), Trend Icon (Top Right).
- **Style**: White bg, light border.

### Alert Pulse
Visual indicator for accidents.
- **Animation**: CSS keyframe pulse.
- **Color**: Red (`#EF4444`) for accidents, Green (`#10AA50`) for normal.

## 5. CSS Classes (Streamlit)
We will inject these classes via `st.markdown`:
- `.metric-card`: The main container for numbers.
- `.nav-item`: Sidebar buttons.
- `.status-pulse`: The glowing indicator.
