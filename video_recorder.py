import cv2
import os
from datetime import datetime
import threading
import logging

logger = logging.getLogger(__name__)


class VideoRecorder:
    def __init__(self, config_manager):
        self.config = config_manager
        self.recording = False
        self.video_writer = None
        self._lock = threading.Lock()
        self.recordings_dir = config_manager.get('recording_settings.save_directory', 'recordings')
        self.current_filename = None
        self.recording_start_time = None
        self.frames_written = 0
        self.ensure_directory()

    def ensure_directory(self):
        os.makedirs(self.recordings_dir, exist_ok=True)

    def start_recording(self, frame_shape, fps=None):
        with self._lock:
            if self.recording:
                return False
            fps = fps or self.config.get('recording_settings.fps', 20)
            h, w = frame_shape[:2]
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            self.current_filename = 'recording_{}.avi'.format(timestamp)
            filepath = os.path.join(self.recordings_dir, self.current_filename)
            fourcc = cv2.VideoWriter_fourcc(*'XVID')
            self.video_writer = cv2.VideoWriter(filepath, fourcc, fps, (w, h))
            if self.video_writer.isOpened():
                self.recording = True
                self.recording_start_time = datetime.now()
                self.frames_written = 0
                logger.info('Recording started: {}'.format(filepath))
                return True
            logger.error('Failed to open VideoWriter for {}'.format(filepath))
            return False

    def add_frame(self, frame):
        with self._lock:
            if self.recording and self.video_writer and frame is not None:
                self.video_writer.write(frame)
                self.frames_written += 1

    def stop_recording(self):
        with self._lock:
            if not self.recording:
                return None
            self.recording = False
            if self.video_writer:
                self.video_writer.release()
                self.video_writer = None
            filepath = os.path.join(self.recordings_dir, self.current_filename)
            duration = (datetime.now() - self.recording_start_time).total_seconds() if self.recording_start_time else 0
            logger.info('Recording stopped: {} ({:.1f}s, {} frames)'.format(
                filepath, duration, self.frames_written))
            return filepath

    def is_recording(self):
        return self.recording

    def get_recording_info(self):
        if not self.recording or not self.recording_start_time:
            return None
        elapsed = (datetime.now() - self.recording_start_time).total_seconds()
        return {
            'filename': self.current_filename,
            'duration_seconds': round(elapsed, 1),
            'frames_written': self.frames_written,
        }

    def get_recordings(self, limit=20):
        if not os.path.exists(self.recordings_dir):
            return []
        files = []
        for f in os.listdir(self.recordings_dir):
            if f.endswith(('.avi', '.mp4')):
                filepath = os.path.join(self.recordings_dir, f)
                size = os.path.getsize(filepath)
                files.append({
                    'filename': f,
                    'path': filepath,
                    'timestamp': os.path.getmtime(filepath),
                    'size': size,
                    'size_mb': round(size / (1024 * 1024), 2),
                })
        files.sort(key=lambda x: x['timestamp'], reverse=True)
        return files[:limit]

    def delete_recording(self, filename):
        filepath = os.path.join(self.recordings_dir, filename)
        if os.path.exists(filepath):
            os.remove(filepath)
            return True
        return False
