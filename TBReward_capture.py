# ============================================================================
# TBReward_capture.py - VERSIÓN SIMPLIFICADA
# ============================================================================
"""
Sistema ultra-simple para capturar imágenes de premios.
Solo captura imágenes, NO maneja base de datos.
La lógica de BD está en TBDatabase_manager.py
"""

import os
import time
import pyautogui
from datetime import datetime
import cv2
import numpy as np

class RewardCaptureSimple:
    """Sistema mínimo para captura de imágenes."""
    
    def __init__(self, config=None):
        """
        Inicializa con configuración mínima.
        
        Args:
            config: dict con 'reward_icon_x1', 'reward_icon_y1', etc.
                   o None para usar defaults
        """
        # Valores por defecto
        defaults = {
            'reward_icon_x1': 920,
            'reward_icon_y1': 850,
            'reward_icon_x2': 1000,
            'reward_icon_y2': 930,
            'capture_count': 2,
            'capture_delay_ms': 50,
            'base_dir': None  # Se calculará si no se proporciona
        }
        
        # Usar configuración proporcionada o defaults
        if config:
            self.reward_icon_x1 = config.get('reward_icon_x1', defaults['reward_icon_x1'])
            self.reward_icon_y1 = config.get('reward_icon_y1', defaults['reward_icon_y1'])
            self.reward_icon_x2 = config.get('reward_icon_x2', defaults['reward_icon_x2'])
            self.reward_icon_y2 = config.get('reward_icon_y2', defaults['reward_icon_y2'])
            self.capture_count = config.get('capture_count', defaults['capture_count'])
            self.capture_delay_ms = config.get('capture_delay_ms', defaults['capture_delay_ms'])
            self.base_dir = config.get('base_dir', defaults['base_dir'])
        else:
            for key, value in defaults.items():
                setattr(self, key, value)
        
        # Calcular región
        self.reward_region = (
            self.reward_icon_x1,
            self.reward_icon_y1,
            self.reward_icon_x2 - self.reward_icon_x1,
            self.reward_icon_y2 - self.reward_icon_y1
        )
        
        # Configurar directorios
        self.rewards_dir = self._setup_directories()
        
        print(f"[REWARD] Initialized: {self.capture_count} shots, {self.capture_delay_ms}ms delay")
        print(f"[REWARD] Saving to: {self.rewards_dir}")
    
    def _setup_directories(self):
        """Crear estructura de directorios."""
        if self.base_dir:
            # Usar directorio base proporcionado
            base_rewards_dir = os.path.join(self.base_dir, "rewards")
        else:
            # Directorio por defecto: data/training/rewards/
            current_dir = os.path.dirname(os.path.abspath(__file__))
            # Si estamos en bin/ChestDataProcessor, subir niveles
            if 'bin' in current_dir and 'ChestDataProcessor' in current_dir:
                project_root = os.path.dirname(os.path.dirname(current_dir))
            else:
                project_root = os.getcwd()
            
            base_rewards_dir = os.path.join(project_root, "data", "training", "rewards")
        
        # Crear directorio base
        os.makedirs(base_rewards_dir, exist_ok=True)
        
        # Crear subdirectorio por fecha
        today = datetime.now().strftime("%Y-%m-%d")
        today_dir = os.path.join(base_rewards_dir, today)
        os.makedirs(today_dir, exist_ok=True)
        
        self.today_dir = today_dir
        return base_rewards_dir
    
    def capture_reward_icon(self, chest_id=None):
        """
        Capturar imágenes de la región del premio.
        
        Args:
            chest_id: ID del cofre (para nombrar archivos)
            
        Returns:
            list: Rutas COMPLETAS de las imágenes guardadas
        """
        image_paths = []
        
        try:
            timestamp = datetime.now().strftime("%H%M%S_%f")[:-3]  # HHMMSS_micro
            
            for i in range(self.capture_count):
                if i > 0:
                    time.sleep(self.capture_delay_ms / 1000.0)
                
                # 1. Capturar pantalla
                screenshot = pyautogui.screenshot(region=self.reward_region)
                img_array = np.array(screenshot)
                
                # 2. Generar nombre de archivo
                if chest_id:
                    filename = f"reward_{chest_id:06d}_{timestamp}_cap{i+1}.png"
                else:
                    filename = f"reward_{timestamp}_cap{i+1}.png"
                
                filepath = os.path.join(self.today_dir, filename)
                
                # 3. Guardar imagen
                cv2.imwrite(filepath, cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR))
                
                # 4. Verificar que se guardó
                if os.path.exists(filepath):
                    image_paths.append(filepath)
                    print(f"  ✓ Saved: {os.path.basename(filepath)}")
                else:
                    print(f"  ✗ Failed to save: {filename}")
            
            return image_paths
            
        except Exception as e:
            print(f"[ERROR] Capture failed: {e}")
            import traceback
            traceback.print_exc()
            return image_paths
        
    def get_directory_structure(self):
        """Obtener información sobre la estructura de directorios."""
        structure = {
            'base_dir': self.rewards_dir,
            'today_dir': self.today_dir,
            'today': datetime.now().strftime("%Y-%m-%d"),
            'total_images_today': 0
        }
        
        # Contar imágenes de hoy
        if os.path.exists(self.today_dir):
            png_files = [f for f in os.listdir(self.today_dir) if f.lower().endswith('.png')]
            structure['total_images_today'] = len(png_files)
        
        return structure
        
    def quick_capture(self, chest_id=None):
        """
        Captura rápida (1 sola imagen).
        Para cuando no se necesita múltiples capturas.
        """
        try:
            # Capturar pantalla
            screenshot = pyautogui.screenshot(region=self.reward_region)
            img_array = np.array(screenshot)
            
            # Generar nombre de archivo
            timestamp = datetime.now().strftime("%H%M%S_%f")[:-3]
            if chest_id:
                filename = f"quick_reward_{chest_id:06d}_{timestamp}.png"
            else:
                filename = f"quick_reward_{timestamp}.png"
            
            filepath = os.path.join(self.today_dir, filename)
            
            # Guardar imagen
            cv2.imwrite(filepath, cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR))
            
            print(f"  ✓ Quick capture: {os.path.basename(filepath)}")
            return filepath
            
        except Exception as e:
            print(f"[ERROR] Quick capture failed: {e}")
            return None

# ============================================================================
# FUNCIÓN DE CONVENIENCIA
# ============================================================================
def capture_reward_images(chest_id=None, config=None):
    """
    Función de conveniencia para captura rápida.
    
    Usage:
        from TBReward_capture import capture_reward_images
        
        image_paths = capture_reward_images(
            chest_id=123,
            config={
                'reward_icon_x1': 920,
                'reward_icon_y1': 850,
                'capture_count': 2
            }
        )
    """
    capturer = RewardCaptureSimple(config)
    return capturer.capture_images(chest_id)

def get_rewards_directory_info():
    """Obtener información sobre la carpeta de recompensas."""
    capturer = RewardCaptureSimple()
    return capturer.get_directory_structure()

def capture_reward_simple(chest_id=None, config=None):
    """
    Función de conveniencia para captura rápida.
    
    Usage:
        from TBReward_capture import capture_reward_simple
        
        image_paths = capture_reward_simple(chest_id=123, config=my_config)
    """
    capturer = RewardCaptureSimple(config)
    return capturer.capture_reward_icon(chest_id)