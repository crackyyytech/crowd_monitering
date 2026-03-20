import cv2
import os
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class SnapshotManager:
    def __init__(self, config_manager):
        self.config = config_manager
        self.snapshot_dir = self.config.get('snapshot_settings.save_directory', 'snapshots')
        self.ensure_directory()

    def ensure_directory(self):
        os.makedirs(self.snapshot_dir, exist_ok=True)

    def save_snapshot(self, frame, count, density, reason='manual'):
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = 'snapshot_{}_{}people_{}.jpg'.format(reason, count, timestamp)
        filepath = os.path.join(self.snapshot_dir, filename)
        annotated = frame.copy()
        h, w = annotated.shape[:2]
        overlay = annotated.copy()
        cv2.rectangle(overlay, (0, h - 80), (w, h), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.6, annotated, 0.4, 0, annotated)
        lines = [
            'Time: {}'.format(datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
            'Count: {}  Density: {}  Reason: {}'.format(count, density, reason.upper()),
        ]
        y = h - 60
        for line in lines:
            cv2.putText(annotated, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            y += 25
        cv2.imwrite(filepath, annotated, [cv2.IMWRITE_JPEG_QUALITY, 90])
        logger.info('Snapshot saved: {}'.format(filepath))
        return filepath

    def get_snapshots(self, limit=20):
        if not os.path.exists(self.snapshot_dir):
            return []
        files = []
        for f in os.listdir(self.snapshot_dir):
            if f.lower().endswith(('.jpg', '.jpeg', '.png')):
                fp = os.path.join(self.snapshot_dir, f)
                size = os.path.getsize(fp)
                files.append({
                    'filename': f,
                    'path': fp,
                    'timestamp': os.path.getmtime(fp),
                    'size_kb': round(size / 1024, 1),
                })
        files.sort(key=lambda x: x['timestamp'], reverse=True)
        return files[:limit]

    def delete_snapshot(self, filename):
        fp = os.path.join(self.snapshot_dir, filename)
        if os.path.exists(fp):
            os.remove(fp)
            return True
        return False

    def delete_all_snapshots(self):
        count = 0
        for f in os.listdir(self.snapshot_dir):
            if f.lower().endswith(('.jpg', '.jpeg', '.png')):
                try:
                    os.remove(os.path.join(self.snapshot_dir, f))
                    count += 1
                except Exception:
                    pass
        return count
