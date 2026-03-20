import logging
import os
import time
import threading
from collections import deque
from datetime import datetime

from flask import Flask, render_template, Response, jsonify, request, send_file
from flask_socketio import SocketIO, emit
import cv2

from crowd_detector import CrowdDetector
from database import Database
from config_manager import ConfigManager
from alert_system import AlertSystem
from snapshot_manager import SnapshotManager
from export_manager import ExportManager
from predictive_analytics import PredictiveAnalytics
from heatmap_generator import HeatmapGenerator
from zone_manager import ZoneManager
from privacy_filter import PrivacyFilter
from video_recorder import VideoRecorder
from system_monitor import SystemMonitor
from notification_manager import NotificationManager
from search_filter import SearchFilter
from camera_manager import CameraManager
from multi_camera_manager import MultiCameraManager

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
)
logger = logging.getLogger(__name__)

# ── App setup ─────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'crowd-monitoring-secret-key')
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# ── Managers ──────────────────────────────────────────────────────────────────
config = ConfigManager()
db = Database()
detector = CrowdDetector(config)
alert_system = AlertSystem(config, database=db)
snapshot_manager = SnapshotManager(config)
export_manager = ExportManager(db)
predictive = PredictiveAnalytics(db)
heatmap_gen = HeatmapGenerator(config)
zone_manager = ZoneManager(config)
privacy_filter = PrivacyFilter(config)
video_recorder = VideoRecorder(config)
system_monitor = SystemMonitor()
notification_manager = NotificationManager(database=db)
search_filter = SearchFilter(db)
camera_manager = CameraManager(config)
multi_cam = MultiCameraManager(config)

# ── Async DB write queue ──────────────────────────────────────────────────────
# DB writes are pushed here and consumed by a background thread so the
# video-feed and /get_stats routes are never blocked by disk I/O.
_db_queue = deque()
_db_queue_lock = threading.Lock()

def _db_worker():
    while True:
        try:
            with _db_queue_lock:
                task = _db_queue.popleft() if _db_queue else None
            if task:
                task()
            else:
                time.sleep(0.05)
        except Exception as e:
            logger.error(f'db_worker error: {e}')

_db_thread = threading.Thread(target=_db_worker, daemon=True)
_db_thread.start()

def _enqueue(fn):
    with _db_queue_lock:
        _db_queue.append(fn)

# ── DB write throttle — save at most once per second ─────────────────────────
_last_db_save = 0.0
_DB_SAVE_INTERVAL = 1.0   # seconds

# ── Video feed ────────────────────────────────────────────────────────────────
_JPEG_QUALITY  = 70        # lower = faster encode / less bandwidth
_TARGET_FPS    = 20        # cap stream at 20 fps
_FRAME_INTERVAL = 1.0 / _TARGET_FPS

