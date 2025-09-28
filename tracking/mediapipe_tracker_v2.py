import os
os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0'
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
import cv2

import mediapipe as mp
import numpy as np
import redis
import pickle
import time
from threading import Thread
import sys
import keyboard
import json
import math
os.system('')

'''
['FacePositionX', 'FacePositionY', 'FacePositionZ', 'FaceAngleX', 'FaceAngleY', 'FaceAngleZ', 'MouthSmile', 'MouthOpen', 'Brows', 'TongueOut', 'CheekPuff',
'FaceAngry', 'BrowLeftY', 'BrowRightY', 'EyeOpenLeft', 'EyeOpenRight', 'EyeLeftX', 'EyeLeftY', 'EyeRightX', 'EyeRightY', 'MousePositionX', 'MousePositionY',
'VoiceVolume', 'VoiceFrequency', 'VoiceVolumePlusMouthOpen', 'VoiceFrequencyPlusMouthSmile', 'VoiceA', 'VoiceI', 'VoiceU', 'VoiceE', 'VoiceO', 'VoiceSilence',
'MouthX', 'HandLeftFound', 'HandRightFound', 'BothHandsFound', 'HandDistance', 'HandLeftPositionX', 'HandLeftPositionY', 'HandLeftPositionZ',
'HandRightPositionX', 'HandRightPositionY', 'HandRightPositionZ', 'HandLeftAngleX', 'HandLeftAngleZ', 'HandRightAngleX', 'HandRightAngleZ', 'HandLeftOpen',
'HandRightOpen', 'HandLeftFinger_1_Thumb', 'HandLeftFinger_2_Index', 'HandLeftFinger_3_Middle', 'HandLeftFinger_4_Ring', 'HandLeftFinger_5_Pinky',
'HandRightFinger_1_Thumb', 'HandRightFinger_2_Index', 'HandRightFinger_3_Middle', 'HandRightFinger_4_Ring', 'HandRightFinger_5_Pinky']
'''

