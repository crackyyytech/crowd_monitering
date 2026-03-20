import cv2
import numpy as np

class ZoneManager:
    def __init__(self, config_manager):
        self.config = config_manager
        self.zones = self.load_zones()
        
    def load_zones(self):
        """Load zones from configuration"""
        zones_config = self.config.get('zone_settings.zones', [])
        return zones_config
    
    def point_in_zone(self, point, zone):
        """Check if point is inside zone polygon"""
        x, y = point
        polygon = np.array(zone['points'])
        
        result = cv2.pointPolygonTest(polygon, (float(x), float(y)), False)
        return result >= 0
    
    def count_people_in_zones(self, detections):
        """Count people in each defined zone"""
        zone_counts = {}
        
        for zone in self.zones:
            zone_id = zone['id']
            zone_counts[zone_id] = {
                'name': zone['name'],
                'count': 0,
                'color': zone.get('color', '#2a5298')
            }
        
        # Count detections in each zone
        for detection in detections:
            x1, y1, x2, y2 = detection
            center_x = int((x1 + x2) / 2)
            center_y = int((y1 + y2) / 2)
            
            for zone in self.zones:
                if self.point_in_zone((center_x, center_y), zone):
                    zone_counts[zone['id']]['count'] += 1
        
        return zone_counts
    
    def draw_zones(self, frame):
        """Draw zone boundaries on frame"""
        overlay = frame.copy()
        
        for zone in self.zones:
            points = np.array(zone['points'], dtype=np.int32)
            color = self._hex_to_bgr(zone.get('color', '#2a5298'))
            
            # Draw filled polygon with transparency
            cv2.fillPoly(overlay, [points], color)
            
            # Draw border
            cv2.polylines(frame, [points], True, color, 2)
            
            # Add zone label
            centroid = points.mean(axis=0).astype(int)
            cv2.putText(frame, zone['name'], tuple(centroid),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        # Blend overlay
        cv2.addWeighted(overlay, 0.2, frame, 0.8, 0, frame)
        
        return frame
    
    def _hex_to_bgr(self, hex_color):
        """Convert hex color to BGR tuple"""
        hex_color = hex_color.lstrip('#')
        rgb = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        return (rgb[2], rgb[1], rgb[0])  # Convert RGB to BGR