def generate_frames():
    last_frame_time = 0.0
    while True:
        try:
            now = time.time()
            elapsed = now - last_frame_time
            if elapsed < _FRAME_INTERVAL:
                time.sleep(_FRAME_INTERVAL - elapsed)

            frame, count, density = detector.detect_people()
            if frame is None:
                time.sleep(0.05)
                continue

            system_monitor.update_fps()

            detections = detector.get_latest_detections()
            if config.get('heatmap_settings.enabled', False) and detections:
                heatmap_gen.update_heatmap(detections, frame.shape)
                frame = heatmap_gen.generate_heatmap_overlay(frame, detections)

            if detections:
                frame = privacy_filter.apply_privacy_filter(frame, detections)

            if video_recorder.is_recording():
                video_recorder.add_frame(frame)

            ret, buffer = cv2.imencode('.jpg', frame,
                                       [cv2.IMWRITE_JPEG_QUALITY, _JPEG_QUALITY])
            if not ret:
                continue

            last_frame_time = time.time()
            yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n'
                   + buffer.tobytes() + b'\r\n')
        except Exception as e:
            logger.error(f'generate_frames error: {e}')
            time.sleep(0.1)


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/video_feed')
def video_feed():
    return Response(generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')


# ── Stats & history ───────────────────────────────────────────────────────────
@app.route('/get_stats')
def get_stats():
    global _last_db_save
    try:
        count, density, alert = detector.get_current_stats()
        ts = datetime.now().strftime('%H:%M:%S')

        # Throttled async DB write
        now = time.time()
        if now - _last_db_save >= _DB_SAVE_INTERVAL:
            _last_db_save = now
            _enqueue(lambda c=count, d=density: db.save_record(c, d))

        alert_sent = False
        if alert and alert_system.should_send_alert(count, density):
            snapshot_path = None
            if config.get('snapshot_settings.auto_capture_on_alert', True):
                frame = detector.get_latest_frame()
                if frame is not None:
                    snapshot_path = snapshot_manager.save_snapshot(
                        frame, count, density, 'alert')
            _enqueue(lambda c=count, d=density, sp=snapshot_path: (
                alert_system.send_alert(c, d, sp),
                notification_manager.add_notification(
                    f'ALERT: {c} people detected ({d})', 'error', 'high'),
            ))
            alert_sent = True
            socketio.emit('alert_triggered', {
                'count': count, 'density': density, 'timestamp': ts})

        socketio.emit('stats_update', {
            'count': count, 'density': density, 'alert': alert, 'timestamp': ts})

        return jsonify({
            'count': count, 'density': density, 'alert': alert,
            'alert_sent': alert_sent, 'timestamp': ts,
            'camera_ok': detector.is_camera_open(),
            'fps': detector.get_fps(),
        })
    except Exception as e:
        logger.error(f'get_stats error: {e}')
        return jsonify({'error': str(e)}), 500


@app.route('/get_history')
def get_history():
    limit = min(int(request.args.get('limit', 20)), 200)
    return jsonify(db.get_recent_records(limit))


@app.route('/get_daily_summary')
def get_daily_summary():
    days = int(request.args.get('days', 7))
    return jsonify(db.get_daily_summary(days))


# ── Snapshots ─────────────────────────────────────────────────────────────────
@app.route('/capture_snapshot', methods=['POST'])
def capture_snapshot():
    count, density, _ = detector.get_current_stats()
    frame = detector.get_latest_frame()
    if frame is not None:
        filepath = snapshot_manager.save_snapshot(frame, count, density, 'manual')
        _enqueue(lambda: notification_manager.add_notification('Snapshot captured', 'success'))
        return jsonify({'success': True, 'filepath': filepath})
    return jsonify({'success': False, 'error': 'No frame available'}), 400


@app.route('/get_snapshots')
def get_snapshots():
    return jsonify(snapshot_manager.get_snapshots())


@app.route('/snapshot/<filename>')
def get_snapshot(filename):
    filepath = os.path.join(snapshot_manager.snapshot_dir, filename)
    if os.path.exists(filepath):
        return send_file(filepath, mimetype='image/jpeg')
    return jsonify({'error': 'File not found'}), 404


@app.route('/delete_snapshot/<filename>', methods=['POST'])
def delete_snapshot(filename):
    return jsonify({'success': snapshot_manager.delete_snapshot(filename)})


@app.route('/delete_all_snapshots', methods=['POST'])
def delete_all_snapshots():
    count = snapshot_manager.delete_all_snapshots()
    _enqueue(lambda c=count: (
        notification_manager.add_notification(f'Deleted {c} snapshots', 'info'),
        db.log_action('SNAPSHOTS_DELETED_ALL', {'count': c}),
    ))
    return jsonify({'success': True, 'count': count})


# ── Exports ───────────────────────────────────────────────────────────────────
@app.route('/export_csv')
def export_csv():
    filepath = export_manager.export_to_csv()
    return send_file(filepath, as_attachment=True,
                     download_name=os.path.basename(filepath))


@app.route('/export_report')
def export_report():
    stats = export_manager.get_statistics()
    if stats:
        filepath = export_manager.generate_report_html(stats)
        return send_file(filepath, as_attachment=True,
                         download_name=os.path.basename(filepath))
    return jsonify({'error': 'No data available'}), 404


@app.route('/export_pdf')
def export_pdf():
    stats = export_manager.get_statistics()
    if stats:
        filepath = export_manager.generate_report_pdf(stats)
        return send_file(filepath, as_attachment=True,
                         download_name=os.path.basename(filepath))
    return jsonify({'error': 'No data available'}), 404


@app.route('/get_statistics')
def get_statistics():
    stats = export_manager.get_statistics()
    return jsonify(stats if stats else {})


# ── Config ────────────────────────────────────────────────────────────────────
@app.route('/get_config')
def get_config():
    return jsonify(config.config)


@app.route('/update_config', methods=['POST'])
def update_config():
    new_config = request.json
    if not isinstance(new_config, dict):
        return jsonify({'error': 'Invalid config'}), 400
    config.save_config(new_config)
    detector.invalidate_threshold_cache()
    _enqueue(lambda: notification_manager.add_notification(
        'Configuration updated', 'success'))
    return jsonify({'success': True})


# ── Camera ────────────────────────────────────────────────────────────────────
@app.route('/switch_camera', methods=['POST'])
def switch_camera():
    camera_id = request.json.get('camera_id', 0)
    success = detector.switch_camera(int(camera_id))
    if success:
        _enqueue(lambda: notification_manager.add_notification(
            f'Switched to Camera {camera_id}', 'success'))
    return jsonify({'success': success, 'camera_id': camera_id})


@app.route('/detector_settings', methods=['POST'])
def detector_settings():
    data = request.json or {}
    if 'confidence' in data:
        detector.set_confidence_threshold(float(data['confidence']))
    if 'skip_interval' in data:
        detector.set_skip_interval(int(data['skip_interval']))
    return jsonify({'success': True})


# ── Alerts ────────────────────────────────────────────────────────────────────
@app.route('/get_alert_history')
def get_alert_history():
    return jsonify(alert_system.get_alert_history())


@app.route('/acknowledge_alert', methods=['POST'])
def acknowledge_alert():
    timestamp = (request.json or {}).get('timestamp')
    if not timestamp:
        return jsonify({'error': 'timestamp required'}), 400
    return jsonify({'success': alert_system.acknowledge_alert(timestamp)})


# ── Analytics ─────────────────────────────────────────────────────────────────
@app.route('/analytics')
def analytics():
    return render_template('analytics.html')


@app.route('/get_predictions')
def get_predictions():
    if config.get('predictive_settings.enabled', True):
        return jsonify({
            'prediction':    predictive.predict_next_hour(),
            'peak_hours':    predictive.get_peak_hours(),
            'trend':         predictive.get_trend_analysis(),
            'daily_summary': predictive.get_daily_summary(),
            'anomalies':     predictive.detect_anomalies(),
        })
    return jsonify({'error': 'Predictions disabled'}), 404


# ── Heatmap ───────────────────────────────────────────────────────────────────
@app.route('/toggle_heatmap', methods=['POST'])
def toggle_heatmap():
    enabled = request.json.get('enabled', False)
    config.set('heatmap_settings.enabled', enabled)
    return jsonify({'success': True, 'enabled': enabled})


@app.route('/save_heatmap', methods=['POST'])
def save_heatmap():
    filepath = heatmap_gen.save_accumulated_heatmap()
    if filepath:
        _enqueue(lambda: notification_manager.add_notification('Heatmap saved', 'success'))
        return jsonify({'success': True, 'filepath': filepath})
    return jsonify({'success': False, 'error': 'No heatmap data'}), 404


@app.route('/reset_heatmap', methods=['POST'])
def reset_heatmap():
    heatmap_gen.reset_heatmap()
    return jsonify({'success': True})


@app.route('/get_heatmaps')
def get_heatmaps():
    return jsonify(heatmap_gen.get_heatmaps())


@app.route('/heatmap/<filename>')
def get_heatmap(filename):
    filepath = os.path.join(heatmap_gen.heatmap_dir, filename)
    if os.path.exists(filepath):
        return send_file(filepath, mimetype='image/png')
    return jsonify({'error': 'File not found'}), 404


@app.route('/delete_heatmap/<filename>', methods=['POST'])
def delete_heatmap(filename):
    return jsonify({'success': heatmap_gen.delete_heatmap(filename)})


# ── Privacy ───────────────────────────────────────────────────────────────────
@app.route('/toggle_privacy', methods=['POST'])
def toggle_privacy():
    filter_type = request.json.get('filter_type', 'none')
    config.set('privacy_settings.filter_type', filter_type)
    return jsonify({'success': True, 'filter_type': filter_type})


# ── Zones ─────────────────────────────────────────────────────────────────────
@app.route('/get_zone_counts')
def get_zone_counts():
    return jsonify(zone_manager.count_people_in_zones(
        detector.get_latest_detections()))


@app.route('/get_zones')
def get_zones():
    return jsonify(zone_manager.zones)


@app.route('/save_zones', methods=['POST'])
def save_zones():
    zones = request.json.get('zones', [])
    config.set('zone_settings.zones', zones)
    zone_manager.zones = zones
    return jsonify({'success': True})


# ── Recording ─────────────────────────────────────────────────────────────────
@app.route('/start_recording', methods=['POST'])
def start_recording():
    frame = detector.get_latest_frame()
    if frame is not None:
        success = video_recorder.start_recording(frame.shape)
        if success:
            _enqueue(lambda: notification_manager.add_notification(
                'Video recording started', 'success'))
            socketio.emit('recording_status', {'recording': True})
            return jsonify({'success': True})
    return jsonify({'success': False, 'error': 'Cannot start recording'}), 400


@app.route('/stop_recording', methods=['POST'])
def stop_recording():
    filepath = video_recorder.stop_recording()
    if filepath:
        _enqueue(lambda: notification_manager.add_notification(
            'Video recording saved', 'success'))
        socketio.emit('recording_status', {'recording': False})
        return jsonify({'success': True, 'filepath': filepath})
    return jsonify({'success': False, 'error': 'Not recording'}), 400


@app.route('/get_recording_status')
def get_recording_status():
    return jsonify({'recording': video_recorder.is_recording(),
                    'info': video_recorder.get_recording_info()})


@app.route('/get_recordings')
def get_recordings():
    return jsonify(video_recorder.get_recordings())


@app.route('/delete_recording/<filename>', methods=['POST'])
def delete_recording(filename):
    return jsonify({'success': video_recorder.delete_recording(filename)})


# ── System ────────────────────────────────────────────────────────────────────
@app.route('/get_system_metrics')
def get_system_metrics():
    return jsonify({
        'system':  system_monitor.get_system_metrics(),
        'process': system_monitor.get_process_info(),
        'health':  system_monitor.get_health_status(),
    })


@app.route('/get_metrics_history')
def get_metrics_history():
    return jsonify(system_monitor.get_metrics_history())


@app.route('/system_dashboard')
def system_dashboard():
    return render_template('system_dashboard.html')


# ── Notifications ─────────────────────────────────────────────────────────────
@app.route('/get_notifications')
def get_notifications():
    unread_only = request.args.get('unread_only', 'false').lower() == 'true'
    return jsonify({
        'notifications': notification_manager.get_notifications(
            unread_only=unread_only),
        'unread_count': notification_manager.get_unread_count(),
    })


@app.route('/mark_notification_read/<int:notification_id>', methods=['POST'])
def mark_notification_read(notification_id):
    return jsonify({'success': notification_manager.mark_as_read(notification_id)})


@app.route('/mark_all_notifications_read', methods=['POST'])
def mark_all_notifications_read():
    notification_manager.mark_all_as_read()
    return jsonify({'success': True})


@app.route('/clear_notifications', methods=['POST'])
def clear_notifications():
    notification_manager.clear_all()
    return jsonify({'success': True})


# ── Search ────────────────────────────────────────────────────────────────────
@app.route('/search_records', methods=['POST'])
def search_records():
    filters = request.json or {}
    return jsonify({
        'records':    search_filter.search_records(filters),
        'statistics': search_filter.get_statistics_by_filter(filters),
    })


# ── Camera management ─────────────────────────────────────────────────────────
@app.route('/detect_cameras')
def detect_cameras():
    return jsonify({
        'cameras':     camera_manager.detect_cameras(),
        'system_info': camera_manager.get_system_info(),
    })


@app.route('/get_camera_info/<int:camera_id>')
def get_camera_info(camera_id):
    info = camera_manager.get_camera_info(camera_id)
    return jsonify(info) if info else (jsonify({'error': 'Camera not found'}), 404)


@app.route('/add_camera', methods=['POST'])
def add_camera():
    data = request.json or {}
    camera_id = data.get('camera_id')
    name = data.get('name', f'Camera {camera_id}')
    location = data.get('location', '')
    success = camera_manager.add_camera(camera_id, name, location)
    if success:
        _enqueue(lambda: notification_manager.add_notification(
            f'Camera "{name}" added', 'success'))
        return jsonify({'success': True})
    return jsonify({'success': False, 'error': 'Failed to add camera'}), 400


@app.route('/remove_camera/<int:camera_id>', methods=['POST'])
def remove_camera(camera_id):
    success = camera_manager.remove_camera(camera_id)
    if success:
        _enqueue(lambda: notification_manager.add_notification(
            f'Camera {camera_id} removed', 'info'))
    return jsonify({'success': success})


@app.route('/set_default_camera/<int:camera_id>', methods=['POST'])
def set_default_camera(camera_id):
    success = camera_manager.set_default_camera(camera_id)
    if success:
        _enqueue(lambda: notification_manager.add_notification(
            f'Default camera set to {camera_id}', 'success'))
    return jsonify({'success': success})


@app.route('/test_camera/<int:camera_id>')
def test_camera(camera_id):
    return jsonify(camera_manager.test_camera(camera_id))


@app.route('/get_all_cameras')
def get_all_cameras():
    return jsonify({'cameras': camera_manager.get_all_cameras(),
                    'current_camera': camera_manager.current_camera_id})


# ── Health check ──────────────────────────────────────────────────────────────
@app.route('/health')
def health():
    return jsonify({
        'status':    system_monitor.get_health_status(),
        'camera':    detector.is_camera_open(),
        'recording': video_recorder.is_recording(),
        'fps':       detector.get_fps(),
        'timestamp': datetime.now().isoformat(),
    })


@app.route('/add_rtsp_camera', methods=['POST'])
def add_rtsp_camera():
    """Add an RTSP/HTTP stream as a camera source."""
    data = request.json or {}
    url = data.get('url', '').strip()
    name = data.get('name', 'RTSP Camera')
    if not url:
        return jsonify({'error': 'url required'}), 400
    success = detector.switch_camera(url)
    if success:
        _enqueue(lambda: notification_manager.add_notification(
            f'Switched to RTSP stream: {name}', 'success'))
        return jsonify({'success': True, 'url': url})
    return jsonify({'success': False, 'error': 'Cannot open stream'}), 400


# ── Audit log ─────────────────────────────────────────────────────────────────
@app.route('/get_audit_log')
def get_audit_log():
    limit = min(int(request.args.get('limit', 100)), 500)
    return jsonify(db.get_audit_log(limit))


# ── Database stats ────────────────────────────────────────────────────────────
@app.route('/get_db_stats')
def get_db_stats():
    return jsonify(db.get_db_stats())


# ── Alert stats ───────────────────────────────────────────────────────────────
@app.route('/get_alert_stats')
def get_alert_stats():
    return jsonify(alert_system.get_alert_stats())


# ── Data purge ────────────────────────────────────────────────────────────────
@app.route('/purge_data', methods=['POST'])
def purge_data():
    days = int((request.json or {}).get('keep_days', 30))
    _enqueue(lambda d=days: (
        db.purge_old_records(d),
        db.log_action('DATA_PURGE', {'keep_days': d}),
        notification_manager.add_notification(
            f'Data purged — kept last {d} days', 'info'),
    ))
    return jsonify({'success': True, 'keep_days': days})


# ── Statistics (unified) ──────────────────────────────────────────────────────
@app.route('/get_full_statistics')
def get_full_statistics():
    limit = min(int(request.args.get('limit', 1000)), 5000)
    stats = db.get_statistics(limit)
    return jsonify(stats if stats else {})


# ── Zone drawing save ─────────────────────────────────────────────────────────
@app.route('/save_zone_drawing', methods=['POST'])
def save_zone_drawing():
    data = request.json or {}
    zones = data.get('zones', [])
    config.set('zone_settings.zones', zones)
    config.set('zone_settings.enabled', len(zones) > 0)
    zone_manager.zones = zones
    _enqueue(lambda z=zones: (
        db.log_action('ZONES_UPDATED', {'count': len(z)}),
        notification_manager.add_notification(f'{len(z)} zone(s) saved', 'success'),
    ))
    return jsonify({'success': True, 'zones_count': len(zones)})


# ── Multi-camera view ─────────────────────────────────────────────────────────
@app.route('/multi_camera')
def multi_camera():
    return render_template('multi_camera.html')


@app.route('/multi_camera_feed/<int:camera_id>')
def multi_camera_feed(camera_id):
    def gen(cam_id):
        last = 0.0
        interval = 1.0 / 15   # 15 fps per camera stream
        while True:
            now = time.time()
            if now - last < interval:
                time.sleep(interval - (now - last))
            frame = multi_cam.get_frame(cam_id)
            if frame is None:
                time.sleep(0.05)
                continue
            ret, buf = cv2.imencode('.jpg', frame,
                                    [cv2.IMWRITE_JPEG_QUALITY, 65])
            if not ret:
                continue
            last = time.time()
            yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n'
                   + buf.tobytes() + b'\r\n')
    return Response(gen(camera_id),
                    mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/multi_camera_add', methods=['POST'])
def multi_camera_add():
    camera_id = int((request.json or {}).get('camera_id', 0))
    name = (request.json or {}).get('name', f'Camera {camera_id}')
    success = multi_cam.add_camera(camera_id, name)
    if success:
        _enqueue(lambda: notification_manager.add_notification(
            f'Camera {camera_id} added to multi-view', 'success'))
    return jsonify({'success': success, 'active': multi_cam.get_active_ids()})


@app.route('/multi_camera_remove', methods=['POST'])
def multi_camera_remove():
    camera_id = int((request.json or {}).get('camera_id', 0))
    success = multi_cam.remove_camera(camera_id)
    return jsonify({'success': success, 'active': multi_cam.get_active_ids()})


@app.route('/multi_camera_stats')
def multi_camera_stats():
    return jsonify({
        'cameras':    multi_cam.get_all_stats(),
        'active_ids': multi_cam.get_active_ids(),
    })


@app.route('/multi_camera_active')
def multi_camera_active():
    return jsonify({'active_ids': multi_cam.get_active_ids()})


# ── WebSocket ─────────────────────────────────────────────────────────────────
@socketio.on('connect')
def handle_connect():
    emit('connected', {'message': 'Connected to Crowd Monitoring System'})
    count, density, alert = detector.get_current_stats()
    emit('stats_update', {
        'count': count, 'density': density, 'alert': alert,
        'timestamp': datetime.now().strftime('%H:%M:%S'),
    })


@socketio.on('request_update')
def handle_update_request():
    count, density, alert = detector.get_current_stats()
    emit('stats_update', {
        'count': count, 'density': density, 'alert': alert,
        'timestamp': datetime.now().strftime('%H:%M:%S'),
    })


if __name__ == '__main__':
    socketio.run(app, debug=True, allow_unsafe_werkzeug=True)
