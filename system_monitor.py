import psutil
import time
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class SystemMonitor:
    def __init__(self):
        self.start_time = time.time()
        self.frame_count = 0
        self.last_fps_time = time.time()
        self.current_fps = 0.0
        self._metrics_history = []
        self._max_history = 60

    def get_system_metrics(self):
        try:
            cpu     = psutil.cpu_percent(interval=0.1)
            mem     = psutil.virtual_memory()
            disk    = psutil.disk_usage('/')
            net     = psutil.net_io_counters()
            uptime  = time.time() - self.start_time

            metrics = {
                'cpu_percent':      round(cpu, 1),
                'memory_percent':   round(mem.percent, 1),
                'memory_used_mb':   round(mem.used / 1024**2, 1),
                'memory_total_mb':  round(mem.total / 1024**2, 1),
                'memory_available_mb': round(mem.available / 1024**2, 1),
                'disk_percent':     round(disk.percent, 1),
                'disk_used_gb':     round(disk.used / 1024**3, 1),
                'disk_total_gb':    round(disk.total / 1024**3, 1),
                'disk_free_gb':     round(disk.free / 1024**3, 1),
                'net_sent_mb':      round(net.bytes_sent / 1024**2, 1),
                'net_recv_mb':      round(net.bytes_recv / 1024**2, 1),
                'uptime_seconds':   int(uptime),
                'uptime_hours':     round(uptime / 3600, 2),
                'fps':              self.current_fps,
                'timestamp':        datetime.now().strftime('%H:%M:%S'),
                'cpu_count':        psutil.cpu_count(),
            }

            self._metrics_history.append({
                'timestamp': metrics['timestamp'],
                'cpu':    metrics['cpu_percent'],
                'memory': metrics['memory_percent'],
                'fps':    self.current_fps,
            })
            if len(self._metrics_history) > self._max_history:
                self._metrics_history.pop(0)

            return metrics
        except Exception as e:
            logger.error(f"get_system_metrics: {e}")
            return {}

    def get_metrics_history(self):
        return list(self._metrics_history)

    def update_fps(self):
        self.frame_count += 1
        now = time.time()
        elapsed = now - self.last_fps_time
        if elapsed >= 1.0:
            self.current_fps = round(self.frame_count / elapsed, 1)
            self.frame_count = 0
            self.last_fps_time = now

    def get_process_info(self):
        try:
            p = psutil.Process()
            with p.oneshot():
                return {
                    'cpu_percent':  round(p.cpu_percent(), 1),
                    'memory_mb':    round(p.memory_info().rss / 1024**2, 1),
                    'threads':      p.num_threads(),
                    'status':       p.status(),
                    'open_files':   len(p.open_files()),
                    'connections':  len(p.connections()),
                }
        except Exception as e:
            logger.error(f"get_process_info: {e}")
            return {}

    def get_health_status(self):
        m = self.get_system_metrics()
        if not m:
            return 'unknown'
        cpu  = m.get('cpu_percent', 0)
        mem  = m.get('memory_percent', 0)
        disk = m.get('disk_percent', 0)
        if cpu > 90 or mem > 90 or disk > 95:
            return 'critical'
        if cpu > 70 or mem > 75 or disk > 85:
            return 'warning'
        return 'ok'

    def get_summary(self):
        """One-call summary for dashboard widgets."""
        m = self.get_system_metrics()
        p = self.get_process_info()
        h = self.get_health_status()
        return {'system': m, 'process': p, 'health': h}
