"""
NotificationManager — now backed by the database for persistence across restarts.
Falls back to in-memory deque if no db is provided.
"""
from datetime import datetime
from collections import deque
import logging

logger = logging.getLogger(__name__)


class NotificationManager:
    def __init__(self, max_size=200, database=None):
        self.db = database
        self._mem = deque(maxlen=max_size)
        self._id_counter = 0

    def add_notification(self, message, ntype='info', priority='normal'):
        ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        if self.db:
            nid = self.db.save_notification(message, ntype, priority)
        else:
            self._id_counter += 1
            nid = self._id_counter
        notif = {
            'id': nid,
            'message': message,
            'type': ntype,
            'priority': priority,
            'timestamp': ts,
            'read': False,
        }
        self._mem.appendleft(notif)
        return notif

    def get_notifications(self, limit=50, unread_only=False):
        if self.db:
            rows = self.db.get_notifications(limit=limit, unread_only=unread_only)
            # normalise 'read' field (sqlite returns 0/1)
            for r in rows:
                r['read'] = bool(r.get('read', 0))
            return rows
        notifs = list(self._mem)[:limit]
        if unread_only:
            notifs = [n for n in notifs if not n['read']]
        return notifs

    def mark_as_read(self, notification_id):
        if self.db:
            return self.db.mark_notification_read(notification_id)
        for n in self._mem:
            if n['id'] == notification_id:
                n['read'] = True
                return True
        return False

    def mark_all_as_read(self):
        if self.db:
            self.db.mark_all_notifications_read()
        for n in self._mem:
            n['read'] = True

    def get_unread_count(self):
        if self.db:
            return self.db.get_unread_notification_count()
        return sum(1 for n in self._mem if not n['read'])

    def clear_all(self):
        if self.db:
            self.db.clear_notifications()
        self._mem.clear()
