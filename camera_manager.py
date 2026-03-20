import cv2
import platform

class CameraManager:
    def __init__(self, config_manager):
        self.config = config_manager
        self.available_cameras = []
        self.current_camera_id = config_manager.get('camera_settings.default_camera', 0)
        
    def detect_cameras(self, max_cameras=10):
        """Detect all available cameras"""
        available = []
        
        for i in range(max_cameras):
            cap = cv2.VideoCapture(i)
            if cap.isOpened():
                # Try to read a frame to verify camera works
                ret, frame = cap.read()
                if ret:
                    # Get camera properties
                    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    fps = int(cap.get(cv2.CAP_PROP_FPS))
                    
                    camera_info = {
                        'id': i,
                        'name': self._get_camera_name(i),
                        'resolution': f'{width}x{height}',
                        'fps': fps if fps > 0 else 30,
                        'status': 'active',
                        'type': self._detect_camera_type(i)
                    }
                    available.append(camera_info)
                cap.release()
        
        self.available_cameras = available
        return available
    
    def _get_camera_name(self, camera_id):
        """Get camera name from config or generate default"""
        cameras = self.config.get('camera_settings.cameras', [])
        for cam in cameras:
            if cam.get('id') == camera_id:
                return cam.get('name', f'Camera {camera_id}')
        
        # Generate default name
        if camera_id == 0:
            return 'Built-in Camera'
        else:
            return f'USB Camera {camera_id}'
    
    def _detect_camera_type(self, camera_id):
        """Detect if camera is internal or USB"""
        if camera_id == 0:
            return 'Internal'
        else:
            return 'USB/External'
    
    def get_camera_info(self, camera_id):
        """Get detailed information about a specific camera"""
        cap = cv2.VideoCapture(camera_id)
        
        if not cap.isOpened():
            return None
        
        ret, frame = cap.read()
        if not ret:
            cap.release()
            return None
        
        info = {
            'id': camera_id,
            'name': self._get_camera_name(camera_id),
            'width': int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            'height': int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            'fps': int(cap.get(cv2.CAP_PROP_FPS)),
            'brightness': int(cap.get(cv2.CAP_PROP_BRIGHTNESS)),
            'contrast': int(cap.get(cv2.CAP_PROP_CONTRAST)),
            'saturation': int(cap.get(cv2.CAP_PROP_SATURATION)),
            'backend': cap.getBackendName(),
            'type': self._detect_camera_type(camera_id),
            'status': 'active'
        }
        
        cap.release()
        return info
    
    def add_camera(self, camera_id, name, location=''):
        """Add a new camera to configuration"""
        cameras = self.config.get('camera_settings.cameras', [])
        
        # Check if camera already exists
        for cam in cameras:
            if cam['id'] == camera_id:
                # Update existing camera
                cam['name'] = name
                cam['location'] = location
                self.config.set('camera_settings.cameras', cameras)
                return True
        
        # Add new camera
        new_camera = {
            'id': camera_id,
            'name': name,
            'location': location
        }
        cameras.append(new_camera)
        self.config.set('camera_settings.cameras', cameras)
        return True
    
    def remove_camera(self, camera_id):
        """Remove a camera from configuration"""
        cameras = self.config.get('camera_settings.cameras', [])
        cameras = [cam for cam in cameras if cam['id'] != camera_id]
        self.config.set('camera_settings.cameras', cameras)
        return True
    
    def set_default_camera(self, camera_id):
        """Set default camera"""
        self.config.set('camera_settings.default_camera', camera_id)
        self.current_camera_id = camera_id
        return True
    
    def test_camera(self, camera_id):
        """Test if camera is working"""
        cap = cv2.VideoCapture(camera_id)
        
        if not cap.isOpened():
            return {'success': False, 'error': 'Cannot open camera'}
        
        ret, frame = cap.read()
        cap.release()
        
        if not ret:
            return {'success': False, 'error': 'Cannot read from camera'}
        
        return {'success': True, 'message': 'Camera is working'}
    
    def get_all_cameras(self):
        """Get all configured cameras"""
        return self.config.get('camera_settings.cameras', [])
    
    def get_system_info(self):
        """Get system camera information"""
        return {
            'platform': platform.system(),
            'available_cameras': len(self.available_cameras),
            'current_camera': self.current_camera_id,
            'opencv_version': cv2.__version__
        }
