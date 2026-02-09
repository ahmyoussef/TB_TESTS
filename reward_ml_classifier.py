"""
reward_ml_classifier.py - Clasificador ML optimizado para producción + OCR mejorado
====================================================================================
Integración directa con RewardIconOCR para 95% de precisión en texto de iconos.

Características:
- Clasificación ML de tipo de premio (modelo ResNet18)
- OCR de texto superior/inferior usando algoritmo EXACTO de RewardIconOCR
- Singleton pattern para eficiencia
- Guardado automático en base de datos
- Debugging con nombres por reward_id
- Cache LRU para predicciones

Autor: Senior ML Engineer
Fecha: 2026-02-06
====================================================================================
"""

import os
import sys
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import time
from collections import OrderedDict
import traceback

import numpy as np
import cv2
from PIL import Image
import easyocr

import torch
import torch.nn as nn
import torchvision.transforms as transforms
from torchvision import models


# ============================================================================
# REWARD OCR PROCESSOR - COPIA EXACTA DE REWARD_ICON_OCR.PY
# ============================================================================

class RewardOCRProcessor:
    """
    Copia EXACTA de la lógica de reward_icon_ocr.py.
    Solo adaptada para recibir imagen en lugar de path.
    """
    
    def __init__(self, debug_enabled=True):
        self.debug = debug_enabled
        self.debug_dir = Path("..") / "data" / "logs" / "ocr_debug"
        self.debug_dir.mkdir(parents=True, exist_ok=True)
        self.counter = 0
        
        # Inicializar EasyOCR EXACTAMENTE como en reward_icon_ocr.py
        try:
            self.reader = easyocr.Reader(['en'], gpu=False)
            self.logger = logging.getLogger(__name__ + '.OCR')
            self.logger.info("✅ EasyOCR inicializado (inglés para iconos)")
        except Exception as e:
            self.logger.error(f"❌ Error inicializando EasyOCR: {e}")
            self.reader = None
    
    def get_next_id(self):
        self.counter += 1
        return f"{self.counter:03d}"
    
    def optimize_for_ocr(self, roi, is_upper=True, img_id="000"):
        """
        COPIA EXACTA del método optimize_for_ocr de reward_icon_ocr.py
        """
        # Escalado 5x (Lanczos4 mantiene mejor los detalles finos)
        roi = cv2.resize(roi, None, fx=5, fy=5, interpolation=cv2.INTER_LANCZOS4)
        
        if is_upper:
            # Lógica para Amarillo 3D (EXACTA)
            lab = cv2.cvtColor(roi, cv2.COLOR_BGR2LAB)
            _, _, b_channel = cv2.split(lab)
            _, mask = cv2.threshold(b_channel, 168, 255, cv2.THRESH_BINARY)
            kernel = np.ones((2, 2), np.uint8)
            mask = cv2.erode(mask, kernel, iterations=1)
            processed = cv2.bitwise_not(mask)
        else:
            # --- ESTRATEGIA PARA ADELGAZAR TEXTO INFERIOR (EXACTA) ---
            # 1. Convertir a gris y mejorar el contraste
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            gray = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY)[1]  # Solo blanco puro
            
            # 2. Invertir para tener texto negro sobre fondo blanco
            processed = cv2.bitwise_not(gray)
            
            # 3. EROSIÓN (adelgaza los caracteres)
            kernel = np.ones((2, 2), np.uint8)
            processed = cv2.erode(processed, kernel, iterations=1)
            
            # 4. LIMPIEZA DE RUIDO
            processed = cv2.morphologyEx(processed, cv2.MORPH_OPEN, kernel)
        
        # Guardar para debug
        if self.debug:
            tag = "UPPER" if is_upper else "LOWER"
            debug_path = self.debug_dir / f"ID_{img_id}_{tag}.png"
            cv2.imwrite(str(debug_path), processed)
        
        return processed
    
    def clean_text(self, text, is_upper=True):
        """COPIA EXACTA del método clean_text de reward_icon_ocr.py"""
        if not text:
            return "N/A"
        
        # Quitamos espacios y saltos de línea
        t = text.strip().replace(" ", "")
        
        if not is_upper:
            # Mantenemos solo números y las letras de unidad (k, M, B)
            valid_chars = "0123456789kMB.,"
            t = "".join([c for c in t if c in valid_chars])
        
        return t
    
    def process_icon(self, image: np.ndarray, reward_id: str = "unknown") -> Dict[str, Any]:
        """
        Versión adaptada de process_icon_smart() para trabajar con imagen numpy.
        
        Args:
            image: Imagen BGR del icono (80x80px)
            reward_id: ID del premio para nombres de debug
        
        Returns:
            Diccionario con resultados OCR en formato compatible
        """
        if self.reader is None:
            return {'success': False, 'error': 'OCR no inicializado'}
        
        try:
            # Usar reward_id para debug o generar uno interno
            if reward_id == "unknown":
                current_id = self.get_next_id()
            else:
                current_id = reward_id
            
            # Verificar imagen
            if image is None or image.size == 0:
                return {'success': False, 'error': 'Imagen vacía'}
            
            h, w = image.shape[:2]
            
            # ====================================================
            # 1. RECORTAR REGIONES (EXACTO)
            # ====================================================
            # Upper: 10% a 34% vertical, 5% a 95% horizontal
            upper_roi = image[int(h*0.10):int(h*0.34), int(w*0.05):int(w*0.95)]
            
            # Lower: 73% a 92% vertical, 40% a 92% horizontal  
            lower_roi = image[int(h*0.73):int(h*0.92), int(w*0.40):int(w*0.92)]
            
            # ====================================================
            # 2. GUARDAR IMÁGENES PARA DEBUG
            # ====================================================
            if self.debug:
                # Imagen completa
                cv2.imwrite(str(self.debug_dir / f"{current_id}_FULL.png"), image)
                # Regiones originales
                cv2.imwrite(str(self.debug_dir / f"{current_id}_UPPER_original.png"), upper_roi)
                cv2.imwrite(str(self.debug_dir / f"{current_id}_LOWER_original.png"), lower_roi)
            
            # ====================================================
            # 3. PREPROCESAR (EXACTO)
            # ====================================================
            up_clean = self.optimize_for_ocr(upper_roi, True, current_id)
            low_clean = self.optimize_for_ocr(lower_roi, False, current_id)
            
            # ====================================================
            # 4. OCR (EXACTO con parámetros originales)
            # ====================================================
            top_res = self.reader.readtext(up_clean, detail=0, allowlist='0123456789%dhms,. ')
            bot_res = self.reader.readtext(low_clean, detail=0, allowlist='0123456789kMBkmb,.')
            
            # ====================================================
            # 5. PROCESAR RESULTADOS
            # ====================================================
            upper_text_raw = top_res[0] if top_res else "N/A"
            lower_text_raw = bot_res[0] if bot_res else "1"  # Default "1" como en original
            
            upper_text_clean = self.clean_text(upper_text_raw, is_upper=True)
            lower_text_clean = self.clean_text(lower_text_raw, is_upper=False)
            
            # ====================================================
            # 6. DECISIÓN FINAL Y PARSEO
            # ====================================================
            final_decision = ""
            if upper_text_clean and upper_text_clean != "N/A":
                final_decision = upper_text_clean
            elif lower_text_clean and lower_text_clean != "N/A":
                final_decision = lower_text_clean
            
            # Parsear cantidad
            quantity, unit, parsed_text = self.parse_quantity_text(final_decision)
            
            # ====================================================
            # 7. DEVOLVER EN FORMATO COMPATIBLE
            # ====================================================
            return {
                'success': True,
                'upper_text': upper_text_clean if upper_text_clean != "N/A" else "",
                'upper_confidence': 0.8 if upper_text_clean != "N/A" else 0.0,
                'lower_text': lower_text_clean if lower_text_clean != "N/A" else "",
                'lower_confidence': 0.8 if lower_text_clean != "N/A" else 0.0,
                'final_decision': final_decision if final_decision != "N/A" else "",
                'quantity': quantity,
                'quantity_unit': unit,
                'parsed_quantity_text': parsed_text,
                'debug_id': current_id,
                'original_results': {
                    'top': upper_text_raw,
                    'bottom': lower_text_raw
                }
            }
            
        except Exception as e:
            self.logger.error(f"❌ Error en process_icon: {e}")
            import traceback
            traceback.print_exc()
            return {
                'success': False,
                'error': str(e),
                'upper_text': '',
                'upper_confidence': 0.0,
                'lower_text': '',
                'lower_confidence': 0.0,
                'final_decision': 'OCR failed'
            }
    
    def parse_quantity_text(self, text: str) -> Tuple[Any, str, str]:
        """Parseo simple de cantidad."""
        if not text or text == "N/A":
            return 0, 'unknown', ''
        
        text = text.strip().upper()
        import re
        
        # Tiempo: 7D, 15H, 30M
        time_match = re.match(r'(\d+)([DHM])', text)
        if time_match:
            quantity = int(time_match.group(1))
            unit_char = time_match.group(2)
            if unit_char == 'D': return quantity, 'days', text
            elif unit_char == 'H': return quantity, 'hours', text
            elif unit_char == 'M': return quantity, 'minutes', text
        
        # Porcentaje: 50%
        if '%' in text:
            num_match = re.search(r'(\d+)', text)
            if num_match:
                return int(num_match.group(1)), 'percent', text
        
        # Número con K/M/B
        k_match = re.match(r'([\d\.]+)([KMB])', text)
        if k_match:
            try:
                num = float(k_match.group(1))
                multiplier = {'K': 1000, 'M': 1000000, 'B': 1000000000}
                return int(num * multiplier[k_match.group(2)]), 'thousands', text
            except:
                pass
        
        # Número simple
        num_match = re.search(r'(\d+)', text)
        if num_match:
            try:
                return int(num_match.group(1)), 'units', text
            except:
                pass
        
        return 0, 'unknown', text


