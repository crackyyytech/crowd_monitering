"""
MultiCameraManager — runs one CrowdDetector per active camera in background
threads and exposes the latest annotated frame + stats for each.
"""
import threading
import time
import logging
import cv2

from crowd_detector import CrowdDetector

logger = logging.getLogger(__name__)


class CameraStream:
    """Wraps a single CrowdDetector and keeps its latest frame fresh."""

    def __init__(self, camera_id, config_manager, name='Camera'):
        self.camera_id = camera_id
        self.name = name
        self.detector = CrowdDetector(config_manager, camera_id)
        self.latest_frame = None
        self.count = 0
        self.density = 'Low'
        self.alert = False
        self.active = False
        self._thread = None
        self._lock = threading.Lock()
        self._stop_event = threading.Event()

    def start(self):
        if self.active:
            return
        self._stop_event.clear()
        self.active = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        logger.info(f'CameraStream {self.camera_id} started')

    def stop(self):
        self._stop_event.set()
        self.active = False
        logger.info(f'CameraStream {self.camera_id} stopped')

    def _run(self):
        while not self._stop_event.is_set():
            try:
                frame, count, density = self.detector.detect_people()
                if frame is not None:
                    with self._lock:
                        self.latest_frame = frame.copy()
                        self.count = count
                        self.density = density
                        self.alert = self.detector.alert
                else:
                    time.sleep(0.05)
            except Exception as e:
                logger.error(f'CameraStream {self.camera_id} error: {e}')
                time.sleep(0.2)

    def get_frame(self):
        with self._lock:
            return self.latest_frame.copy() if self.latest_frame is not None else None

    def get_stats(self):
        with self._lock:
            return {
                'camera_id': self.camera_id,
                'name': self.name,
                'count': self.count,
                'density': self.density,
                'alert': self.alert,
                'active': self.active,
            }


class MultiCameraManager:
    def __init__(self, config_manager):
        self.config = config_manager
        self.streams: dict[int, CameraStream] = {}
        self._lock = threading.Lock()

    def add_camera(self, camera_id: int, name: str = None):
        with self._lock:
            if camera_id in self.streams:
                return False
            cam_name = name or self.config.get(
                'camera_settings.cameras', [])
            # resolve name from config if not provided
            if not isinstance(cam_name, str):
                cam_name = f'Camera {camera_id}'
                for c in self.config.get('camera_settings.cameras', []):
                    if c.get('id') == camera_id:
                        cam_name = c.get('name', cam_name)
                        break
            stream = CameraStream(camera_id, self.config, cam_name)
            stream.start()
            self.streams[camera_id] = stream
            logger.info(f'Added camera {camera_id} ({cam_name}) to multi-view')
            return True

    def remove_camera(self, camera_id: int):
        with self._lock:
            if camera_id not in self.streams:
                return False
            self.streams[camera_id].stop()
            del self.streams[camera_id]
            return True

    def get_active_ids(self):
        with self._lock:
            return list(self.streams.keys())

    def get_frame(self, camera_id: int):
        with self._lock:
            stream = self.streams.get(camera_id)
        return stream.get_frame() if stream else None

    def get_all_stats(self):
        with self._lock:
            return [s.get_stats() for s in self.streams.values()]

    def stop_all(self):
        with self._lock:
            for s in self.streams.values():
                s.stop()
            self.streams.clear()
