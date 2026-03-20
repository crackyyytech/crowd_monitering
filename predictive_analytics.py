import numpy as np
from datetime import datetime, timedelta
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler
import logging

logger = logging.getLogger(__name__)


class PredictiveAnalytics:
    def __init__(self, database):
        self.db = database
        self.model = LinearRegression()
        self.scaler = StandardScaler()

    def predict_next_hour(self, limit=200):
        records = self.db.get_recent_records(limit)
        if len(records) < 10:
            return None
        timestamps, counts = [], []
        for r in records:
            try:
                dt = datetime.strptime(r['timestamp'], '%Y-%m-%d %H:%M:%S')
                timestamps.append(dt.timestamp())
                counts.append(r['count'])
            except Exception:
                continue
        if len(timestamps) < 10:
            return None
        timestamps = np.array(timestamps)
        counts = np.array(counts)
        t_norm = (timestamps - timestamps[0]) / 60
        hours = np.array([(datetime.fromtimestamp(ts).hour) for ts in timestamps])
        X = np.column_stack([t_norm, hours])
        self.model.fit(X, counts)
        next_ts = timestamps[-1] + 3600
        next_hour = datetime.fromtimestamp(next_ts).hour
        next_t_norm = t_norm[-1] + 60
        prediction = max(0, int(self.model.predict([[next_t_norm, next_hour]])[0]))
        score = max(0.0, self.model.score(X, counts))
        trend = 'increasing' if prediction > counts[-1] else 'decreasing'
        return {
            'predicted_count': prediction,
            'confidence': round(score, 3),
            'trend': trend,
            'prediction_time': (datetime.now() + timedelta(hours=1)).strftime('%H:%M'),
            'current_count': int(counts[-1]),
        }

    def detect_anomalies(self, limit=100, z_threshold=2.5):
        """Flag records where count deviates more than z_threshold std devs from mean."""
        records = self.db.get_recent_records(limit)
        if len(records) < 10:
            return []
        counts = np.array([r['count'] for r in records])
        mean = counts.mean()
        std = counts.std()
        if std == 0:
            return []
        anomalies = []
        for r in records:
            z = abs(r['count'] - mean) / std
            if z > z_threshold:
                anomalies.append({
                    'timestamp': r['timestamp'],
                    'count': r['count'],
                    'z_score': round(float(z), 2),
                    'deviation': round(float(r['count'] - mean), 1),
                    'mean': round(float(mean), 1),
                })
        return sorted(anomalies, key=lambda x: x['z_score'], reverse=True)[:20]

    def get_peak_hours(self, limit=500):
        hourly = self.db.get_hourly_averages(limit)
        if not hourly:
            records = self.db.get_recent_records(limit)
            if len(records) < 20:
                return None
            hourly_data = {}
            for r in records:
                try:
                    h = datetime.strptime(r['timestamp'], '%Y-%m-%d %H:%M:%S').hour
                    hourly_data.setdefault(h, []).append(r['count'])
                except Exception:
                    continue
            hourly = [{'hour': str(h).zfill(2), 'avg_count': sum(v)/len(v)}
                      for h, v in hourly_data.items()]
        sorted_hours = sorted(hourly, key=lambda x: float(x['avg_count']), reverse=True)
        def fmt(item):
            return {'hour': '{}:00'.format(str(item['hour']).zfill(2)),
                    'avg_count': round(float(item['avg_count']), 1)}
        return {
            'peak_hours': [fmt(h) for h in sorted_hours[:5]],
            'quietest_hours': [fmt(h) for h in sorted_hours[-5:]],
        }

    def get_trend_analysis(self, limit=100):
        records = self.db.get_recent_records(limit)
        if len(records) < 10:
            return None
        counts = [r['count'] for r in records]
        window = min(10, len(counts) // 2)
        moving_avg = np.convolve(counts, np.ones(window) / window, mode='valid')
        trend_slope = (moving_avg[-1] - moving_avg[0]) / max(len(moving_avg), 1)
        if trend_slope > 0.5:
            trend = 'strongly_increasing'
        elif trend_slope > 0.1:
            trend = 'increasing'
        elif trend_slope < -0.5:
            trend = 'strongly_decreasing'
        elif trend_slope < -0.1:
            trend = 'decreasing'
        else:
            trend = 'stable'
        return {
            'current_trend': trend,
            'average_count': round(float(np.mean(counts)), 1),
            'max_count': int(max(counts)),
            'min_count': int(min(counts)),
            'volatility': round(float(np.std(counts)), 1),
            'recent_change': round(counts[-1] - counts[0], 1),
        }

    def get_daily_summary(self, days=7):
        return self.db.get_daily_summary(days)