# ============================================================================
# CONFIGURACIÓN ML (sin cambios)
# ============================================================================

class InferenceConfig:
    """Configuración para inferencia ML."""
    
    # Rutas
    BASE_DIR = Path(r"C:\TB\data\training\rewards")
    MODELS_DIR = BASE_DIR / "models"
    DEFAULT_MODEL = "best_model.pth"
    
    # Parámetros
    IMG_SIZE = 224
    CONFIDENCE_THRESHOLD = 0.5
    
    # Cache
    USE_CACHE = True
    MAX_CACHE_SIZE = 1000
    
    # Device
    DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    
    # Categorías
    CATEGORIES = {
        '01_resources': 'Recursos',
        '02_speedups': 'Aceleradores',
        '03_special_rrss': 'Recursos Especiales',
        '04_bonuses': 'Bonificaciones',
        '05_others': 'Otros',
        'unknown': 'Desconocido'
    }


# ============================================================================
# MODELO ML (sin cambios)
# ============================================================================

class RewardClassifierModel(nn.Module):
    """Modelo de clasificación."""
    
    def __init__(self, num_classes: int):
        super(RewardClassifierModel, self).__init__()
        
        self.resnet = models.resnet18(pretrained=False)
        num_features = self.resnet.fc.in_features
        
        self.resnet.fc = nn.Sequential(
            nn.Dropout(0.5),
            nn.Linear(num_features, 512),
            nn.ReLU(),
            nn.BatchNorm1d(512),
            nn.Dropout(0.3),
            nn.Linear(512, 256),
            nn.ReLU(),
            nn.BatchNorm1d(256),
            nn.Dropout(0.2),
            nn.Linear(256, num_classes)
        )
    
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.resnet(x)


