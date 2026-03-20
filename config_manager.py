import json
import os

class ConfigManager:
    def __init__(self, config_file='config.json'):
        self.config_file = config_file
        self.config = self.load_config()
    
    def load_config(self):
        if os.path.exists(self.config_file):
            with open(self.config_file, 'r') as f:
                return json.load(f)
        return self.get_default_config()
    
    def save_config(self, config=None):
        if config:
            self.config = config
        with open(self.config_file, 'w') as f:
            json.dump(self.config, f, indent=4)
    
    def get_default_config(self):
        return {
            "crowd_thresholds": {"low": 10, "medium": 30, "high": 50},
            "alert_settings": {"enabled": True, "email_enabled": False},
            "camera_settings": {"default_camera": 0, "cameras": []},
            "snapshot_settings": {"auto_capture_on_alert": True, "save_directory": "snapshots"},
            "system": {"update_interval_ms": 2000, "chart_history_limit": 20, "model": "yolov8n.pt"}
        }
    
    def get(self, key, default=None):
        keys = key.split('.')
        value = self.config
        for k in keys:
            value = value.get(k, default)
            if value is None:
                return default
        return value
    
    def set(self, key, value):
        keys = key.split('.')
        config = self.config
        for k in keys[:-1]:
            config = config.setdefault(k, {})
        config[keys[-1]] = value
        self.save_config()
