import sqlite3
import threading
from datetime import datetime
import logging
import json

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, db_name='crowd_data.db'):
        self.db_name = db_name
        self._lock = threading.Lock()
        self.init_db()

    def _get_conn(self):
        conn = sqlite3.connect(self.db_name, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        return conn

    def init_db(self):
        with self._lock:
            conn = self._get_conn()
            cursor = conn.cursor()
            cursor.executescript('''
                CREATE TABLE IF NOT EXISTS crowd_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    count INTEGER NOT NULL,
                    density TEXT NOT NULL,
                    camera_id INTEGER DEFAULT 0,
                    zone_data TEXT DEFAULT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_timestamp ON crowd_records(timestamp);
                CREATE INDEX IF NOT EXISTS idx_density   ON crowd_records(density);
                CREATE INDEX IF NOT EXISTS idx_camera    ON crowd_records(camera_id);

                CREATE TABLE IF NOT EXISTS alert_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    count INTEGER NOT NULL,
                    density TEXT NOT NULL,
                    camera_id INTEGER DEFAULT 0,
                    acknowledged INTEGER DEFAULT 0,
                    notes TEXT DEFAULT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_alert_ts ON alert_history(timestamp);

                CREATE TABLE IF NOT EXISTS system_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    cpu_percent REAL,
                    memory_percent REAL,
                    fps REAL
                );
                CREATE INDEX IF NOT EXISTS idx_metrics_ts ON system_metrics(timestamp);

                CREATE TABLE IF NOT EXISTS notifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    message TEXT NOT NULL,
                    type TEXT DEFAULT 'info',
                    priority TEXT DEFAULT 'normal',
                    read INTEGER DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_notif_ts ON notifications(timestamp);

                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    action TEXT NOT NULL,
                    details TEXT DEFAULT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_audit_ts ON audit_log(timestamp);
            ''')
            # Migrations
            self._migrate(cursor)
            conn.commit()
            conn.close()

    def _migrate(self, cursor):
        """Add missing columns to existing tables."""
        def add_col(table, col, col_def):
            cols = [r[1] for r in cursor.execute(f"PRAGMA table_info({table})").fetchall()]
            if col not in cols:
                cursor.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")

        add_col('crowd_records',  'camera_id', 'INTEGER DEFAULT 0')
        add_col('crowd_records',  'zone_data',  'TEXT DEFAULT NULL')
        add_col('alert_history',  'camera_id', 'INTEGER DEFAULT 0')
        add_col('alert_history',  'notes',     'TEXT DEFAULT NULL')

    # ── Records ──────────────────────────────────────────────────────────────
    def save_record(self, count, density, camera_id=0, zone_data=None):
        with self._lock:
            try:
                conn = self._get_conn()
                ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                conn.execute(
                    'INSERT INTO crowd_records (timestamp,count,density,camera_id,zone_data) VALUES (?,?,?,?,?)',
                    (ts, count, density, camera_id, json.dumps(zone_data) if zone_data else None)
                )
                conn.commit(); conn.close()
            except Exception as e:
                logger.error(f"save_record: {e}")

    def get_recent_records(self, limit=20):
        with self._lock:
            try:
                conn = self._get_conn()
                rows = conn.execute(
                    'SELECT timestamp,count,density,camera_id FROM crowd_records ORDER BY id DESC LIMIT ?',
                    (limit,)
                ).fetchall()
                conn.close()
                return [dict(r) for r in reversed(rows)]
            except Exception as e:
                logger.error(f"get_recent_records: {e}"); return []

    def get_records_by_filter(self, start_date=None, end_date=None, min_count=None,
                               max_count=None, densities=None, camera_id=None,
                               sort_by='timestamp', sort_order='desc', limit=500):
        with self._lock:
            try:
                conn = self._get_conn()
                q = 'SELECT timestamp,count,density,camera_id FROM crowd_records WHERE 1=1'
                p = []
                if start_date:  q += ' AND timestamp >= ?'; p.append(start_date)
                if end_date:    q += ' AND timestamp <= ?'; p.append(end_date)
                if min_count is not None: q += ' AND count >= ?'; p.append(min_count)
                if max_count is not None: q += ' AND count <= ?'; p.append(max_count)
                if camera_id is not None: q += ' AND camera_id = ?'; p.append(camera_id)
                if densities:
                    ph = ','.join('?'*len(densities))
                    q += f' AND density IN ({ph})'; p.extend(densities)
                col = 'timestamp' if sort_by == 'timestamp' else 'count'
                q += f' ORDER BY {col} {"DESC" if sort_order=="desc" else "ASC"} LIMIT ?'; p.append(limit)
                rows = conn.execute(q, p).fetchall()
                conn.close()
                return [dict(r) for r in rows]
            except Exception as e:
                logger.error(f"get_records_by_filter: {e}"); return []

    def get_hourly_averages(self, limit=1000):
        with self._lock:
            try:
                conn = self._get_conn()
                rows = conn.execute('''
                    SELECT strftime('%H',timestamp) as hour,
                           AVG(count) as avg_count, COUNT(*) as samples
                    FROM (SELECT timestamp,count FROM crowd_records ORDER BY id DESC LIMIT ?)
                    GROUP BY hour ORDER BY hour
                ''', (limit,)).fetchall()
                conn.close()
                return [dict(r) for r in rows]
            except Exception as e:
                logger.error(f"get_hourly_averages: {e}"); return []

    def get_daily_summary(self, days=7):
        with self._lock:
            try:
                conn = self._get_conn()
                rows = conn.execute('''
                    SELECT strftime('%Y-%m-%d',timestamp) as day,
                           ROUND(AVG(count),1) as avg_count,
                           MAX(count) as max_count,
                           MIN(count) as min_count,
                           COUNT(*) as samples
                    FROM crowd_records
                    WHERE timestamp >= date('now',?)
                    GROUP BY day ORDER BY day
                ''', (f'-{days} days',)).fetchall()
                conn.close()
                return [dict(r) for r in rows]
            except Exception as e:
                logger.error(f"get_daily_summary: {e}"); return []

    def get_statistics(self, limit=1000):
        """Aggregate stats for the last N records."""
        with self._lock:
            try:
                conn = self._get_conn()
                row = conn.execute('''
                    SELECT COUNT(*) as total,
                           ROUND(AVG(count),1) as avg_count,
                           MAX(count) as max_count,
                           MIN(count) as min_count,
                           MIN(timestamp) as first_ts,
                           MAX(timestamp) as last_ts
                    FROM (SELECT count,timestamp FROM crowd_records ORDER BY id DESC LIMIT ?)
                ''', (limit,)).fetchone()
                dist = conn.execute('''
                    SELECT density, COUNT(*) as n
                    FROM (SELECT density FROM crowd_records ORDER BY id DESC LIMIT ?)
                    GROUP BY density
                ''', (limit,)).fetchall()
                conn.close()
                if not row or not row['total']:
                    return None
                d = {'Low': 0, 'Medium': 0, 'High': 0, 'Danger': 0}
                for r in dist:
                    d[r['density']] = r['n']
                return {
                    'total_records': row['total'],
                    'average_count': row['avg_count'] or 0,
                    'max_count': row['max_count'] or 0,
                    'min_count': row['min_count'] or 0,
                    'first_record': row['first_ts'] or '',
                    'last_record': row['last_ts'] or '',
                    'density_distribution': d,
                }
            except Exception as e:
                logger.error(f"get_statistics: {e}"); return None

    # ── Alerts ────────────────────────────────────────────────────────────────
    def save_alert(self, count, density, camera_id=0):
        with self._lock:
            try:
                conn = self._get_conn()
                ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                conn.execute(
                    'INSERT INTO alert_history (timestamp,count,density,camera_id) VALUES (?,?,?,?)',
                    (ts, count, density, camera_id)
                )
                conn.commit(); conn.close()
                return {'timestamp': ts, 'count': count, 'density': density}
            except Exception as e:
                logger.error(f"save_alert: {e}"); return None

    def get_alert_history(self, limit=50):
        with self._lock:
            try:
                conn = self._get_conn()
                rows = conn.execute(
                    'SELECT id,timestamp,count,density,camera_id,acknowledged FROM alert_history ORDER BY id DESC LIMIT ?',
                    (limit,)
                ).fetchall()
                conn.close()
                return [dict(r) for r in rows]
            except Exception as e:
                logger.error(f"get_alert_history: {e}"); return []

    def acknowledge_alert(self, timestamp):
        with self._lock:
            try:
                conn = self._get_conn()
                conn.execute('UPDATE alert_history SET acknowledged=1 WHERE timestamp=?', (timestamp,))
                conn.commit(); conn.close()
                return True
            except Exception as e:
                logger.error(f"acknowledge_alert: {e}"); return False

    def get_alert_stats(self):
        """Summary counts for alert dashboard."""
        with self._lock:
            try:
                conn = self._get_conn()
                row = conn.execute('''
                    SELECT COUNT(*) as total,
                           SUM(CASE WHEN acknowledged=0 THEN 1 ELSE 0 END) as unacked,
                           SUM(CASE WHEN density='Danger' THEN 1 ELSE 0 END) as danger_count
                    FROM alert_history
                ''').fetchone()
                conn.close()
                return dict(row) if row else {}
            except Exception as e:
                logger.error(f"get_alert_stats: {e}"); return {}

    # ── Notifications (persistent) ────────────────────────────────────────────
    def save_notification(self, message, ntype='info', priority='normal'):
        with self._lock:
            try:
                conn = self._get_conn()
                ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                cur = conn.execute(
                    'INSERT INTO notifications (timestamp,message,type,priority) VALUES (?,?,?,?)',
                    (ts, message, ntype, priority)
                )
                conn.commit()
                nid = cur.lastrowid
                conn.close()
                return nid
            except Exception as e:
                logger.error(f"save_notification: {e}"); return None

    def get_notifications(self, limit=50, unread_only=False):
        with self._lock:
            try:
                conn = self._get_conn()
                q = 'SELECT id,timestamp,message,type,priority,read FROM notifications'
                if unread_only:
                    q += ' WHERE read=0'
                q += ' ORDER BY id DESC LIMIT ?'
                rows = conn.execute(q, (limit,)).fetchall()
                conn.close()
                return [dict(r) for r in rows]
            except Exception as e:
                logger.error(f"get_notifications: {e}"); return []

    def mark_notification_read(self, nid):
        with self._lock:
            try:
                conn = self._get_conn()
                conn.execute('UPDATE notifications SET read=1 WHERE id=?', (nid,))
                conn.commit(); conn.close()
                return True
            except Exception as e:
                logger.error(f"mark_notification_read: {e}"); return False

    def mark_all_notifications_read(self):
        with self._lock:
            try:
                conn = self._get_conn()
                conn.execute('UPDATE notifications SET read=1')
                conn.commit(); conn.close()
            except Exception as e:
                logger.error(f"mark_all_notifications_read: {e}")

    def clear_notifications(self):
        with self._lock:
            try:
                conn = self._get_conn()
                conn.execute('DELETE FROM notifications')
                conn.commit(); conn.close()
            except Exception as e:
                logger.error(f"clear_notifications: {e}")

    def get_unread_notification_count(self):
        with self._lock:
            try:
                conn = self._get_conn()
                row = conn.execute('SELECT COUNT(*) as n FROM notifications WHERE read=0').fetchone()
                conn.close()
                return row['n'] if row else 0
            except Exception as e:
                logger.error(f"get_unread_notification_count: {e}"); return 0

    # ── Audit log ─────────────────────────────────────────────────────────────
    def log_action(self, action, details=None):
        with self._lock:
            try:
                conn = self._get_conn()
                ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                conn.execute(
                    'INSERT INTO audit_log (timestamp,action,details) VALUES (?,?,?)',
                    (ts, action, json.dumps(details) if details else None)
                )
                conn.commit(); conn.close()
            except Exception as e:
                logger.error(f"log_action: {e}")

    def get_audit_log(self, limit=100):
        with self._lock:
            try:
                conn = self._get_conn()
                rows = conn.execute(
                    'SELECT timestamp,action,details FROM audit_log ORDER BY id DESC LIMIT ?',
                    (limit,)
                ).fetchall()
                conn.close()
                return [dict(r) for r in rows]
            except Exception as e:
                logger.error(f"get_audit_log: {e}"); return []

    # ── System metrics ────────────────────────────────────────────────────────
    def save_system_metrics(self, cpu, memory, fps):
        with self._lock:
            try:
                conn = self._get_conn()
                ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                conn.execute(
                    'INSERT INTO system_metrics (timestamp,cpu_percent,memory_percent,fps) VALUES (?,?,?,?)',
                    (ts, cpu, memory, fps)
                )
                conn.commit(); conn.close()
            except Exception as e:
                logger.error(f"save_system_metrics: {e}")

    # ── Maintenance ───────────────────────────────────────────────────────────
    def purge_old_records(self, keep_days=30):
        with self._lock:
            try:
                conn = self._get_conn()
                for table in ('crowd_records', 'system_metrics', 'audit_log'):
                    conn.execute(
                        f"DELETE FROM {table} WHERE timestamp < datetime('now',?)",
                        (f'-{keep_days} days',)
                    )
                conn.commit(); conn.close()
            except Exception as e:
                logger.error(f"purge_old_records: {e}")

    def get_db_stats(self):
        """Row counts per table."""
        with self._lock:
            try:
                conn = self._get_conn()
                tables = ['crowd_records', 'alert_history', 'system_metrics', 'notifications', 'audit_log']
                result = {}
                for t in tables:
                    row = conn.execute(f'SELECT COUNT(*) as n FROM {t}').fetchone()
                    result[t] = row['n'] if row else 0
                conn.close()
                return result
            except Exception as e:
                logger.error(f"get_db_stats: {e}"); return {}