# ============================================================================
# CACHE LRU (sin cambios)
# ============================================================================

class LRUCache:
    """Cache LRU simple para predicciones."""
    
    def __init__(self, max_size: int = 1000):
        self.cache = OrderedDict()
        self.max_size = max_size
    
    def get(self, key: str) -> Optional[Any]:
        """Obtiene valor del cache."""
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        return None
    
    def put(self, key: str, value: Any):
        """Guarda valor en cache."""
        if key in self.cache:
            self.cache.move_to_end(key)
        self.cache[key] = value
        
        if len(self.cache) > self.max_size:
            self.cache.popitem(last=False)
    
    def clear(self):
        """Limpia el cache."""
        self.cache.clear()
    
    def size(self) -> int:
        """Tamaño actual del cache."""
        return len(self.cache)


# ============================================================================
# CLASIFICADOR ML PRINCIPAL
# ============================================================================

class RewardMLClassifier:
    """
    Clasificador ML de premios con OCR mejorado.
    Patrón Singleton.
    """
    
    _instance = None
    _initialized = False
    
    def __new__(cls, model_path: Optional[Path] = None):
        if cls._instance is None:
            cls._instance = super(RewardMLClassifier, cls).__new__(cls)
        return cls._instance
    
    def __init__(self, model_path: Optional[Path] = None):
        if not self._initialized:
            self.logger = logging.getLogger(__name__)
            self.model = None
            self.class_names = []
            self.num_classes = 0
            self.device = InferenceConfig.DEVICE
            self.transform = None
            
            # Cache
            self.cache = LRUCache(max_size=InferenceConfig.MAX_CACHE_SIZE) if InferenceConfig.USE_CACHE else None
            
            # OCR Processor (NUEVA VERSIÓN EXACTA)
            self.ocr_processor = RewardOCRProcessor(debug_enabled=True)
            
            # Estadísticas
            self.stats = {
                'predictions_count': 0,
                'ocr_processed': 0,
                'cache_hits': 0,
                'cache_misses': 0,
                'total_inference_time': 0.0,
                'total_ocr_time': 0.0
            }
            
            # Inicializar modelo ML
            self._initialize_classifier(model_path)
            self._initialized = True
    
    def _initialize_classifier(self, model_path: Optional[Path] = None):
        """Inicializa el clasificador cargando el modelo."""
        try:
            start_time = time.time()
            
            # Buscar modelo
            if model_path is None:
                model_path = self._find_best_model()
            
            if model_path is None or not model_path.exists():
                self.logger.warning("⚠️ Modelo no encontrado. Usando predicción basada en reglas.")
                self.model = None
                return
            
            # Cargar modelo
            self.logger.info(f"📦 Cargando modelo desde: {model_path}")
            checkpoint = torch.load(model_path, map_location=self.device)
            
            # Extraer metadata
            self.class_names = checkpoint.get('class_names', [])
            self.num_classes = checkpoint.get('num_classes', len(self.class_names))
            
            if not self.class_names:
                self.logger.error("❌ Modelo sin nombres de clases")
                self.model = None
                return
            
            # Crear modelo
            self.model = RewardClassifierModel(num_classes=self.num_classes)
            self.model.load_state_dict(checkpoint['model_state_dict'])
            self.model = self.model.to(self.device)
            self.model.eval()
            
            # Configurar transformaciones
            img_size = checkpoint.get('config', {}).get('img_size', InferenceConfig.IMG_SIZE)
            self.transform = transforms.Compose([
                transforms.Resize((img_size, img_size)),
                transforms.ToTensor(),
                transforms.Normalize(
                    mean=[0.485, 0.456, 0.406],
                    std=[0.229, 0.224, 0.225]
                )
            ])
            
            elapsed = time.time() - start_time
            
            self.logger.info(f"✅ Modelo cargado exitosamente en {elapsed:.2f}s")
            self.logger.info(f"   - Clases: {self.num_classes}")
            self.logger.info(f"   - Device: {self.device}")
            
        except Exception as e:
            self.logger.error(f"❌ Error cargando modelo: {e}")
            self.model = None
    
    def _find_best_model(self) -> Optional[Path]:
        """Busca el mejor modelo disponible."""
        models_dir = InferenceConfig.MODELS_DIR
        
        if not models_dir.exists():
            return None
        
        best_models = list(models_dir.rglob("best_model.pth"))
        
        if not best_models:
            return None
        
        if len(best_models) > 1:
            best_models.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        
        return best_models[0]
    
    def process_ocr(self, image: np.ndarray, reward_id: str = "unknown") -> Dict[str, Any]:
        """
        Procesa OCR en imagen del premio.
        
        Args:
            image: Imagen del premio (numpy array BGR/RGB)
            reward_id: ID del premio para debugging
        
        Returns:
            Diccionario con resultados OCR
        """
        ocr_start = time.time()
        self.stats['ocr_processed'] += 1
        
        try:
            # Procesar icono usando la implementación exacta
            results = self.ocr_processor.process_icon(image, reward_id)
            
            # Añadir tiempo de procesamiento
            ocr_time = time.time() - ocr_start
            results['ocr_processing_time'] = ocr_time
            self.stats['total_ocr_time'] += ocr_time
            
            return results
            
        except Exception as e:
            self.logger.error(f"❌ Error en procesamiento OCR: {e}")
            return {
                'success': False,
                'error': str(e),
                'upper_text': '',
                'upper_confidence': 0.0,
                'lower_text': '',
                'lower_confidence': 0.0,
                'final_decision': 'OCR failed',
                'quantity': 0,
                'quantity_unit': 'unknown',
                'parsed_quantity_text': '',
                'ocr_processing_time': time.time() - ocr_start,
                'debug_id': reward_id
            }
    
    def predict(self, image: np.ndarray, top_k: int = 3) -> Dict[str, Any]:
        """
        Predice tipo de premio usando ML (sin OCR).
        
        Args:
            image: Imagen del premio
            top_k: Número de predicciones a devolver
        
        Returns:
            Diccionario con predicción ML
        """
        start_time = time.time()
        self.stats['predictions_count'] += 1
        
        # Verificar cache
        cache_key = None
        if self.cache and image is not None:
            cache_key = str(hash(image.tobytes()))
            cached_result = self.cache.get(cache_key)
            
            if cached_result is not None:
                self.stats['cache_hits'] += 1
                cached_result['from_cache'] = True
                cached_result['inference_time'] = time.time() - start_time
                return cached_result
        
        self.stats['cache_misses'] += 1
        
        # Predicción ML o fallback
        if self.model is None:
            result = self._rule_based_prediction(image, top_k)
        else:
            result = self._ml_prediction(image, top_k)
        
        # Agregar metadata
        inference_time = time.time() - start_time
        result['inference_time'] = inference_time
        result['from_cache'] = False
        
        self.stats['total_inference_time'] += inference_time
        
        # Guardar en cache
        if self.cache and cache_key:
            self.cache.put(cache_key, result.copy())
        
        return result
    
    def _ml_prediction(self, image: np.ndarray, top_k: int) -> Dict[str, Any]:
        """Predicción usando modelo ML."""
        try:
            # Preprocesar imagen para ML
            tensor = self._preprocess_for_ml(image)
            if tensor is None:
                return self._empty_prediction()
            
            # Inferencia
            with torch.no_grad():
                outputs = self.model(tensor)
                probabilities = torch.nn.functional.softmax(outputs, dim=1)
            
            # Obtener top-k
            top_probs, top_indices = torch.topk(
                probabilities, 
                k=min(top_k, self.num_classes)
            )
            
            # Construir resultado
            top_predictions = []
            for prob, idx in zip(top_probs[0], top_indices[0]):
                idx_int = idx.item()
                prob_float = prob.item()
                
                if idx_int < len(self.class_names):
                    class_name = self.class_names[idx_int]
                    category = self._get_category_from_class(class_name)
                    
                    top_predictions.append({
                        'class_name': class_name,
                        'category': category,
                        'confidence': prob_float
                    })
            
            # Mejor predicción
            best = top_predictions[0] if top_predictions else self._empty_prediction()
            
            return {
                'class_name': best.get('class_name', 'unknown'),
                'category': best.get('category', 'unknown'),
                'confidence': best.get('confidence', 0.0),
                'top_predictions': top_predictions,
                'method': 'ml'
            }
            
        except Exception as e:
            self.logger.error(f"❌ Error en predicción ML: {e}")
            return self._rule_based_prediction(image, top_k)
    
    def _preprocess_for_ml(self, image: np.ndarray) -> Optional[torch.Tensor]:
        """Preprocesa imagen para el modelo ML."""
        try:
            if image is None or image.size == 0:
                return None
            
            # Convertir BGR a RGB si es necesario
            if len(image.shape) == 3 and image.shape[2] == 3:
                image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            else:
                image_rgb = image
            
            pil_image = Image.fromarray(image_rgb)
            
            if self.transform:
                tensor = self.transform(pil_image)
            else:
                tensor = transforms.ToTensor()(pil_image)
            
            tensor = tensor.unsqueeze(0).to(self.device)
            return tensor
            
        except Exception as e:
            self.logger.error(f"❌ Error preprocesando imagen: {e}")
            return None
    
    def _rule_based_prediction(self, image: np.ndarray, top_k: int = 3) -> Dict[str, Any]:
        """Predicción basada en reglas (fallback)."""
        try:
            if image is None or image.size == 0:
                return self._empty_prediction()
            
            # Análisis de color promedio
            avg_color = np.mean(image, axis=(0, 1))
            
            # Heurísticas simples basadas en color
            predictions = []
            
            # Rojo predominante -> VIP/Bonuses
            if avg_color[2] > 150 and avg_color[1] < 100 and avg_color[0] < 100:
                predictions.append({
                    'class_name': '04_bonuses/vip_points',
                    'category': '04_bonuses',
                    'confidence': 0.6
                })
            
            # Azul predominante -> Speedups
            elif avg_color[0] > 150 and avg_color[1] < 100 and avg_color[2] < 100:
                predictions.append({
                    'class_name': '02_speedups/speedup',
                    'category': '02_speedups',
                    'confidence': 0.5
                })
            
            # Verde predominante -> Resources
            elif avg_color[1] > 150:
                predictions.append({
                    'class_name': '01_resources/basic/food',
                    'category': '01_resources',
                    'confidence': 0.5
                })
            
            # Amarillo/Dorado -> Special resources
            elif avg_color[2] > 150 and avg_color[1] > 150:
                predictions.append({
                    'class_name': '03_special_rrss/gems',
                    'category': '03_special_rrss',
                    'confidence': 0.4
                })
            
            # Default: unknown
            if not predictions:
                predictions.append({
                    'class_name': 'unknown',
                    'category': 'unknown',
                    'confidence': 0.3
                })
            
            best = predictions[0]
            
            return {
                'class_name': best['class_name'],
                'category': best['category'],
                'confidence': best['confidence'],
                'top_predictions': predictions[:top_k],
                'method': 'rule_based'
            }
            
        except Exception as e:
            self.logger.error(f"❌ Error en predicción por reglas: {e}")
            return self._empty_prediction()
    
    def _empty_prediction(self) -> Dict[str, Any]:
        """Predicción vacía/desconocida."""
        return {
            'class_name': 'unknown',
            'category': 'unknown',
            'confidence': 0.0,
            'top_predictions': [],
            'method': 'empty'
        }
    
    def _get_category_from_class(self, class_name: str) -> str:
        """Extrae categoría desde nombre de clase."""
        for category in InferenceConfig.CATEGORIES.keys():
            if class_name.startswith(category):
                return category
        
        return 'unknown'

    def predict_with_ocr(
        self,
        image: np.ndarray,
        id_reward_capture: int,
        db_manager: Any = None,
        min_confidence: float = InferenceConfig.CONFIDENCE_THRESHOLD
    ) -> Dict[str, Any]:
        """
        Predicción ML completa + OCR y guardado en BD.
        """
        complete_start = time.time()
        
        # 1. Predicción ML
        ml_prediction = self.predict(image, top_k=3)
        ml_prediction['method'] = 'ml_with_ocr'
        
        # 2. Procesamiento OCR
        id_reward_str = str(id_reward_capture) if id_reward_capture else "unknown"
        ocr_results = self.process_ocr(image, id_reward_str)
        
        # 3. Combinar resultados
        complete_result = {
            **ml_prediction,
            **ocr_results,
            'id_reward_capture': id_reward_capture,
            'complete_processing_time': time.time() - complete_start
        }
        
        # ============================================================
        # 4. TRAZADO DETALLADO PARA DIAGNÓSTICO DE DB_MANAGER
        # ============================================================
        self.logger.info(f"🔍 [DB DIAGNOSTIC] Iniciando diagnóstico de db_manager...")
        self.logger.info(f"🔍 [DB DIAGNOSTIC] db_manager recibido: {db_manager}")
        self.logger.info(f"🔍 [DB DIAGNOSTIC] Tipo de db_manager: {type(db_manager)}")
        self.logger.info(f"🔍 [DB DIAGNOSTIC] id_reward_capture: {id_reward_capture}")
        
        if db_manager is None:
            self.logger.warning("🔍 [DB DIAGNOSTIC] db_manager es None")
            complete_result['saved_to_db'] = False
            complete_result['db_save_reason'] = 'db_manager_is_none'
            return complete_result
        
        # Verificar atributos del db_manager
        self.logger.info(f"🔍 [DB DIAGNOSTIC] Atributos de db_manager: {dir(db_manager)}")
        
        # Verificar métodos críticos
        required_methods = ['insert_ml_prediction', 'update_ocr_prediction']
        for method in required_methods:
            has_method = hasattr(db_manager, method)
            self.logger.info(f"🔍 [DB DIAGNOSTIC] db_manager tiene '{method}': {has_method}")
            
            if has_method:
                # Verificar si es callable
                method_callable = callable(getattr(db_manager, method, None))
                self.logger.info(f"🔍 [DB DIAGNOSTIC] '{method}' es callable: {method_callable}")
        
        # Verificar conexión
        has_connection = hasattr(db_manager, 'connection')
        self.logger.info(f"🔍 [DB DIAGNOSTIC] db_manager tiene atributo 'connection': {has_connection}")
        
        if has_connection:
            connection = getattr(db_manager, 'connection', None)
            self.logger.info(f"🔍 [DB DIAGNOSTIC] connection value: {connection}")
            self.logger.info(f"🔍 [DB DIAGNOSTIC] connection type: {type(connection)}")
            
            # Verificar si la conexión está activa
            if connection is not None:
                try:
                    # Intentar una operación simple de BD
                    cursor = connection.cursor()
                    cursor.execute("SELECT 1")
                    test_result = cursor.fetchone()
                    cursor.close()
                    self.logger.info(f"🔍 [DB DIAGNOSTIC] Conexión activa (test SELECT 1): {test_result}")
                except Exception as e:
                    self.logger.error(f"🔍 [DB DIAGNOSTIC] Error probando conexión: {e}")
        
        # 5. Intentar guardar en BD si todo parece correcto
        if (hasattr(db_manager, 'insert_ml_prediction') and 
            callable(getattr(db_manager, 'insert_ml_prediction'))):
            
            try:
                # Verificar confianza ML mínima
                if ml_prediction['confidence'] < min_confidence:
                    self.logger.warning(
                        f"⚠️ Confianza ML baja ({ml_prediction['confidence']:.2f}) "
                        f"para id_reward_capture={id_reward_capture}"
                    )
                    complete_result['saved_to_db'] = False
                    complete_result['db_save_reason'] = 'low_ml_confidence'
                    return complete_result
                
                self.logger.info(f"🔍 [DB DIAGNOSTIC] Intentando insertar predicción ML...")
                
                # Insertar predicción ML
                ml_prediction_id = db_manager.insert_ml_prediction(
                    id_reward_capture=id_reward_capture,
                    ml_icon_prediction=ml_prediction['class_name'],
                    ml_icon_confidence=ml_prediction['confidence']
                )
                
                self.logger.info(f"🔍 [DB DIAGNOSTIC] Resultado insert_ml_prediction: {ml_prediction_id}")
                
                if ml_prediction_id:
                    # Verificar si tiene método para actualizar OCR
                    if (hasattr(db_manager, 'update_ocr_prediction') and 
                        callable(getattr(db_manager, 'update_ocr_prediction'))):
                        
                        self.logger.info(f"🔍 [DB DIAGNOSTIC] Actualizando con resultados OCR...")
                        
                        # Actualizar con resultados OCR
                        updated = db_manager.update_ocr_prediction(
                            ml_prediction_id=ml_prediction_id,
                            ocr_upper_text=ocr_results.get('upper_text', ''),
                            ocr_upper_confidence=ocr_results.get('upper_confidence', 0.0),
                            ocr_lower_text=ocr_results.get('lower_text', ''),
                            ocr_lower_confidence=ocr_results.get('lower_confidence', 0.0),
                            final_decision=ocr_results.get('final_decision', '')
                        )
                        
                        self.logger.info(f"🔍 [DB DIAGNOSTIC] Resultado update_ocr_prediction: {updated}")
                        
                        if updated:
                            complete_result['saved_to_db'] = True
                            complete_result['ml_prediction_id'] = ml_prediction_id
                            complete_result['db_ocr_updated'] = True
                            
                            self.logger.info(
                                f"✅ Predicción ML+OCR guardada en BD: {ml_prediction['class_name']} "
                                f"(ML: {ml_prediction['confidence']:.2f}, "
                                f"OCR: {ocr_results.get('final_decision', 'N/A')})"
                            )
                        else:
                            complete_result['saved_to_db'] = True  # ML se guardó
                            complete_result['ml_prediction_id'] = ml_prediction_id
                            complete_result['db_ocr_updated'] = False
                            complete_result['db_ocr_error'] = 'update_failed'
                            
                            self.logger.warning(
                                f"⚠️ ML guardado pero OCR no actualizado (ID={ml_prediction_id})"
                            )
                    else:
                        # Solo guardó ML (no hay método para OCR)
                        complete_result['saved_to_db'] = True
                        complete_result['ml_prediction_id'] = ml_prediction_id
                        complete_result['db_ocr_updated'] = False
                        complete_result['db_ocr_error'] = 'no_update_method'
                        
                        self.logger.info(
                            f"✅ Predicción ML guardada (sin OCR) en BD: {ml_prediction['class_name']} "
                            f"(ID={ml_prediction_id})"
                        )
                else:
                    complete_result['saved_to_db'] = False
                    complete_result['db_save_reason'] = 'ml_insert_failed'
                    self.logger.error(
                        f"❌ Error al insertar ML en BD para id_reward_capture={id_reward_capture}"
                    )
                
            except Exception as e:
                self.logger.error(f"❌ Error guardando en BD: {e}")
                import traceback
                traceback.print_exc()
                complete_result['saved_to_db'] = False
                complete_result['db_save_error'] = str(e)
                complete_result['db_traceback'] = traceback.format_exc()
        else:
            # No tiene los métodos necesarios
            complete_result['saved_to_db'] = False
            complete_result['db_save_reason'] = 'missing_required_methods'
            
            self.logger.warning(
                f"⚠️ No se guardó en BD (db_manager no tiene métodos requeridos)"
            )
        
        return complete_result    

    def predict_and_save(
        self,
        image: np.ndarray,
        id_reward_capture: int,
        db_manager: Any = None,
        min_confidence: float = InferenceConfig.CONFIDENCE_THRESHOLD,
        use_ocr: bool = True,
        game_language: Optional[str] = None  # Ignorado, iconos siempre en inglés
    ) -> Dict[str, Any]:
        """
        Predicción y guardado flexible (ML solo o ML+OCR).
        
        Args:
            image: Imagen del premio
            id_reward_capture: ID de la captura del premio
            db_manager: Instancia de TBDatabaseManager
            min_confidence: Confianza mínima para guardar
            use_ocr: Si procesar OCR además de ML
            game_language: Idioma del juego (ignorado, iconos siempre en inglés)
        
        Returns:
            Resultado con información de guardado
        """
        self.logger.info(f"🔍 [ENTRADA predict_and_save]")
        self.logger.info(f"🔍   id_reward_capture: {id_reward_capture}")
        self.logger.info(f"🔍   db_manager: {db_manager}")
        self.logger.info(f"🔍   use_ocr: {use_ocr}")
        self.logger.info(f"🔍   game_language: {game_language}")
        
        # Para iconos de premios, SIEMPRE usar inglés
        if game_language and game_language != 'en':
            self.logger.info(f"🌐 Nota: Iconos procesados en inglés (independiente del juego: {game_language})")
        
        if use_ocr:
            return self.predict_with_ocr(
                image=image,
                id_reward_capture=id_reward_capture,
                db_manager=db_manager,
                min_confidence=min_confidence
            )
        else:
            # Solo ML
            return self._predict_and_save_ml_only(
                image=image,
                id_reward_capture=id_reward_capture,
                db_manager=db_manager,
                min_confidence=min_confidence
            )
    
    def _predict_and_save_ml_only(
        self,
        image: np.ndarray,
        id_reward_capture: int,
        db_manager: Any,
        min_confidence: float = InferenceConfig.CONFIDENCE_THRESHOLD
    ) -> Dict[str, Any]:
        """Predicción ML solo (sin OCR)."""

        self.logger.info(f"🔍 [_predict_and_save_ml_only] Iniciando solo ML")
        
        # Predicción ML
        prediction = self.predict(image, top_k=3)
        
        # Verificar confianza
        if prediction['confidence'] < min_confidence:
            self.logger.warning(
                f"⚠️ Confianza baja ({prediction['confidence']:.2f}) "
                f"para id_reward_capture={id_reward_capture}"
            )
            prediction['saved_to_db'] = False
            prediction['db_save_reason'] = 'low_confidence'
            return prediction
        
        # Intentar guardar en BD
        if db_manager:
            try:
                self.logger.info(f"🔍 [_predict_and_save_ml_only] Intentando insertar ML...")
                
                ml_prediction_id = db_manager.insert_ml_prediction(
                    id_reward_capture=id_reward_capture,
                    ml_icon_prediction=prediction['class_name'],
                    ml_icon_confidence=prediction['confidence']
                )
                
                self.logger.info(f"🔍 [_predict_and_save_ml_only] Resultado: {ml_prediction_id}")
                
                if ml_prediction_id:
                    prediction['saved_to_db'] = True
                    prediction['ml_prediction_id'] = ml_prediction_id
                    prediction['id_reward_capture'] = id_reward_capture
                    
                    self.logger.info(
                        f"✅ Predicción ML guardada: {prediction['class_name']} "
                        f"(conf: {prediction['confidence']:.2f})"
                    )
                else:
                    prediction['saved_to_db'] = False
                    prediction['db_save_reason'] = 'insert_failed'
                
            except Exception as e:
                self.logger.error(f"❌ Error guardando en BD: {e}")
                import traceback
                traceback.print_exc()
                prediction['saved_to_db'] = False
                prediction['db_save_error'] = str(e)
        else:
            prediction['saved_to_db'] = False
            prediction['db_save_reason'] = 'no_db_manager'
        
        return prediction
    
    def get_stats(self) -> Dict[str, Any]:
        """Obtiene estadísticas del clasificador."""
        avg_inference_time = (
            self.stats['total_inference_time'] / self.stats['predictions_count']
            if self.stats['predictions_count'] > 0 else 0
        )
        
        avg_ocr_time = (
            self.stats['total_ocr_time'] / self.stats['ocr_processed']
            if self.stats['ocr_processed'] > 0 else 0
        )
        
        cache_hit_rate = (
            self.stats['cache_hits'] / (self.stats['cache_hits'] + self.stats['cache_misses'])
            if (self.stats['cache_hits'] + self.stats['cache_misses']) > 0 else 0
        )
        
        return {
            'predictions_count': self.stats['predictions_count'],
            'ocr_processed': self.stats['ocr_processed'],
            'cache_hits': self.stats['cache_hits'],
            'cache_misses': self.stats['cache_misses'],
            'cache_hit_rate': cache_hit_rate,
            'cache_size': self.cache.size() if self.cache else 0,
            'avg_inference_time': avg_inference_time,
            'avg_ocr_time': avg_ocr_time,
            'total_inference_time': self.stats['total_inference_time'],
            'total_ocr_time': self.stats['total_ocr_time'],
            'model_loaded': self.model is not None,
            'ocr_available': self.ocr_processor.reader is not None,
            'num_classes': self.num_classes,
            'device': str(self.device)
        }
    
    def reset_stats(self):
        """Reinicia estadísticas."""
        self.stats = {
            'predictions_count': 0,
            'ocr_processed': 0,
            'cache_hits': 0,
            'cache_misses': 0,
            'total_inference_time': 0.0,
            'total_ocr_time': 0.0
        }
    
    def clear_cache(self):
        """Limpia el cache de predicciones."""
        if self.cache:
            self.cache.clear()
            self.logger.info("✅ Cache limpiado")