class FaceTracker_v2:
	def __init__(self, redis_host='localhost', redis_port=6379, debug_mode=False, camera_index=0):
		self.redis = None
		self.redis_connected = False
		self.vts = None
		self.face_data = {}
		self.prev_values = {}
		self.smooth_factor = 0.5
		self.mp_face_mesh = mp.solutions.face_mesh
		self.face_mesh = self.mp_face_mesh.FaceMesh(
			static_image_mode=False,
			max_num_faces=1,
			refine_landmarks=True,
			min_detection_confidence=0.5,
			min_tracking_confidence=0.5
		)
		self.landmarks = None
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

		self.camera_index = camera_index
		self.debug_mode = debug_mode

		try:
			with open("data_mediapipe_v2.json", 'r', encoding='utf-8') as file:
				data = json.load(file)
		except FileNotFoundError:
			data = {}

		self.calibration_data = data

	def send_track_data(self, face_data = None):
		if not face_data: face_data = self.face_data
		if face_data:
			try:
				pipe = self.redis.pipeline()
				pipe.set('face_data:latest', pickle.dumps(face_data))
				pipe.publish(self.publish_channel, pickle.dumps(face_data))
				pipe.xadd('face_data:stream', {
					'data': pickle.dumps(face_data)
				}, maxlen=1000)
				pipe.execute()
			except redis.exceptions.RedisError as e:
				print(f"Redis error: {e}")

	def start_capture(self):
		max_attempts = 3
		for attempt in range(max_attempts):
			self.cap = cv2.VideoCapture(self.camera_index)
			if self.cap.isOpened():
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

	def get_landmarks(self):
		if not self.cap.isOpened():
			print("Ошибка: камера не доступна")
			return

		# Чтение кадра
		success, image = self.cap.read()
		if not success:
			print("Не удалось получить кадр с камеры")
			return

		# Проверка, что кадр не пустой
		if image is None:
			print("Получен пустой кадр")
			return

		image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
		
		self.landmarks = self.face_mesh.process(image_rgb)

		return self.landmarks

	def draw_landmarks(self):
		try:
			success, image = self.cap.read()
			if self.landmarks.multi_face_landmarks:
				for face_landmarks in self.landmarks.multi_face_landmarks:
					for idx, landmark in enumerate(face_landmarks.landmark):
						x = int(landmark.x * image.shape[1])
						y = int(landmark.y * image.shape[0])
						
						cv2.circle(image, (x, y), 1, (0, 0, 255), -1)
						
						cv2.putText(image, str(idx), (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1, cv2.LINE_AA)

			cv2.imshow("Face Landmarks with Numbers", image)
			
			# Выход по нажатию 'q'
			if cv2.waitKey(1) & 0xFF == ord('q'):
				return False
			return True

		except Exception as e:
			print(f"Ошибка в обработке кадра: {str(e)}")
			return False

	def __enter__(self):
		self.start_capture()
		return self

	def __exit__(self, exc_type, exc_val, exc_tb):
		self.stop_capture()
		cv2.destroyAllWindows()
		if exc_type is not None:
			print(f"Ошибка: {exc_val}")

	def calibration(self, replace = False):
		self.get_landmarks()
		try:
			with open("data_mediapipe_v2.json", 'r', encoding='utf-8') as file:
				data = json.load(file)
		except FileNotFoundError:
			data = {}

		#FacePositionZ calibration
		if not ('FacePositionZMax' in data.keys() and not replace):
			data['FacePositionZMax'] = -100
			print("Первый параметр: FacePositionZ max. Нажмите e, когда максимально отдалитесь от камеры.\n")
			while True:
				time.sleep(0.1)
				self.get_landmarks()
				self.draw_landmarks()
				sys.stdout.write('\033[F')
				sys.stdout.write('\033[K')
				print(data['FacePositionZMax'])
				if self.landmarks.multi_face_landmarks:
					data['FacePositionZMax'] = max(data['FacePositionZMax'], self.landmarks.multi_face_landmarks[0].landmark[1].z)
				if keyboard.is_pressed('e'):
					print("Клавиша 'e' нажата! Выход.")
					break

		if not ('FacePositionZMin' in data.keys() and not replace):
			data['FacePositionZMin'] = 100
			print("Второй параметр: FacePositionZ min. Нажмите e, когда максимально приблизитесь к камере.\n")
			while True:
				time.sleep(0.1)
				self.get_landmarks()
				self.draw_landmarks()
				sys.stdout.write('\033[F')
				sys.stdout.write('\033[K')
				print(data['FacePositionZMin'])
				if self.landmarks.multi_face_landmarks:
					data['FacePositionZMin'] = min(data['FacePositionZMin'], self.landmarks.multi_face_landmarks[0].landmark[1].z)
				if keyboard.is_pressed('e'):
					print("Клавиша 'e' нажата! Выход.")
					break

		if not ('MouthOpen' in data.keys() and not replace):
			data['MouthOpen'] = -100
			print("Третий параметр: FacePositionZ min. Нажмите e, когда максимально откроете рот.\n")
			while True:
				time.sleep(0.1)
				self.get_landmarks()
				self.draw_landmarks()
				sys.stdout.write('\033[F')
				sys.stdout.write('\033[K')
				print(data['MouthOpen'])
				if self.landmarks.multi_face_landmarks:
					# Получаем 3D-координаты точек
					upper_lip = self.landmarks.multi_face_landmarks[0].landmark[13]
					lower_lip = self.landmarks.multi_face_landmarks[0].landmark[14]
					left_eye = self.landmarks.multi_face_landmarks[0].landmark[33]
					right_eye = self.landmarks.multi_face_landmarks[0].landmark[263]
					nose = self.landmarks.multi_face_landmarks[0].landmark[1]  # Нос для глубины

					# 1. 3D-расстояние между губами (учитываем глубину)
					dx = upper_lip.x - lower_lip.x
					dy = upper_lip.y - lower_lip.y
					dz = upper_lip.z - lower_lip.z
					mouth_distance_3d = (dx**2 + dy**2 + dz**2)**0.5

					# 2. Эталонное расстояние (3D-расстояние между глазами)
					dx_eyes = right_eye.x - left_eye.x
					dy_eyes = right_eye.y - left_eye.y
					dz_eyes = right_eye.z - left_eye.z
					eyes_distance_3d = (dx_eyes**2 + dy_eyes**2 + dz_eyes**2)**0.5

					# 3. Глубина лица (используем нос как репер)
					face_depth = nose.z  # Чем меньше значение, тем ближе лицо

					# 4. Компенсация глубины (нормализация расстояний)
					# Чем ближе лицо, тем больше масштаб, поэтому делим на глубину
					compensation_factor = 1.0 / (face_depth + 1e-6)  # +1e-6 чтобы избежать деления на 0
					mouth_compensated = mouth_distance_3d * compensation_factor
					eyes_compensated = eyes_distance_3d * compensation_factor

					# 5. Отношение с компенсацией глубины
					mouth_ratio = mouth_compensated / (eyes_compensated + 1e-6)
					data['MouthOpen'] = max(data['MouthOpen'], mouth_ratio)
				if keyboard.is_pressed('e'):
					print("Клавиша 'e' нажата! Выход.")
					break

		if not ('MouthClose' in data.keys() and not replace):
			data['MouthClose'] = 100
			print("Третий параметр: FacePositionZ min. Нажмите e, когда максимально откроете рот.\n")
			while True:
				time.sleep(0.1)
				self.get_landmarks()
				self.draw_landmarks()
				sys.stdout.write('\033[F')
				sys.stdout.write('\033[K')
				print(data['MouthClose'])
				if self.landmarks.multi_face_landmarks:
					# Получаем 3D-координаты точек
					upper_lip = self.landmarks.multi_face_landmarks[0].landmark[13]
					lower_lip = self.landmarks.multi_face_landmarks[0].landmark[14]
					left_eye = self.landmarks.multi_face_landmarks[0].landmark[33]
					right_eye = self.landmarks.multi_face_landmarks[0].landmark[263]
					nose = self.landmarks.multi_face_landmarks[0].landmark[1]  # Нос для глубины

					# 1. 3D-расстояние между губами (учитываем глубину)
					dx = upper_lip.x - lower_lip.x
					dy = upper_lip.y - lower_lip.y
					dz = upper_lip.z - lower_lip.z
					mouth_distance_3d = (dx**2 + dy**2 + dz**2)**0.5

					# 2. Эталонное расстояние (3D-расстояние между глазами)
					dx_eyes = right_eye.x - left_eye.x
					dy_eyes = right_eye.y - left_eye.y
					dz_eyes = right_eye.z - left_eye.z
					eyes_distance_3d = (dx_eyes**2 + dy_eyes**2 + dz_eyes**2)**0.5

					# 3. Глубина лица (используем нос как репер)
					face_depth = nose.z  # Чем меньше значение, тем ближе лицо

					# 4. Компенсация глубины (нормализация расстояний)
					# Чем ближе лицо, тем больше масштаб, поэтому делим на глубину
					compensation_factor = 1.0 / (face_depth + 1e-6)  # +1e-6 чтобы избежать деления на 0
					mouth_compensated = mouth_distance_3d * compensation_factor
					eyes_compensated = eyes_distance_3d * compensation_factor

					# 5. Отношение с компенсацией глубины
					mouth_ratio = mouth_compensated / (eyes_compensated + 1e-6)
					data['MouthClose'] = min(data['MouthClose'], mouth_ratio)
				if keyboard.is_pressed('e'):
					print("Клавиша 'e' нажата! Выход.")
					break

		with open("data_mediapipe_v2.json", 'w', encoding='utf-8') as file:
			json.dump(data, file, ensure_ascii=False, indent=4)

		self.calibration_data = data

		return data

	def _smooth_value(self, key, new_value):
		"""Применяет сглаживание к значениям"""
		if key not in self.prev_values:
			self.prev_values[key] = new_value
		else:
			self.prev_values[key] = self.smooth_factor * new_value + (1 - self.smooth_factor) * self.prev_values[key]
		return self.prev_values[key]

	def get_face_data(self):
		if not self.landmarks.multi_face_landmarks:
			return 0

		if not self.calibration_data:
			print("Необходима калибровка!!!")
			return 0

		landmarks = self.landmarks.multi_face_landmarks[0]

		def normalize(current_value, min_val, max_val):
			return -1 + 2 * (current_value - min_val) / (max_val - min_val)

		def bound(value, lbound = -1, ubound = 1):
			return max(lbound, min(ubound, value))


		'''
		FacePosition
		'''
		self.face_data['FacePositionX'] = self._smooth_value('FacePositionX', bound(2*landmarks.landmark[1].x-1))
		self.face_data['FacePositionY'] = self._smooth_value('FacePositionY', bound(2*landmarks.landmark[1].y-1))
		self.face_data['FacePositionZ'] = self._smooth_value('FacePositionZ', bound(normalize(landmarks.landmark[1].z, self.calibration_data['FacePositionZMin'], self.calibration_data['FacePositionZMax'])))


		'''
		FaceAngle
		'''
		# Нос (индекс 1)
		nose = landmarks.landmark[1]
		# Подбородок (индекс 199)
		chin = landmarks.landmark[199]
		# Левое и правое ухо (индексы 454 и 234)
		left_ear = landmarks.landmark[454]
		right_ear = landmarks.landmark[234]
		# Центр лба (индекс 10)
		forehead = landmarks.landmark[10]

		vertical_vector = np.array([chin.x - nose.x, chin.y - nose.y])
		self.face_data['FaceAngleZ'] = self._smooth_value('FaceAngleZ', bound((np.degrees(np.arctan2(vertical_vector[1], vertical_vector[0])) - 90) / 90))
		
		vec_left = np.array([left_ear.x - nose.x, left_ear.y - nose.y])
		vec_right = np.array([right_ear.x - nose.x, right_ear.y - nose.y])
		len_left = np.linalg.norm(vec_left)  # Длина вектора к левой щеке
		len_right = np.linalg.norm(vec_right) # Длина вектора к правой щеке
		self.face_data['FaceAngleX'] = self._smooth_value('FaceAngleX', bound((len_right - len_left) / (len_right + len_left + 1e-6)))

		vec_chin = np.array([chin.x - nose.x, chin.y - nose.y])   # Нос > Подбородок
		vec_forehead = np.array([forehead.x - nose.x, forehead.y - nose.y])  # Нос > Лоб
		len_chin = np.linalg.norm(vec_chin)       # Длина вектора к подбородку
		len_forehead = np.linalg.norm(vec_forehead) # Длина вектора ко лбу
		self.face_data['FaceAngleY'] = self._smooth_value('FaceAngleY', bound((len_chin - len_forehead) / (len_chin + len_forehead + 1e-6) * 2))

		'''
		Month Open/Smile
		'''
		upper_lip = landmarks.landmark[13]
		lower_lip = landmarks.landmark[14]
		left_eye = landmarks.landmark[33]
		right_eye = landmarks.landmark[263]
		nose = landmarks.landmark[1]
		dx = upper_lip.x - lower_lip.x
		dy = upper_lip.y - lower_lip.y
		dz = upper_lip.z - lower_lip.z
		mouth_distance_3d = (dx**2 + dy**2 + dz**2)**0.5
		dx_eyes = right_eye.x - left_eye.x
		dy_eyes = right_eye.y - left_eye.y
		dz_eyes = right_eye.z - left_eye.z
		eyes_distance_3d = (dx_eyes**2 + dy_eyes**2 + dz_eyes**2)**0.5
		# Глубина лица (используем нос как репер)
		face_depth = nose.z
		# Чем ближе лицо, тем больше масштаб, поэтому делим на глубину
		compensation_factor = 1.0 / (face_depth + 1e-6)  # +1e-6 чтобы избежать деления на 0
		mouth_compensated = mouth_distance_3d * compensation_factor
		eyes_compensated = eyes_distance_3d * compensation_factor
		mouth_ratio = mouth_compensated / (eyes_compensated + 1e-6)
		self.face_data['MouthOpen'] = self._smooth_value('MouthOpen', bound(normalize(mouth_ratio, self.calibration_data['MouthClose'], self.calibration_data['MouthOpen']), lbound = 0))

		left_corner = landmarks.landmark[61]    # Левый угол рта
		right_corner = landmarks.landmark[291]  # Правый угол рта
		upper_lip = landmarks.landmark[13]      # Центр верхней губы
		lower_lip = landmarks.landmark[14]      # Центр нижней губы
		mouth_center_x = (left_corner.x + right_corner.x) / 2
		mouth_center_y = (left_corner.y + right_corner.y) / 2
		# Отклонение уголков от центра (вертикальное)
		left_dy = mouth_center_y - left_corner.y  # >0 если уголок выше центра
		right_dy = mouth_center_y - right_corner.y
		vertical_shift = (left_dy + right_dy) / 2
		# Угол наклона линии рта
		dx = right_corner.x - left_corner.x
		dy = right_corner.y - left_corner.y
		angle = np.degrees(np.arctan2(dy, dx)) 
		angle = np.clip(angle / 30, -1, 1)  # -90° (грусть) до +90° (улыбка)
		# Горизонтальное растяжение
		eye_distance = np.hypot(
		landmarks.landmark[263].x - landmarks.landmark[33].x,
		landmarks.landmark[263].y - landmarks.landmark[33].y
		)
		stretch = (dx / eye_distance - 0.15) * 2
		# Комбинированный показатель
		smile_score = (
			0.5 * vertical_shift * 50 +  # Основной вклад (нормализовано к ±1)
			0.5 * angle / 45 +           # ±1 при угле ±45°
			0.2 * stretch * 2            # Вклад растяжения
		)
		# Окончательная нормализация
		smile = np.tanh(smile_score)      # Диапазон [-1, 1]
		self.face_data['MouthSmile'] = self._smooth_value('MouthSmile', bound(normalize(smile, 0.2, 0.4)))



		'''
		Eyes Open/Close
		'''
		def eye_closeness(landmarks, eye_config):
			# Получаем координаты в виде NumPy массива
			points = {name: np.array([landmarks.landmark[idx].x, landmarks.landmark[idx].y]) for name, idx in eye_config.items()}

			vertical = np.linalg.norm(points['top'] - points['bottom'])
			horizontal = np.linalg.norm(points['left'] - points['right'])

			ratio = vertical / (horizontal+1e-6)

			# Нормализация в диапазон 0-1 (калибруйте под свои нужды)
			min_ratio, max_ratio = 0.15, 0.35
			closeness = np.clip((ratio - min_ratio) / (max_ratio - min_ratio), 0, 1)

			return float(closeness)
		eye_configs = {'left': {'top': 159, 'bottom': 145, 'left': 33, 'right': 133}, 'right': {'top': 386, 'bottom': 374, 'left': 263, 'right': 362}}

		left_closeness = eye_closeness(landmarks, eye_configs['left'])
		right_closeness = eye_closeness(landmarks, eye_configs['right'])
		self.face_data['EyeOpenRight'] = right_closeness
		self.face_data['EyeOpenLeft'] = left_closeness

		return self.face_data

if __name__ == "__main__":
	with FaceTracker_v2(camera_index = 5, redis_port = 6380, debug_mode = True) as track:
		track.calibration()
		print()
		while True:
			track.get_landmarks()
			track.draw_landmarks()

			if track.get_face_data():
				sys.stdout.write('\033[F')
				sys.stdout.write('\033[K')
				print(f"{track.get_face_data()['EyeOpenRight']:.02f}, {track.get_face_data()['EyeOpenLeft']:.02f}")
				track.send_track_data()