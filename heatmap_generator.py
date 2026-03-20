import cv2
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')
from datetime import datetime
import os
import logging

logger = logging.getLogger(__name__)


class HeatmapGenerator:
    def __init__(self, config_manager):
        self.config = config_manager
        self.heatmap_dir = 'heatmaps'
        self.ensure_directory()
        self.accumulated_heatmap = None
        self.frame_count = 0
        self._blend_alpha = 0.4

    def ensure_directory(self):
        os.makedirs(self.heatmap_dir, exist_ok=True)

    def update_heatmap(self, detections, frame_shape):
        h, w = frame_shape[:2]
        if self.accumulated_heatmap is None:
            self.accumulated_heatmap = np.zeros((h, w), dtype=np.float32)
        current = np.zeros((h, w), dtype=np.float32)
        for det in detections:
            x1, y1, x2, y2 = det
            cx = int((x1 + x2) / 2)
            cy = int((y1 + y2) / 2)
            radius = max(int(max(x2 - x1, y2 - y1) / 2), 10)
            cv2.circle(current, (cx, cy), radius, 1.0, -1)
        current = cv2.GaussianBlur(current, (51, 51), 0)
        self.accumulated_heatmap += current
        self.frame_count += 1
        return current

    def generate_heatmap_overlay(self, frame, detections):
        h, w = frame.shape[:2]
        heatmap = np.zeros((h, w), dtype=np.float32)
        for det in detections:
            x1, y1, x2, y2 = det
            cx = int((x1 + x2) / 2)
            cy = int((y1 + y2) / 2)
            radius = max(int(max(x2 - x1, y2 - y1)), 20)
            cv2.circle(heatmap, (cx, cy), radius, 1.0, -1)
        heatmap = cv2.GaussianBlur(heatmap, (51, 51), 0)
        if heatmap.max() > 0:
            heatmap = heatmap / heatmap.max()
        colored = cv2.applyColorMap((heatmap * 255).astype(np.uint8), cv2.COLORMAP_JET)
        blend = self.config.get('heatmap_settings.blend_alpha', self._blend_alpha)
        return cv2.addWeighted(frame, 1 - blend, colored, blend, 0)

    def save_accumulated_heatmap(self):
        if self.accumulated_heatmap is None or self.frame_count == 0:
            return None
        heatmap = self.accumulated_heatmap / self.frame_count
        if heatmap.max() > 0:
            heatmap = heatmap / heatmap.max()
        colored = cv2.applyColorMap((heatmap * 255).astype(np.uint8), cv2.COLORMAP_JET)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = 'heatmap_{}.png'.format(timestamp)
        filepath = os.path.join(self.heatmap_dir, filename)
        cv2.imwrite(filepath, colored)
        logger.info('Heatmap saved: {}'.format(filepath))
        return filepath

    def reset_heatmap(self):
        self.accumulated_heatmap = None
        self.frame_count = 0

    def get_heatmaps(self, limit=20):
        if not os.path.exists(self.heatmap_dir):
            return []
        files = []
        for f in os.listdir(self.heatmap_dir):
            if f.endswith('.png'):
                fp = os.path.join(self.heatmap_dir, f)
                files.append({'filename': f, 'path': fp, 'timestamp': os.path.getmtime(fp)})
        files.sort(key=lambda x: x['timestamp'], reverse=True)
        return files[:limit]

    def delete_heatmap(self, filename):
        fp = os.path.join(self.heatmap_dir, filename)
        if os.path.exists(fp):
            os.remove(fp)
            return True
        return False