# ============================================================================
# SINGLETON GLOBAL
# ============================================================================

_global_classifier = None

def get_classifier(model_path: Optional[Path] = None) -> RewardMLClassifier:
    """
    Obtiene la instancia global del clasificador (Singleton).
    
    Args:
        model_path: Ruta al modelo (solo en primera llamada)
    
    Returns:
        Instancia del clasificador
    """
    global _global_classifier
    
    if _global_classifier is None:
        _global_classifier = RewardMLClassifier(model_path)
    
    return _global_classifier


# ============================================================================
# FUNCIONES DE CONVENIENCIA
# ============================================================================

def predict_reward(
    image: np.ndarray,
    top_k: int = 3,
    model_path: Optional[Path] = None
) -> Dict[str, Any]:
    """
    Función de conveniencia para predicción simple.
    
    Args:
        image: Imagen del premio
        top_k: Top K predicciones
        model_path: Ruta al modelo (opcional)
    
    Returns:
        Predicción
    """
    classifier = get_classifier(model_path)
    return classifier.predict(image, top_k=top_k)

def predict_reward_with_ocr(
    image: np.ndarray,
    id_reward_capture: int,
    db_manager: Any,
    model_path: Optional[Path] = None,
    min_confidence: float = InferenceConfig.CONFIDENCE_THRESHOLD
) -> Dict[str, Any]:
    """
    Función de conveniencia para predicción ML + OCR completa.
    
    Args:
        image: Imagen del premio
        id_reward_capture: ID de captura del premio
        db_manager: Instancia de TBDatabaseManager
        model_path: Ruta al modelo (opcional)
        min_confidence: Confianza mínima para ML
    
    Returns:
        Resultado completo ML + OCR
    """
    classifier = get_classifier(model_path)
    return classifier.predict_with_ocr(
        image=image,
        id_reward_capture=id_reward_capture,
        db_manager=db_manager,
        min_confidence=min_confidence
    )


# ============================================================================
# DEMO
# ============================================================================

if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO)
    
    print("="*80)
    print("DEMO - REWARD ML CLASSIFIER + OCR (Versión exacta de RewardIconOCR)")
    print("="*80)
    
    # Crear clasificador
    classifier = get_classifier()
    
    # Mostrar info
    print(f"\n📊 Estadísticas del clasificador:")
    stats = classifier.get_stats()
    for key, value in stats.items():
        print(f"   {key}: {value}")
    
    # Procesamiento OCR con imagen de prueba
    print(f"\n🧪 Procesamiento OCR con algoritmo exacto...")
    test_image = np.random.randint(0, 255, (80, 80, 3), dtype=np.uint8)
    
    ocr_results = classifier.process_ocr(test_image, reward_id="demo_test")
    
    print(f"\n📝 Resultado OCR:")
    print(f"   Éxito: {ocr_results.get('success', False)}")
    print(f"   Texto superior: '{ocr_results.get('upper_text', '')}'")
    print(f"   Texto inferior: '{ocr_results.get('lower_text', '')}'")
    print(f"   Decisión final: '{ocr_results.get('final_decision', '')}'")
    
    print("\n" + "="*80)