import redis
import time
import pickle

class SimpleFaceDataClient:
	def __init__(self, redis_host='localhost', redis_port=6379):
		"""Инициализация подключения к Redis"""
		self.redis = redis.Redis(
			host=redis_host,
			port=redis_port,
			db=0,
			socket_keepalive=True,
			socket_timeout=2
		)
	
	def get_face_data(self):
		"""Получение последних данных о лице"""
		try:
			# Получаем данные из Redis
			data = self.redis.get('face_data:latest')
			if data:
				return pickle.loads(data)
			return None
		except (redis.RedisError, pickle.PickleError) as e:
			print(f"Ошибка получения данных: {e}")
			return None

# Пример использования
if __name__ == "__main__":
	# Создаем клиент
	client = SimpleFaceDataClient(redis_port=6380)
	
	# Получаем данные в цикле
	try:
		while True:
			face_data = client.get_face_data()
			
			if face_data:
				print("\nТекущие параметры лица:")
				print(f"Позиция X: {face_data['FacePositionX']:.2f}")
				print(f"Позиция Y: {face_data['FacePositionY']:.2f}")
				print(f"Поворот Z: {face_data['FaceAngleZ']:.2f}")
				print(f"Открытие рта: {face_data['MouthOpen']:.2f}")
				print(f"Улыбка: {face_data['MouthSmile']:.2f}")
			else:
				print("Данные не получены")
			
			# Задержка перед следующим запросом (например, 0.033 для ~30 FPS)
			time.sleep(1/30)
			
	except KeyboardInterrupt:
		print("\nКлиент остановлен")