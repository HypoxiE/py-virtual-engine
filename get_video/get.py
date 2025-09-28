import cv2
import socket
import pickle
import struct
import numpy as np
import pyvirtualcam

# Настройки сервера
HOST = '0.0.0.0'
PORT = 5000

# Настройки виртуальной камеры
VIRTUAL_CAM_WIDTH = 680
VIRTUAL_CAM_HEIGHT = 480
VIRTUAL_CAM_FPS = 30

# Создаем UDP-сокет
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((HOST, PORT))
sock.settimeout(1.0)

print(f"Сервер запущен. Ожидание данных на {HOST}:{PORT}...")

# Инициализация виртуальной камеры
with pyvirtualcam.Camera(
	width=VIRTUAL_CAM_WIDTH,
	height=VIRTUAL_CAM_HEIGHT,
	fps=VIRTUAL_CAM_FPS,
	fmt=pyvirtualcam.PixelFormat.BGR,
	print_fps=True
) as virtual_cam:
	print(f"Виртуальная камера запущена: {virtual_cam.device}")

	while True:
		try:
			# Получаем количество чанков
			data, addr = sock.recvfrom(4096)
			num_chunks = struct.unpack("I", data)[0]
			
			# Собираем все чанки
			chunks = []
			for _ in range(num_chunks):
				chunk, _ = sock.recvfrom(4096)
				chunks.append(chunk)
			
			# Собираем данные в один байтовый поток
			data = b"".join(chunks)
			
			# Декодируем JPEG
			frame = cv2.imdecode(pickle.loads(data), cv2.IMREAD_COLOR)
			
			if frame is not None:
				# Изменяем размер под разрешение виртуальной камеры
				frame = cv2.resize(frame, (VIRTUAL_CAM_WIDTH, VIRTUAL_CAM_HEIGHT))
				#frame = cv2.flip(frame, 1)
				
				# Отправляем кадр в виртуальную камеру
				virtual_cam.send(frame)
			else:
				print("Ошибка: не удалось декодировать кадр")
		
		except socket.timeout:
			continue
		except KeyboardInterrupt:
			print("\nСервер остановлен.")
			break
		except Exception as e:
			print(f"Ошибка: {e}")
			continue

sock.close()
cv2.destroyAllWindows()