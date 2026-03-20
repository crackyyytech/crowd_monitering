# Crowd Monitoring System — Complete Documentation

## Table of Contents
1. [Project Overview](#1-project-overview)
2. [Tech Stack](#2-tech-stack)
3. [Project Structure](#3-project-structure)
4. [Installation & Setup](#4-installation--setup)
5. [Configuration](#5-configuration)
6. [Module Reference](#6-module-reference)
7. [API Reference](#7-api-reference)
8. [Database Schema](#8-database-schema)
9. [Frontend & UI](#9-frontend--ui)
10. [Features Guide](#10-features-guide)
11. [Performance & Optimization](#11-performance--optimization)
12. [Troubleshooting](#12-troubleshooting)

---

## 1. Project Overview

A real-time AI-powered crowd detection and monitoring system built with Flask and YOLOv8.
It monitors camera feeds to detect people, classify crowd density, trigger alerts, and
provide analytics through a web-based dashboard.

### Core Capabilities
- Real-time people detection via YOLOv8 (nano model)
- Single and multi-camera support (USB, RTSP, HTTP streams)
- Crowd density classification: Low / Medium / High / Danger
- Email and webhook alerting with configurable thresholds
- Heatmap visualization of crowd movement
- Predictive analytics (next-hour forecast, anomaly detection)
- Privacy filters (blur, pixelate, silhouette)
- Video recording and snapshot capture
- CSV / HTML / PDF report export
- System health monitoring
- Zone-based counting with polygon regions

---

## 2. Tech Stack

### Backend
| Library | Version | Purpose |
|---|---|---|
| Python | 3.8+ | Runtime |
| Flask | >=3.0.0 | Web framework |
| Flask-SocketIO | >=5.3.0 | WebSocket support |
| OpenCV | >=4.8.0 | Video capture & processing |
| Ultralytics (YOLOv8) | >=8.0.0 | Object detection |
| SQLite3 | built-in | Database |
| scikit-learn | >=1.3.0 | Predictive analytics |
| Matplotlib | >=3.8.0 | Chart generation |
| ReportLab | >=4.0.0 | PDF report generation |
| Pillow | >=10.0.0 | Image processing |
| psutil | >=5.9.0 | System metrics |
| NumPy | >=1.26.0 | Numerical processing |
| Pandas | >=2.1.0 | Data manipulation |
| Seaborn | >=0.13.0 | Statistical visualization |
| schedule | >=1.2.0 | Task scheduling |

### Frontend
| Technology | Purpose |
|---|---|
| HTML5 / CSS3 | Responsive dark-mode UI |
| Vanilla JavaScript | Client-side logic |
| Chart.js | Real-time charts |
| Socket.IO client | WebSocket communication |
| Web Audio API | Browser-based alarm sounds |

---

## 3. Project Structure

```
project/
├── app.py                    # Flask app, 80+ REST endpoints, WebSocket handlers
├── crowd_detector.py         # YOLOv8 detection engine
├── camera_manager.py         # Camera discovery and configuration
├── multi_camera_manager.py   # Multi-camera orchestration
├── database.py               # SQLite data persistence
├── config_manager.py         # JSON config with dot-notation access
├── alert_system.py           # Email/webhook alert triggering
├── notification_manager.py   # Persistent in-app notifications
├── predictive_analytics.py   # ML forecasting and anomaly detection
├── export_manager.py         # CSV/HTML/PDF export
├── heatmap_generator.py      # Crowd heatmap visualization
├── privacy_filter.py         # Face blur/pixelate/silhouette filters
├── snapshot_manager.py       # Snapshot capture and management
├── video_recorder.py         # AVI video recording
├── system_monitor.py         # CPU/memory/disk metrics
├── zone_manager.py           # Polygon zone-based counting
├── search_filter.py          # Advanced record search and filtering
├── config.json               # Runtime configuration file
├── requirements.txt          # Python dependencies
├── yolov8n.pt                # YOLOv8 nano model weights
├── crowd_data.db             # SQLite database
├── start.bat                 # Windows launcher
├── start.sh                  # Linux/macOS launcher
├── static/
│   ├── css/
│   │   ├── main.css
│   │   ├── style.css
│   │   ├── analytics.css
│   │   ├── multi_camera.css
│   │   └── system.css
│   └── js/
│       ├── dashboard.js
│       ├── analytics.js
│       ├── multi_camera.js
│       └── system.js
├── templates/
│   ├── index.html            # Main dashboard
│   ├── analytics.html        # Analytics & reporting
│   ├── multi_camera.html     # Multi-camera view
│   └── system_dashboard.html # System health
├── recordings/               # Saved AVI recordings
├── snapshots/                # Captured snapshots
├── heatmaps/                 # Saved heatmap images
└── exports/                  # CSV, HTML, PDF exports
```

---

## 4. Installation & Setup

### Prerequisites
- Python 3.8 or higher
- pip package manager
- Webcam or IP camera (RTSP/HTTP stream)

### Step 1 — Install dependencies

```bash
pip install -r requirements.txt
```

### Step 2 — Run the application

**Windows:**
```bat
start.bat
```

**Linux / macOS:**
```bash
bash start.sh
```

**Or directly:**
```bash
python app.py
```

### Step 3 — Access the dashboard

| Page | URL |
|---|---|
| Main Dashboard | http://localhost:5000 |
| Analytics | http://localhost:5000/analytics |
| Multi-Camera | http://localhost:5000/multi_camera |
| System Dashboard | http://localhost:5000/system_dashboard |

---

## 5. Configuration

All settings live in `config.json` and can be edited via the web UI or directly.

```json
{
  "system": {
    "model": "yolov8n.pt",
    "confidence_threshold": 0.45,
    "frame_skip_interval": 2,
    "update_interval_ms": 2000,
    "chart_history_limit": 30,
    "data_retention_days": 30
  },
  "crowd_thresholds": {
    "low": 0,
    "medium": 0,
    "high": 1
  },
  "alert_settings": {
    "enabled": true,
    "alert_cooldown_seconds": 2,
    "email_enabled": true,
    "email_recipients": ["admin@example.com"],
    "smtp_server": "smtp.gmail.com",
    "smtp_port": 587,
    "smtp_username": "",
    "smtp_password": "",
    "webhook_url": ""
  },
  "privacy_settings": {
    "filter_type": "none",
    "face_blur_enabled": false,
    "blur_strength": 51,
    "pixelate_enabled": false,
    "pixel_size": 20
  },
  "heatmap_settings": {
    "enabled": true,
    "blend_alpha": 0.4,
    "update_interval": 30
  },
  "predictive_settings": {
    "enabled": true,
    "forecast_hours": 1
  },
  "recording_settings": {
    "enabled": true,
    "fps": 20,
    "save_directory": "recordings"
  },
  "snapshot_settings": {
    "auto_capture_on_alert": true,
    "save_directory": "snapshots"
  },
  "zone_settings": {
    "enabled": false,
    "zones": []
  }
}
```

### Crowd Density Levels

| Level | Condition | Color | Alarm |
|---|---|---|---|
| Low | Below medium threshold | Green | None |
| Medium | >= medium threshold | Yellow | None |
| High | >= high threshold | Orange | Double beep (660 Hz) |
| Danger | >= high × 1.5 | Red | Triple beep (880 Hz) + screen flash |

---

## 6. Module Reference

### crowd_detector.py — CrowdDetector

Core detection engine using YOLOv8.

```python
CrowdDetector(config_manager, camera_id=0)
```

| Method | Description |
|---|---|
| `detect_people()` | Capture frame, run inference, return (frame, count, density) |
| `get_current_stats()` | Return dict with count, density, alert, fps |
| `switch_camera(camera_id)` | Switch to a different camera source |
| `set_confidence_threshold(value)` | Update YOLO confidence threshold |
| `reload_thresholds()` | Reload crowd thresholds from config |
| `release()` | Release camera and model resources |

Detection flow:
1. Capture frame from camera
2. Skip frames per `frame_skip_interval`
3. Run YOLOv8 at 320x320 (class 0 = person only)
4. Draw bounding boxes with confidence scores
5. Classify density and set alert flag
6. Return annotated frame

---

### camera_manager.py — CameraManager

| Method | Description |
|---|---|
| `detect_cameras()` | Scan indices 0-9 for available cameras |
| `get_camera_info(camera_id)` | Get resolution, FPS, brightness |
| `add_camera(camera_id, name)` | Register a camera in config |
| `remove_camera(camera_id)` | Remove camera from config |
| `test_camera(camera_id)` | Verify camera opens and reads a frame |

---

### multi_camera_manager.py — MultiCameraManager

Runs multiple CrowdDetector instances concurrently in background threads.

| Method | Description |
|---|---|
| `add_camera(camera_id)` | Start a background detection thread |
| `remove_camera(camera_id)` | Stop and remove a camera thread |
| `get_all_stats()` | Return stats dict for all active cameras |
| `get_frame(camera_id)` | Get latest JPEG frame for a camera |
| `stop_all()` | Shut down all camera threads |

---

### database.py — Database

SQLite persistence with WAL mode for concurrent access.

| Method | Description |
|---|---|
| `save_record(count, density, camera_id, zone_data)` | Insert crowd record |
| `get_recent_records(limit, camera_id)` | Fetch latest N records |
| `get_records_by_timerange(start, end)` | Filter by timestamp range |
| `save_alert(count, density, camera_id)` | Log an alert event |
| `get_alerts(limit)` | Retrieve alert history |
| `acknowledge_alert(alert_id, notes)` | Mark alert as acknowledged |
| `save_system_metrics(cpu, memory, fps)` | Store system health snapshot |
| `purge_old_records(days)` | Delete records older than N days |
| `get_db_stats()` | Return row counts per table |

---

### config_manager.py — ConfigManager

JSON configuration with dot-notation access.

```python
config = ConfigManager('config.json')
value = config.get('system.confidence_threshold', 0.45)
config.set('crowd_thresholds.high', 50)
config.save_config()
```

---

### alert_system.py — AlertSystem

| Method | Description |
|---|---|
| `should_send_alert(count, density)` | Check threshold + cooldown |
| `send_alert(count, density, camera_id)` | Trigger email + webhook + DB log |
| `_send_email_alert(...)` | SMTP email dispatch (async thread) |
| `_send_webhook(...)` | HTTP POST to webhook URL (async thread) |

---

### notification_manager.py — NotificationManager

| Method | Description |
|---|---|
| `add_notification(message, type, priority)` | Create notification |
| `get_notifications(unread_only)` | Retrieve notifications |
| `mark_as_read(notification_id)` | Mark single notification read |
| `mark_all_read()` | Mark all notifications read |
| `get_unread_count()` | Return unread count |

---

### predictive_analytics.py — PredictiveAnalytics

ML-based forecasting using scikit-learn LinearRegression.

| Method | Description |
|---|---|
| `predict_next_hour()` | Forecast with confidence score |
| `detect_anomalies()` | Z-score outlier detection (threshold: 2.5) |
| `get_peak_hours()` | Identify busiest hours from history |
| `get_trend_analysis()` | Trend direction, volatility, summary |

---

### export_manager.py — ExportManager

| Method | Description |
|---|---|
| `export_to_csv(start_date, end_date)` | Export filtered records to CSV |
| `generate_report_html(start_date, end_date)` | HTML report with embedded charts |
| `generate_report_pdf(start_date, end_date)` | PDF report via ReportLab |

Reports include: density distribution, hourly trends, peak analysis, recommendations.

---

### heatmap_generator.py — HeatmapGenerator

| Method | Description |
|---|---|
| `update_heatmap(detections, frame_shape)` | Add detection positions to accumulator |
| `generate_heatmap_overlay(frame)` | Apply JET colormap overlay to frame |
| `save_accumulated_heatmap(path)` | Save heatmap image to disk |
| `reset_heatmap()` | Clear accumulated data |

---

### privacy_filter.py — PrivacyFilter

| Method | Description |
|---|---|
| `apply_filter(frame, detections)` | Apply configured filter to all detections |
| `blur_faces(frame, detections)` | Gaussian blur over bounding boxes |
| `pixelate_faces(frame, detections)` | Pixelation effect |
| `silhouette_mask(frame, detections)` | Replace regions with solid silhouette |

---

### snapshot_manager.py — SnapshotManager

| Method | Description |
|---|---|
| `save_snapshot(frame, count, density, reason)` | Save annotated JPEG with metadata |
| `get_snapshots()` | List all snapshots with metadata |
| `delete_snapshot(filename)` | Remove snapshot file |

---

### video_recorder.py — VideoRecorder

| Method | Description |
|---|---|
| `start_recording(frame_shape)` | Initialize AVI writer |
| `add_frame(frame)` | Write frame to recording |
| `stop_recording()` | Finalize and close file |
| `get_recording_info()` | Return duration, frame count, file size |

---

### system_monitor.py — SystemMonitor

| Method | Description |
|---|---|
| `get_system_metrics()` | CPU, memory, disk, network stats |
| `get_process_info()` | Current process memory and CPU |
| `get_health_status()` | Overall health: healthy / warning / critical |
| `get_metrics_history()` | Last 60 metric snapshots for charting |

---

### zone_manager.py — ZoneManager

| Method | Description |
|---|---|
| `add_zone(name, points, threshold)` | Define a monitoring zone |
| `count_people_in_zones(detections)` | Count detections per zone |
| `draw_zones(frame)` | Render zone overlays on frame |
| `point_in_zone(point, zone)` | Point-in-polygon test |

---

### search_filter.py — SearchFilter

| Method | Description |
|---|---|
| `search_records(filters)` | Filter by date, count range, density, camera |
| `get_statistics_by_filter(filters)` | Aggregated stats for filtered results |

---

## 7. API Reference

### Detection & Streaming

| Method | Endpoint | Description |
|---|---|---|
| GET | `/video_feed` | MJPEG live video stream |
| GET | `/stats` | Current count, density, alert, fps |
| GET | `/current_frame` | Single JPEG snapshot |

### Camera Management

| Method | Endpoint | Description |
|---|---|---|
| GET | `/cameras` | List all detected cameras |
| POST | `/switch_camera` | Switch active camera `{"camera_id": 0}` |
| GET | `/test_camera/<id>` | Test if camera is accessible |
| POST | `/add_camera` | Add camera to config |
| DELETE | `/remove_camera/<id>` | Remove camera from config |

### Configuration

| Method | Endpoint | Description |
|---|---|---|
| GET | `/config` | Get full config JSON |
| POST | `/config` | Update config (partial or full) |
| POST | `/update_thresholds` | Update crowd thresholds |
| POST | `/update_confidence` | Update YOLO confidence |

### Alerts & Notifications

| Method | Endpoint | Description |
|---|---|---|
| GET | `/alerts` | Get alert history |
| POST | `/acknowledge_alert/<id>` | Acknowledge an alert |
| GET | `/notifications` | Get all notifications |
| POST | `/mark_notification_read/<id>` | Mark notification read |
| POST | `/mark_all_notifications_read` | Mark all read |

### Analytics & Export

| Method | Endpoint | Description |
|---|---|---|
| GET | `/analytics_data` | Historical records for charts |
| GET | `/predictions` | Next-hour forecast data |
| GET | `/anomalies` | Detected anomalies |
| GET | `/peak_hours` | Peak hour analysis |
| POST | `/export_csv` | Export CSV `{"start_date": ..., "end_date": ...}` |
| POST | `/export_report_html` | Generate HTML report |
| POST | `/export_report_pdf` | Generate PDF report |

### Heatmap

| Method | Endpoint | Description |
|---|---|---|
| GET | `/heatmap_feed` | MJPEG heatmap overlay stream |
| POST | `/reset_heatmap` | Clear heatmap accumulator |
| GET | `/save_heatmap` | Save current heatmap to disk |

### Recording & Snapshots

| Method | Endpoint | Description |
|---|---|---|
| POST | `/start_recording` | Begin video recording |
| POST | `/stop_recording` | Stop and save recording |
| GET | `/recording_status` | Get recording state and info |
| POST | `/capture_snapshot` | Manual snapshot capture |
| GET | `/snapshots` | List all snapshots |
| DELETE | `/delete_snapshot/<filename>` | Delete a snapshot |

### Privacy

| Method | Endpoint | Description |
|---|---|---|
| POST | `/set_privacy_filter` | Set filter type `{"filter_type": "blur"}` |
| GET | `/privacy_feed` | MJPEG stream with privacy filter applied |

### Zones

| Method | Endpoint | Description |
|---|---|---|
| GET | `/zones` | Get all defined zones |
| POST | `/add_zone` | Add a new zone |
| DELETE | `/delete_zone/<name>` | Remove a zone |
| GET | `/zone_stats` | Per-zone people counts |

### System

| Method | Endpoint | Description |
|---|---|---|
| GET | `/system_metrics` | CPU, memory, disk, network |
| GET | `/system_health` | Health status summary |
| GET | `/db_stats` | Database row counts |
| POST | `/purge_data` | Delete old records |

### Multi-Camera

| Method | Endpoint | Description |
|---|---|---|
| GET | `/multi_camera_stats` | Stats for all active cameras |
| GET | `/camera_feed/<id>` | MJPEG stream for specific camera |
| POST | `/multi_camera/add` | Add camera to multi-camera manager |
| POST | `/multi_camera/remove` | Remove camera |

### WebSocket Events (Socket.IO)

| Event | Direction | Description |
|---|---|---|
| `stats_update` | Server to Client | Throttled stats broadcast (1/sec) |
| `alert` | Server to Client | Alert triggered event |
| `notification` | Server to Client | New notification |
| `multi_camera_stats` | Server to Client | Per-camera stats (every 3 sec) |
| `connect` | Client to Server | Client connection established |

---

## 8. Database Schema

SQLite database: `crowd_data.db`

### crowd_records
```sql
CREATE TABLE crowd_records (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp   TEXT NOT NULL,
    count       INTEGER NOT NULL,
    density     TEXT NOT NULL,
    camera_id   INTEGER DEFAULT 0,
    zone_data   TEXT DEFAULT NULL
);
```

### alert_history
```sql
CREATE TABLE alert_history (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp    TEXT NOT NULL,
    count        INTEGER NOT NULL,
    density      TEXT NOT NULL,
    camera_id    INTEGER DEFAULT 0,
    acknowledged INTEGER DEFAULT 0,
    notes        TEXT DEFAULT NULL
);
```

### system_metrics
```sql
CREATE TABLE system_metrics (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp      TEXT NOT NULL,
    cpu_percent    REAL,
    memory_percent REAL,
    fps            REAL
);
```

### notifications
```sql
CREATE TABLE notifications (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    message   TEXT NOT NULL,
    type      TEXT,
    priority  TEXT,
    read      INTEGER DEFAULT 0
);
```

### audit_log
```sql
CREATE TABLE audit_log (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    action    TEXT NOT NULL,
    details   TEXT
);
```

Indexes are created on `timestamp`, `density`, and `camera_id` for fast queries.

---

## 9. Frontend & UI

### Pages

**Main Dashboard (`/`)**
- Live MJPEG video feed with bounding boxes
- Real-time people count and density badge
- Alert indicator with audio alarm
- Snapshot and recording controls
- Heatmap toggle
- Privacy filter selector
- Camera switcher
- Live chart (last 30 data points)
- Notification bell with unread count

**Analytics (`/analytics`)**
- Date range filter
- Historical trend line chart
- Hourly distribution bar chart
- Density breakdown pie chart
- Predictive forecast with confidence score
- Anomaly detection results
- Peak hour analysis
- Export buttons (CSV / HTML / PDF)
- Alert history table with acknowledgment

**Multi-Camera (`/multi_camera`)**
- Auto-detected camera grid
- Layout selector: 1 / 2 / 4 / 6 / 9 cameras
- Per-camera stats overlay (count, density, fps)
- Per-camera alert indicator and mute button
- Fullscreen view per camera
- Add/remove camera sidebar

**System Dashboard (`/system_dashboard`)**
- CPU, memory, disk, network gauges
- Process info (PID, memory, uptime)
- Health status indicator
- Metrics history charts
- Database statistics
- Audit log viewer
- Data purge control

### Audio Alarm System

Implemented via Web Audio API (no server-side audio required):

| Density | Frequency | Pattern |
|---|---|---|
| High | 660 Hz | Double beep |
| Danger | 880 Hz | Triple beep + screen flash |
| Multi-camera | 220-659 Hz | Unique tone per camera ID |

---

## 10. Features Guide

### Setting Up Email Alerts

1. Open Settings in the dashboard
2. Enable "Email Alerts"
3. Enter SMTP server (e.g., `smtp.gmail.com`), port `587`
4. Enter your email username and app password
5. Add recipient email addresses
6. Set alert cooldown to avoid spam (default: 2 seconds)

For Gmail, generate an App Password at: Google Account > Security > App Passwords

### Setting Up Webhook Alerts

1. Open Settings > Alert Settings
2. Paste your Slack/Teams/custom webhook URL
3. Alerts will POST JSON:
```json
{
  "count": 45,
  "density": "High",
  "camera_id": 0,
  "timestamp": "2026-03-20T10:30:00"
}
```

### Configuring Zones

1. Navigate to the main dashboard
2. Open Zone Manager
3. Click points on the video feed to define a polygon
4. Set a zone name and optional threshold
5. Enable zones in config: `zone_settings.enabled: true`

### Using Privacy Filters

Available filter types:
- `none` — No filter (default)
- `blur` — Gaussian blur over detected persons
- `pixelate` — Pixelation effect
- `silhouette` — Solid color mask

Set via the UI dropdown or API:
```
POST /set_privacy_filter
{"filter_type": "blur"}
```

### Exporting Reports

1. Go to Analytics page
2. Select date range
3. Click Export CSV, Export HTML, or Export PDF
4. Files are saved to the `exports/` directory and downloaded automatically

### Multi-Camera Setup

1. Connect cameras (USB or configure RTSP URLs)
2. Navigate to `/multi_camera`
3. System auto-scans cameras 0-9 on load
4. Use the sidebar to manually add RTSP/HTTP streams
5. Select grid layout (1/2/4/6/9)

---

## 11. Performance & Optimization

### Frame Processing
- Frame skipping: only every Nth frame is processed (default: every 2nd frame)
- YOLOv8 nano model: smallest/fastest YOLO variant
- Inference resolution: 320x320 (vs native 640x480 capture)
- JPEG encoding at 70% quality for streaming

### Database
- SQLite WAL mode: allows concurrent reads during writes
- Async write queue: DB writes are non-blocking (queued in background thread)
- Throttled writes: max 1 record/second per camera
- Indexed columns: timestamp, density, camera_id

### UI / WebSocket
- Stats broadcast throttled to 1/second
- Multi-camera stats broadcast every 3 seconds
- Chart history capped at 30 data points
- Metrics history capped at 60 entries

### Tuning Tips

| Goal | Setting to Change |
|---|---|
| Faster processing | Increase `frame_skip_interval` (e.g., 4-6) |
| Better accuracy | Decrease `confidence_threshold` (e.g., 0.35) |
| Reduce false positives | Increase `confidence_threshold` (e.g., 0.55) |
| Less DB storage | Decrease `data_retention_days` |
| Smoother heatmap | Increase `heatmap_settings.blend_alpha` |

---

## 12. Troubleshooting

### Camera not detected
- Ensure no other application is using the camera
- Try a different camera index (0, 1, 2...)
- For RTSP streams, verify the URL format: `rtsp://user:pass@ip:port/stream`
- Check firewall rules for IP cameras

### YOLO model not loading
- Ensure `yolov8n.pt` is in the project root
- Re-download: `from ultralytics import YOLO; YOLO('yolov8n.pt')` (auto-downloads)
- Check Python and ultralytics versions match requirements

### Email alerts not sending
- Verify SMTP credentials and server settings
- For Gmail, use an App Password (not your account password)
- Check firewall allows outbound port 587

### High CPU usage
- Increase `frame_skip_interval` in config
- Reduce camera resolution in `crowd_detector.py`
- Use a machine with GPU for hardware-accelerated inference

### Database errors
- Delete `crowd_data.db` to reset (all historical data will be lost)
- Ensure the process has write permissions in the project directory

### Port already in use
- Change the port in `app.py`: `socketio.run(app, port=5001)`
- Or kill the process using port 5000

### Dependencies installation fails
- Upgrade pip: `pip install --upgrade pip`
- Install build tools for Windows: `pip install wheel`
- For OpenCV issues: `pip install opencv-python-headless`

---

*Crowd Monitoring System Documentation — March 2026*
