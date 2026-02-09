"""
reward_instant_capture.py - Versión simplificada
Solo captura imágenes Y las registra en la base de datos
"""

import os
import time
import pyautogui
from datetime import datetime
import cv2
import numpy as np
import traceback

from reward_ml_classifier import get_classifier

def capture_prize_for_chest(chest_id=None, region=None, db_manager=None):
    """
    Captura imágenes del icono del premio y las registra en la BD
    """
    print(f"### [REWARD CAPTURE] Iniciando captura para chest_id={chest_id}")
    
    print(f"### [REWARD CAPTURE] db_manager recibido: {db_manager}")
    print(f"### [REWARD CAPTURE] db_manager tiene 'connection': {hasattr(db_manager, 'connection') if db_manager else 'None'}")
    
    # Valores por defecto
    if not region:
        region = {
            'x1': 920, 'y1': 850,
            'x2': 1000, 'y2': 930
        }
    
    # Extraer coordenadas
    x1 = region.get('x1', 920)
    y1 = region.get('y1', 850)
    x2 = region.get('x2', 1000)
    y2 = region.get('y2', 930)
    width = x2 - x1
    height = y2 - y1
    
    # Directorios
    base_dir = os.path.join("..", "data", "training", "rewards", "raw_captures")
    today = datetime.now().strftime("%Y-%m-%d")
    today_dir = os.path.join(base_dir, today)
    os.makedirs(today_dir, exist_ok=True)
    
    # Capturar imágenes
    image_paths = []
    reward_capture_ids = []  # ✅ LISTA para guardar IDs de reward_captures
    timestamp = datetime.now().strftime("%H%M%S_%f")[:-3]
    
    try:
        # CAPTURAR IMÁGENES (sin ML prediction dentro del loop)
        for i in range(1):  # Capturar 2 imágenes--> ESTO CAMBIARLO, PARA QUE TENGA EN CUENTA EL capture_count
            if i > 0:
                time.sleep(0.05)
            
            # Capturar pantalla
            screenshot = pyautogui.screenshot(region=(x1, y1, width, height))
            img_array = np.array(screenshot)
            
            # Generar nombre de archivo
            if chest_id:
                filename = f"reward_{chest_id:06d}_{timestamp}_cap{i+1}.png"
            else:
                filename = f"reward_unknown_{timestamp}_cap{i+1}.png"
            
            filepath = os.path.join(today_dir, filename)
            
            # Guardar imagen
            cv2.imwrite(filepath, cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR))
            
            if os.path.exists(filepath):
                image_paths.append(filepath)
                print(f"  ✓ Imagen guardada: {os.path.basename(filepath)}")
                
                # Registrar en BD
                if db_manager and chest_id and isinstance(chest_id, int):
                    try:
                        reward_capture_id = db_manager.insert_reward_capture(
                            chest_id=chest_id,
                            image_path=filepath,
                            capture_timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        )
                        if reward_capture_id:
                            print(f"  ✓ Registrado en BD (ID: {reward_capture_id})")
                            reward_capture_ids.append(reward_capture_id)  # ✅ GUARDAR ID
                    except Exception as db_error:
                        print(f"  ❌ Error al registrar en BD: {db_error}")
        
        # PREDICCIÓN ML (fuera del loop, después de capturar)
        ml_prediction = None
        if len(image_paths) > 0 and len(reward_capture_ids) > 0 and db_manager:
            try:
                classifier = get_classifier()
                image = cv2.imread(image_paths[0])  # Usar primera imagen
                
                if image is not None:
                    
                    print(f"### [IMAGE CHECK] Tamaño imagen cargada: {image.shape}")
                    print(f"### [IMAGE CHECK] Esperado: 80x80 o similar")
    
                    # idioma FORMATO EN LOS ICONOS
                    ocr_language_for_icons = 'en'  # Por defecto
                    
                    if db_manager and hasattr(db_manager, 'language'):
                        ocr_language_for_icons = db_manager.language
                    
                    print(f"### [OCR LANGUAGE] Iconos siempre en inglés, usando: 'en' = {ocr_language_for_icons}")
                    
                    # Llamada al clasificador CON OCR
                    if db_manager and hasattr(db_manager, 'connection'):
                        print(f"### [DB MANAGER] db_manager válido, pasando a OCR")
                        prediction = classifier.predict_and_save(
                            image=image,
                            id_reward_capture=reward_capture_ids[0],
                            db_manager=db_manager,  # ✅ Pasar db_manager
                            min_confidence=0.6,
                            use_ocr=True,
                            game_language='en'  # ✅ FIJO en inglés
                        )
                    else:
                        print(f"### [DB WARNING] db_manager no válido para OCR")
                        prediction = classifier.predict_and_save(
                            image=image,
                            id_reward_capture=reward_capture_ids[0],
                            db_manager=db_manager,  # Sin guardar en BD
                            min_confidence=0.6,
                            use_ocr=True,
                            game_language='en'  # ✅ FIJO en inglés
                        )
                        
                    # DEBUG: Mostrar resultados OCR
                    if 'upper_text' in prediction:
                        print(f"  📝 OCR Superior: '{prediction['upper_text']}' ({prediction['upper_confidence']:.2%})")
                        print(f"  📝 OCR Inferior: '{prediction['lower_text']}' ({prediction['lower_confidence']:.2%})")
                        print(f"  📝 OCR Decisión: '{prediction['final_decision']}'")

                    print(f"  🤖 ML Prediction: {prediction['class_name']} ({prediction['confidence']:.2%})")
                    
                    ml_prediction = prediction
            except Exception as ml_error:
                print(f"  ❌ Error en predicción ML: {ml_error}")
                traceback.print_exc()
        
        # DEFINIR result (después de todo)
        result = {
            'success': len(image_paths) > 0,
            'images_saved': len(image_paths),
            'image_paths': image_paths,
            'save_path': today_dir,
            'registered_in_db': (db_manager is not None and chest_id is not None and isinstance(chest_id, int)),
            'ml_prediction': ml_prediction,
            'message': 'Captura de imagen completada'
        }
        
        return True, result
        
    except Exception as e:
        print(f"❌ Error capturando premio: {e}")
        traceback.print_exc()
        
        result = {
            'success': False,
            'error': str(e),
            'images_saved': 0,
            'image_paths': [],
            'registered_in_db': False,
            'ml_prediction': None
        }
        
        return False, result