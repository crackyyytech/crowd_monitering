import cv2
from ultralytics import YOLO
import numpy as np
import logging
import time
import threading

logger = logging.getLogger(__name__)

# Inference image size — smaller = faster, less accurate
_INFER_SIZE = 320


class CrowdDetector:
    def __init__(self, config_manager, camera_id=0):
        self.config = config_manager
        self.camera_id = camera_id
        self.current_count = 0
        self.current_density = 'Low'
        self.alert = False
        self.latest_frame = None
        self.latest_detections = []
        self._frame_skip = 0
        self._skip_interval = config_manager.get('system.frame_skip_interval', 3)
        self._conf_threshold = config_manager.get('system.confidence_threshold', 0.45)
        self._lock = threading.Lock()

        # Cache thresholds so we don't hit config dict on every frame
        self._thresh_low    = config_manager.get('crowd_thresholds.low',    10)
        self._thresh_medium = config_manager.get('crowd_thresholds.medium', 30)
        self._thresh_high   = config_manager.get('crowd_thresholds.high',   50)
        self._thresh_dirty  = False

        # FPS tracking
        self._fps = 0.0
        self._fps_frame_count = 0
        self._fps_last_time = time.time()

        model_name = config_manager.get('system.model', 'yolov8n.pt')
        try:
            self.model = YOLO(model_name)
            # Warm-up pass so first real frame isn't slow
            dummy = np.zeros((320, 320, 3), dtype=np.uint8)
            self.model(dummy, classes=[0], verbose=False,
                       conf=self._conf_threshold, imgsz=_INFER_SIZE)
        except Exception as e:
            logger.error(f"Failed to load YOLO model: {e}")
            self.model = None

        self.cap = self._open_camera(camera_id)

    # ── Camera ────────────────────────────────────────────────────────────
    def _open_camera(self, camera_id):
        # Support RTSP/HTTP streams passed as strings
        if isinstance(camera_id, str) and (camera_id.startswith('rtsp://') or
                                            camera_id.startswith('http://') or
                                            camera_id.startswith('https://')):
            cap = cv2.VideoCapture(camera_id)
        else:
            cap = cv2.VideoCapture(int(camera_id))
        if cap.isOpened():
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH,  640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        else:
            logger.warning(f"Camera {camera_id} could not be opened.")
        return cap

    # ── Main detect loop ──────────────────────────────────────────────────
    def detect_people(self):
        if self.cap is None or not self.cap.isOpened():
            self.cap = self._open_camera(self.camera_id)
            if not self.cap.isOpened():
                return None, self.current_count, self.current_density

        ret, frame = self.cap.read()
        if not ret or frame is None:
            return None, self.current_count, self.current_density

        # Frame skipping
        self._frame_skip += 1
        if self._frame_skip % self._skip_interval != 0:
            if self.latest_frame is not None:
                return self.latest_frame.copy(), self.current_count, self.current_density
            return frame, self.current_count, self.current_density

        if self.model is None:
            return frame, 0, 'Low'

        # Refresh cached thresholds if dirty
        if self._thresh_dirty:
            self._thresh_low    = self.config.get('crowd_thresholds.low',    10)
            self._thresh_medium = self.config.get('crowd_thresholds.medium', 30)
            self._thresh_high   = self.config.get('crowd_thresholds.high',   50)
            self._thresh_dirty  = False

        try:
            # imgsz=320 cuts inference time roughly in half vs default 640
            results = self.model(
                frame,
                classes=[0],
                verbose=False,
                conf=self._conf_threshold,
                imgsz=_INFER_SIZE,
            )
        except Exception as e:
            logger.error(f"YOLO inference error: {e}")
            return frame, self.current_count, self.current_density

        detections = []
        count = 0
        for result in results:
            boxes = result.boxes
            count = len(boxes)
            density_now = self._calc_density(count)
            color = self._density_color(density_now)
            for box in boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                conf = float(box.conf[0])
                detections.append((x1, y1, x2, y2))
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(frame, f'{conf:.2f}', (x1, y1 - 6),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)

        density = self._calc_density(count)

        with self._lock:
            self.current_count    = count
            self.current_density  = density
            self.latest_detections = detections
            self.alert = count > self._thresh_high

        self._draw_overlay(frame, count, density)
        self.latest_frame = frame.copy()

        # FPS tracking
        self._fps_frame_count += 1
        now2 = time.time()
        if now2 - self._fps_last_time >= 1.0:
            self._fps = round(self._fps_frame_count / (now2 - self._fps_last_time), 1)
            self._fps_frame_count = 0
            self._fps_last_time = now2

        return frame, count, density

    # ── Helpers ───────────────────────────────────────────────────────────
    def _density_color(self, density):
        return {
            'Low':    (0, 200, 0),
            'Medium': (0, 165, 255),
            'High':   (0, 69, 255),
            'Danger': (0, 0, 220),
        }.get(density, (0, 200, 0))

    def _draw_overlay(self, frame, count, density):
        h, w = frame.shape[:2]
        cv2.rectangle(frame, (0, 0), (w, 44), (0, 0, 0), -1)
        color = self._density_color(density)
        fps_str = f'  FPS:{self._fps:.1f}' if self._fps > 0 else ''
        cv2.putText(frame, f'Count: {count}  Density: {density}{fps_str}', (8, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
        ts = time.strftime('%H:%M:%S')
        cv2.putText(frame, ts, (w - 85, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)

    def _calc_density(self, count):
        if count <= self._thresh_low:    return 'Low'
        if count <= self._thresh_medium: return 'Medium'
        if count <= self._thresh_high:   return 'High'
        return 'Danger'

    # kept for external callers
    def calculate_density(self, count):
        return self._calc_density(count)

    # ── Public API ────────────────────────────────────────────────────────
    def get_latest_frame(self):
        return self.latest_frame

    def get_latest_detections(self):
        return self.latest_detections

    def get_current_stats(self):
        with self._lock:
            return self.current_count, self.current_density, self.alert

    def get_fps(self):
        return self._fps

    def is_camera_open(self):
        return self.cap is not None and self.cap.isOpened()

    def switch_camera(self, camera_id):
        if self.cap:
            self.cap.release()
        self.camera_id = camera_id
        self.cap = self._open_camera(camera_id)
        return self.cap.isOpened()

    def set_confidence_threshold(self, threshold):
        self._conf_threshold = max(0.1, min(0.95, float(threshold)))

    def set_skip_interval(self, interval):
        self._skip_interval = max(1, int(interval))

    def invalidate_threshold_cache(self):
        """Call after config thresholds change."""
        self._thresh_dirty = True

    def __del__(self):
        if self.cap:
            self.cap.release()
