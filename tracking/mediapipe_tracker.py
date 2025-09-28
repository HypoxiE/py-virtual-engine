import cv2
import mediapipe as mp
import numpy as np
import redis
import pickle
import time
from threading import Thread

class FaceTracker:
	def __init__(self, redis_host='localhost', redis_port=6379):
		# Инициализация MediaPipe
		self.mp_face_mesh = mp.solutions.face_mesh
		self.face_mesh = self.mp_face_mesh.FaceMesh(
			max_num_faces=1,
			refine_landmarks=True,
			min_detection_confidence=0.5,
			min_tracking_confidence=0.5
		)
		
		# Инициализация Redis с обработкой ошибок
		self.redis = None
		self.redis_connected = False
		try:
			self.redis = redis.Redis(
				host=redis_host,
				port=redis_port,
				db=0,
				socket_keepalive=True
			)
			# Проверка соединения
			self.redis.ping()
			self.redis_connected = True
			print("Успешное подключение к Redis")
		except redis.ConnectionError as e:
			print(f"Ошибка подключения к Redis: {e}")
			self.redis_connected = False
		
		self.publish_channel = 'face_data_updates'
		
		# Остальные инициализации
		self.cap = None
		self.prev_values = {}
		self.smooth_factor = 0.5
		self._init_landmark_indices()
		
		# Для мониторинга производительности
		self.fps_counter = 0
		self.last_fps_time = time.time()

	def _init_landmark_indices(self):
		"""Инициализация индексов landmarks (как в вашем оригинальном коде)"""
		self.LIPS_INNER = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308]
		self.LEFT_EYE = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
		self.RIGHT_EYE = [362, 382, 381, 380, 374, 373, 390, 249, 263, 466, 388, 387, 386, 385, 384, 398]
		self.LEFT_BROW = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46]
		self.RIGHT_BROW = [336, 296, 334, 293, 300, 276, 283, 282, 295, 285]
		self.EYEBROWS = self.LEFT_BROW + self.RIGHT_BROW
		self.FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
		self.TONGUE = [0, 17, 291, 61, 78, 308, 191, 80, 81, 82, 13, 312, 311, 310, 415, 95, 88, 178]

	def publish_face_data(self, face_data):
		"""Публикация данных в Redis"""
		if face_data and face_data.get("params"):
			try:
				# Используем pipeline для более эффективной записи
				pipe = self.redis.pipeline()
				
				# 1. Сохраняем как ключ-значение (для последнего состояния)
				pipe.set('face_data:latest', pickle.dumps(face_data["params"]))
				
				# 2. Публикуем в канал (для real-time подписчиков)
				pipe.publish(self.publish_channel, pickle.dumps(face_data["params"]))
				
				# 3. Добавляем в поток (для истории)
				pipe.xadd('face_data:stream', {
					'data': pickle.dumps(face_data["params"])
				}, maxlen=1000)  # Ограничиваем историю 1000 записями
				
				pipe.execute()
				
				# Мониторинг FPS
				self.fps_counter += 1
				if time.time() - self.last_fps_time >= 1.0:
					print(f"Tracking FPS: {self.fps_counter}")
					self.fps_counter = 0
					self.last_fps_time = time.time()
					
			except redis.exceptions.RedisError as e:
				print(f"Redis error: {e}")

	def run_tracking(self, camera_index=0, visualize=False):
		"""Основной цикл трекинга с улучшенной обработкой ошибок"""
		try:
			self.start_capture(camera_index)
			
			while True:
				ret, frame = self.cap.read()
				if not ret:
					print("Ошибка захвата кадра, попытка переподключения...")
					self.stop_capture()
					time.sleep(1)
					self.start_capture(camera_index)
					continue
				
				try:
					face_data = self.get_face_data(frame)
					if face_data["landmarks"] and self.redis_connected:
						self.publish_face_data(face_data)
						
						if visualize:
							frame = self.draw_all_landmarks_with_numbers(frame, face_data["landmarks"])
							cv2.imshow('Face Tracking', frame)
							
					if cv2.waitKey(1) & 0xFF == ord('q'):
						break
						
				except Exception as e:
					print(f"Ошибка обработки кадра: {e}")
					continue
					
		except KeyboardInterrupt:
			print("Трекинг остановлен пользователем")
		except Exception as e:
			print(f"Критическая ошибка: {e}")
		finally:
			self.stop_capture()
			cv2.destroyAllWindows()
			if self.redis:
				self.redis.close()

	def start_capture(self, camera_index=0):
		"""Начинает захват видео с камеры с обработкой ошибок"""
		max_attempts = 3
		for attempt in range(max_attempts):
			self.cap = cv2.VideoCapture(camera_index)
			if self.cap.isOpened():
				# Устанавливаем оптимальные параметры для лучшей производительности
				self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
				self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
				self.cap.set(cv2.CAP_PROP_FPS, 30)
				print(f"Камера успешно открыта (попытка {attempt + 1})")
				return
			
			print(f"Попытка {attempt + 1}: не удалось открыть камеру")
			time.sleep(1)
			if self.cap:
				self.cap.release()
		
		raise Exception(f"Не удалось открыть камеру после {max_attempts} попыток")

	def stop_capture(self):
		"""Останавливает захват видео"""
		if self.cap is not None:
			self.cap.release()
			self.cap = None

	def _smooth_value(self, key, new_value):
		"""Применяет сглаживание к значениям"""
		if key not in self.prev_values:
			self.prev_values[key] = new_value
		else:
			self.prev_values[key] = self.smooth_factor * new_value + (1 - self.smooth_factor) * self.prev_values[key]
		return self.prev_values[key]

	def _calculate_face_position(self, landmarks):
		face_points = np.array([(landmarks.landmark[i].x, 
								 landmarks.landmark[i].y, 
								 landmarks.landmark[i].z) 
								for i in self.FACE_OVAL])
		center = np.mean(face_points, axis=0)

		pos_x = self._smooth_value('pos_x', (center[0] - 0.5) * 2)
		pos_y = self._smooth_value('pos_y', (0.5 - center[1]) * 2)

		# Адаптивное определение глубины (Z)
		if not hasattr(self, 'baseline_z') or self.baseline_z is None:
			self.baseline_z = center[2]

		# Разница глубины
		delta_z = self.baseline_z - center[2]  # ближе к камере → положительное значение
		normalized_z = np.clip(delta_z * 10, -1, 1)  # 10 — масштаб, можно подстроить

		pos_z = self._smooth_value('pos_z', normalized_z)

		return pos_x, pos_y, pos_z


	def _calculate_face_rotation(self, landmarks):
		"""Вычисляет углы поворота головы"""
		# Нос и подбородок для вертикального угла
		nose_tip = landmarks.landmark[4]
		chin = landmarks.landmark[152]
		
		# Уши для горизонтального угла
		left_ear = landmarks.landmark[234]
		right_ear = landmarks.landmark[454]
		
		# Векторы
		vertical = np.array([chin.x - nose_tip.x, chin.y - nose_tip.y])
		horizontal = np.array([right_ear.x - left_ear.x, right_ear.y - left_ear.y])
		
		# Углы
		angle_x = np.arctan2(vertical[1], vertical[0]) - np.pi/2
		angle_y = np.arctan2(horizontal[0], horizontal[1]) - np.pi/2
		angle_z = np.arctan2(landmarks.landmark[454].y - landmarks.landmark[234].y, 
							landmarks.landmark[454].x - landmarks.landmark[234].x)
		
		# Нормализация
		angle_x = self._smooth_value('angle_x', np.clip(angle_x / (np.pi/4), -1, 1))
		angle_y = self._smooth_value('angle_y', np.clip(angle_y / (np.pi/4), -1, 1))
		angle_z = self._smooth_value('angle_z', np.clip(angle_z / (np.pi/6), -1, 1))
		
		return angle_x, angle_y, angle_z

	def _calculate_mouth_open(self, landmarks):
		"""Вычисляет степень открытия рта (0-1)"""
		upper_lip = landmarks.landmark[13].y
		lower_lip = landmarks.landmark[14].y
		mouth_open = lower_lip - upper_lip
		return self._smooth_value('mouth_open', np.clip(mouth_open * 10, 0, 1))

	def _calculate_smile(self, landmarks):
		"""Вычисляет степень улыбки (0-1)"""
		left_corner = landmarks.landmark[61].x
		right_corner = landmarks.landmark[291].x
		smile_width = right_corner - left_corner
		return self._smooth_value('smile', np.clip(smile_width * 5, 0, 1))

	def _calculate_eye_open(self, landmarks, eye_points):
		"""Альтернативный расчет с медианными точками"""
		# Выбираем верхние и нижние точки век
		upper_points = [eye_points[i] for i in [12, 13, 14]]  # Верхнее веко
		lower_points = [eye_points[i] for i in [3, 4, 5]]	 # Нижнее веко
		
		# Средние координаты
		upper_y = np.mean([landmarks.landmark[i].y for i in upper_points])
		lower_y = np.mean([landmarks.landmark[i].y for i in lower_points])
		
		# Боковые точки для нормализации
		left_x = landmarks.landmark[eye_points[0]].x
		right_x = landmarks.landmark[eye_points[8]].x
		
		eye_open = (lower_y - upper_y) / (right_x - left_x) if (right_x - left_x) != 0 else 0
		return np.clip(eye_open * 3.5, 0, 1)

	def _calculate_eye_position(self, landmarks, eye_points):
		"""Вычисляет позицию глазного яблока (X, Y)"""
		eye_center = np.mean([(landmarks.landmark[i].x, landmarks.landmark[i].y) 
						  for i in eye_points[:12]], axis=0)
		pupil = landmarks.landmark[eye_points[12]].x, landmarks.landmark[eye_points[12]].y
		
		pos_x = (pupil[0] - eye_center[0]) * 2
		pos_y = (pupil[1] - eye_center[1]) * 2
		
		return np.clip(pos_x, -1, 1), np.clip(pos_y, -1, 1)

	def _calculate_brow_position(self, landmarks, brow_points):
		"""Усовершенствованный расчет положения бровей"""
		# Выбираем ключевые точки брови (внутренняя, средняя, внешняя)
		key_points = [
			brow_points[0],  # Внутренняя часть
			brow_points[len(brow_points)//2],  # Середина
			brow_points[-1]  # Внешняя часть
		]
		
		# Получаем координаты Y
		brow_ys = [landmarks.landmark[i].y for i in key_points]
		brow_mean = np.mean(brow_ys)
		
		# Находим референсную точку под бровью (соответствующий глаз)
		if brow_points[0] in self.LEFT_BROW:
			eye_ref = landmarks.landmark[self.LEFT_EYE[0]].y
		else:
			eye_ref = landmarks.landmark[self.RIGHT_EYE[0]].y
		
		# Рассчитываем положение относительно глаза с динамической нормализацией
		brow_height = eye_ref - brow_mean
		max_height = 0.08  # Эмпирически определенный максимум
		
		# Нормализуем и применяем сглаживание
		brow_pos = np.clip(brow_height / max_height, 0, 1)
		return self._smooth_value(f'brow_{"left" if brow_points[0] in self.LEFT_BROW else "right"}', brow_pos)

	def _calculate_tongue_out(self, landmarks):
		"""Определяет, высунут ли язык"""
		tongue_tip = landmarks.landmark[0].y
		lower_lip = landmarks.landmark[14].y
		return 1.0 if tongue_tip < lower_lip else 0.0

	def get_face_data(self, frame):
		"""Получает данные о лице из кадра"""
		if frame is None:
			return None
			
		frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)  # Изменил название переменной
		results = self.face_mesh.process(frame_rgb)
		
		face_data = {
			"landmarks": None,
			"params": {}
		}
		
		if results.multi_face_landmarks:
			landmarks = results.multi_face_landmarks[0]
			face_data["landmarks"] = landmarks
			
			# Позиция и поворот
			pos_x, pos_y, pos_z = self._calculate_face_position(landmarks)
			angle_x, angle_y, angle_z = self._calculate_face_rotation(landmarks)
			
			# Основные параметры
			mouth_open = self._calculate_mouth_open(landmarks)
			smile = self._calculate_smile(landmarks)
			brow_left = self._calculate_brow_position(landmarks, self.LEFT_BROW)
			brow_right = self._calculate_brow_position(landmarks, self.RIGHT_BROW)
			
			# Глаза
			eye_left_open = self._smooth_value('eye_left_open', self._calculate_eye_open(landmarks, self.LEFT_EYE))
			eye_right_open = self._smooth_value('eye_right_open', self._calculate_eye_open(landmarks, self.RIGHT_EYE))
			eye_left_x, eye_left_y = self._calculate_eye_position(landmarks, self.LEFT_EYE)
			eye_right_x, eye_right_y = self._calculate_eye_position(landmarks, self.RIGHT_EYE)
			
			# Язык
			tongue_out = self._calculate_tongue_out(landmarks)
			
			# Заполняем параметры VTS
			face_data["params"] = {
				'FacePositionX': pos_x,
				'FacePositionY': pos_y,
				'FacePositionZ': pos_z,
				'FaceAngleX': angle_x,
				'FaceAngleY': angle_y,
				'FaceAngleZ': angle_z,
				'MouthSmile': smile,
				'MouthOpen': mouth_open,
				'Brows': (brow_left + brow_right) / 2,
				'BrowLeftY': brow_left,
				'BrowRightY': brow_right,
				'EyeOpenLeft': eye_left_open,
				'EyeOpenRight': eye_right_open,
				'EyeLeftX': eye_left_x,
				'EyeLeftY': eye_left_y,
				'EyeRightX': eye_right_x,
				'EyeRightY': eye_right_y,
				'TongueOut': tongue_out,
				'CheekPuff': 0.0,  # Пока не реализовано
				'FaceAngry': 0.0,   # Пока не реализовано
				'MousePositionX': 0.0,
				'MousePositionY': 0.0,
				'VoiceVolume': 0.0,
				'VoiceFrequency': 0.0,
				'VoiceSilence': 1.0,
				'MouthX': 0.0
			}
		
		return face_data

	def draw_all_landmarks_with_numbers(self, frame, landmarks):
		"""Рисует все точки лица с подписями их номеров, с уменьшенным размером для плотных областей"""
		h, w = frame.shape[:2]
		
		# Определяем плотные области (глаза, губы)
		dense_areas = {
			'eyes': self.LEFT_EYE + self.RIGHT_EYE,
			'lips': self.LIPS_INNER,
			'eyebrows': self.EYEBROWS
		}
		
		for idx, landmark in enumerate(landmarks.landmark):
			x = int(landmark.x * w)
			y = int(landmark.y * h)
			
			# Рисуем точку
			cv2.circle(frame, (x, y), 2, (0, 255, 0), -1)
			
			# Определяем размер текста в зависимости от области
			font_scale = 0.3  # Стандартный размер
			thickness = 1
			
			# Уменьшаем размер для плотных областей
			if idx in dense_areas['eyes']:
				font_scale = 0.2
				thickness = 1
			elif idx in dense_areas['lips']:
				font_scale = 0.25
				thickness = 1
			elif idx in dense_areas['eyebrows']:
				font_scale = 0.25
				thickness = 1
			
			# Подписываем номер точки
			cv2.putText(frame, str(idx), (x, y), 
						cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 0, 0), thickness)
		
		return frame

	def __enter__(self):
		self.start_capture()
		return self

	def __exit__(self, exc_type, exc_val, exc_tb):
		self.stop_capture()
		if exc_type is not None:
			print(f"Ошибка: {exc_val}")

import os
import sys

def enable_ansi_support():
	"""Включает поддержку ANSI escape-кодов в Windows"""
	if sys.platform == "win32":
		os.system("")  # Это магическая команда для активации ANSI в Windows 10+



if __name__ == "__main__":
	tracker = FaceTracker(redis_host='localhost', redis_port=6380)
	try:
		tracker.run_tracking(camera_index=6, visualize=False)
	except Exception as e:
		print(f"Ошибка при запуске трекера: {e}")