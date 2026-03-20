import smtplib
import threading
import logging
import json
try:
    import urllib.request as _urllib
except ImportError:
    _urllib = None
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage
from datetime import datetime
import os

logger = logging.getLogger(__name__)


class AlertSystem:
    def __init__(self, config_manager, database=None):
        self.config = config_manager
        self.db = database
        self.last_alert_time = None

    def should_send_alert(self, count, density):
        if not self.config.get('alert_settings.enabled', False):
            return False
        threshold = self.config.get('crowd_thresholds.high', 50)
        if count <= threshold:
            return False
        cooldown = self.config.get('alert_settings.alert_cooldown_seconds', 300)
        if self.last_alert_time:
            elapsed = (datetime.now() - self.last_alert_time).total_seconds()
            if elapsed < cooldown:
                return False
        return True

    def send_alert(self, count, density, snapshot_path=None):
        self.last_alert_time = datetime.now()
        alert_data = {
            'timestamp': self.last_alert_time.strftime('%Y-%m-%d %H:%M:%S'),
            'count': count,
            'density': density,
        }
        if self.db:
            self.db.save_alert(count, density)
        if self.config.get('alert_settings.email_enabled', False):
            t = threading.Thread(
                target=self._send_email_alert,
                args=(count, density, snapshot_path),
                daemon=True,
            )
            t.start()
        # Webhook support
        webhook_url = self.config.get('alert_settings.webhook_url', '')
        if webhook_url:
            t2 = threading.Thread(
                target=self._send_webhook,
                args=(webhook_url, count, density, alert_data['timestamp']),
                daemon=True,
            )
            t2.start()
        return alert_data

    def _send_webhook(self, url, count, density, timestamp):
        """POST a JSON payload to a webhook URL (Slack, Teams, custom)."""
        try:
            payload = json.dumps({
                'text': f'🚨 Crowd Alert: {count} people detected — Density: {density}',
                'count': count,
                'density': density,
                'timestamp': timestamp,
            }).encode('utf-8')
            req = _urllib.Request(url, data=payload,
                                  headers={'Content-Type': 'application/json'})
            with _urllib.urlopen(req, timeout=5) as resp:
                logger.info(f'Webhook sent, status {resp.status}')
        except Exception as e:
            logger.error(f'Webhook failed: {e}')

    def _send_email_alert(self, count, density, snapshot_path=None):
        try:
            smtp_server = self.config.get('alert_settings.smtp_server')
            smtp_port = self.config.get('alert_settings.smtp_port', 587)
            username = self.config.get('alert_settings.smtp_username')
            password = self.config.get('alert_settings.smtp_password')
            recipients = self.config.get('alert_settings.email_recipients', [])
            if not all([smtp_server, username, password, recipients]):
                return False
            msg = MIMEMultipart()
            msg['From'] = username
            msg['To'] = ', '.join(recipients)
            msg['Subject'] = f'Crowd Alert: {count} People Detected'
            body = f"""<html><body>
                <h2>Crowd Alert</h2>
                <p>{self.last_alert_time.strftime('%Y-%m-%d %H:%M:%S')}</p>
                <p><strong>Count:</strong> {count}</p>
                <p><strong>Density:</strong> {density}</p>
                <p><strong>Status:</strong> DANGER — Immediate action required</p>
                <hr><p style="color:#666;">Automated alert from Crowd Monitoring System.</p>
            </body></html>"""
            msg.attach(MIMEText(body, 'html'))
            if snapshot_path and os.path.exists(snapshot_path):
                with open(snapshot_path, 'rb') as f:
                    img = MIMEImage(f.read())
                    img.add_header('Content-Disposition', 'attachment', filename='snapshot.jpg')
                    msg.attach(img)
            with smtplib.SMTP(smtp_server, smtp_port) as server:
                server.starttls()
                server.login(username, password)
                server.send_message(msg)
            logger.info("Alert email sent successfully.")
            return True
        except Exception as e:
            logger.error(f"Email alert failed: {e}")
            return False

    def get_alert_history(self, limit=50):
        if self.db:
            return self.db.get_alert_history(limit)
        return []

    def get_alert_stats(self):
        if self.db:
            return self.db.get_alert_stats()
        return {}

    def acknowledge_alert(self, timestamp):
        if self.db:
            return self.db.acknowledge_alert(timestamp)
        return False
