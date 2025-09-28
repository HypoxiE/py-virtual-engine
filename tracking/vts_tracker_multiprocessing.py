import numpy as np
import time

import redis
import pickle
from multiprocessing import Pool, cpu_count, Process, Queue, Manager
import json
from vtuber_tracker import VTubeTracker

MAX_TRACKERS = 2

def worker(tracker_id, task_queue, result_queue):
	"""Worker-процесс, который обрабатывает задачи из очереди."""
	vts = None
	try:
		vts = VTubeTracker(name=f"tracker_{tracker_id}")
		vts.connect()

		token = None

		try:
			with open("data.json", 'r', encoding='utf-8') as file:
				data = json.load(file)
			if f"tracker_{tracker_id}" in data.keys():
				token = data[f"tracker_{tracker_id}"]
				vts.auth(token=token)
			else:
				data[f"tracker_{tracker_id}"] = vts.auth()
		except FileNotFoundError:
			data = {f"tracker_{tracker_id}": vts.auth()}
			
			with open("data.json", 'w', encoding='utf-8') as file:
				json.dump(data, file, ensure_ascii=False, indent=4)
		
		while True:
			param = task_queue.get()
			if param == "STOP":  # Сигнал завершения
				break
				
			result = vts.get_all_face_data()
			result_queue.put(result)
			
	except Exception as e:
		print(f"Ошибка в worker {tracker_id}: {e}")
	finally:
		if vts:
			vts.close()

class ResendTrack:
	def __init__(self, redis_host='localhost', redis_port=6379, debug_mode=False):
		self.redis = None
		self.redis_connected = False
		self.vts = None
		self.face_data = None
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

		self.fps_counter = 0
		self.last_fps_time = time.time()

		self.debug_mode = debug_mode


	def init(self):
		with VTubeTracker() as tr:
			self.parameters = tr.get_all_parameters()
		self.task_queue = Manager().Queue()
		self.result_queue = Manager().Queue()

		for i in range(MAX_TRACKERS):
			vts = VTubeTracker(name=f"tracker_{i}")
			vts.connect()

			token = None

			try:
				with open("data.json", 'r', encoding='utf-8') as file:
					data = json.load(file)
				if f"tracker_{i}" in data.keys():
					token = data[f"tracker_{i}"]
					vts.auth(token=token)
				else:
					data[f"tracker_{i}"] = vts.auth()
					with open("data.json", 'w', encoding='utf-8') as file:
						json.dump(data, file, ensure_ascii=False, indent=4)
			except FileNotFoundError:
				data = {f"tracker_{i}": vts.auth()}
				
				with open("data.json", 'w', encoding='utf-8') as file:
					json.dump(data, file, ensure_ascii=False, indent=4)
			vts.close()

		# Запускаем пул worker-процессов
		self.worker_pool = []
		for i in range(MAX_TRACKERS):
			p = Process(target=worker, args=(i, self.task_queue, self.result_queue))
			p.start()
			self.worker_pool.append(p)

		print("Процессы инициированы, начинаю DOS")


	def send_track_data(self, face_data = None):
		if not face_data: face_data = self.face_data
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
					if self.debug_mode:
						print(f"Tracking FPS: {self.fps_counter}")
					self.fps_counter = 0
					self.last_fps_time = time.time()
					
			except redis.exceptions.RedisError as e:
				print(f"Redis error: {e}")

	def get_vts_data(self):
		# Отправляем все задачи в очередь
		self.task_queue.put("GET")
		
		# Собираем результаты
		result = self.result_queue.get()
		return {"params": result}

	def __enter__(self):
		self.init()
		return self

	def __exit__(self, exc_type, exc_val, exc_tb):
		# Останавливаем worker-процессы
		for _ in range(MAX_TRACKERS):
			self.task_queue.put("STOP")
		for p in self.worker_pool:
			p.join()



def main():
	try:
		with ResendTrack(redis_port=6380) as emiter:
			print(emiter.parameters)
			while True:
				emiter.send_track_data(emiter.get_vts_data())
				time.sleep(1/30)
	except KeyboardInterrupt:
		print("\nЗавершение работы...")

if __name__ == "__main__":
	main()  # Современный способ запуска asyncio