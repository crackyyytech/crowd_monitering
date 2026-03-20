import cv2
import numpy as np
import logging

logger = logging.getLogger(__name__)


class PrivacyFilter:
    def __init__(self, config_manager):
        self.config = config_manager

    @property
    def blur_strength(self):
        v = self.config.get('privacy_settings.blur_strength', 51)
        return v if v % 2 == 1 else v + 1

    def _face_region(self, frame, x1, y1, x2, y2):
        face_h = int((y2 - y1) * 0.4)
        fy1 = max(0, y1)
        fy2 = min(frame.shape[0], y1 + face_h)
        fx1 = max(0, x1)
        fx2 = min(frame.shape[1], x2)
        return fx1, fy1, fx2, fy2

    def blur_faces(self, frame, detections):
        if not self.config.get('privacy_settings.face_blur_enabled', False):
            return frame
        out = frame.copy()
        k = self.blur_strength
        for det in detections:
            x1, y1, x2, y2 = det
            fx1, fy1, fx2, fy2 = self._face_region(frame, x1, y1, x2, y2)
            if fy2 > fy1 and fx2 > fx1:
                out[fy1:fy2, fx1:fx2] = cv2.GaussianBlur(
                    out[fy1:fy2, fx1:fx2], (k, k), 0)
        return out

    def pixelate_faces(self, frame, detections):
        if not self.config.get('privacy_settings.pixelate_enabled', False):
            return frame
        out = frame.copy()
        pixel_size = self.config.get('privacy_settings.pixel_size', 20)
        for det in detections:
            x1, y1, x2, y2 = det
            fx1, fy1, fx2, fy2 = self._face_region(frame, x1, y1, x2, y2)
            if fy2 > fy1 and fx2 > fx1:
                region = out[fy1:fy2, fx1:fx2]
                h, w = region.shape[:2]
                pw = max(1, w // pixel_size)
                ph = max(1, h // pixel_size)
                small = cv2.resize(region, (pw, ph), interpolation=cv2.INTER_LINEAR)
                out[fy1:fy2, fx1:fx2] = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
        return out

    def silhouette_mask(self, frame, detections):
        """Replace each detected person with a solid silhouette."""
        out = frame.copy()
        for det in detections:
            x1, y1, x2, y2 = det
            x1, y1 = max(0, x1), max(0, y1)
            x2, y2 = min(frame.shape[1], x2), min(frame.shape[0], y2)
            if x2 > x1 and y2 > y1:
                cv2.rectangle(out, (x1, y1), (x2, y2), (80, 80, 80), -1)
        return out

    def apply_privacy_filter(self, frame, detections):
        filter_type = self.config.get('privacy_settings.filter_type', 'none')
        if filter_type == 'blur':
            return self.blur_faces(frame, detections)
        elif filter_type == 'pixelate':
            return self.pixelate_faces(frame, detections)
        elif filter_type == 'silhouette':
            return self.silhouette_mask(frame, detections)
        return frame
