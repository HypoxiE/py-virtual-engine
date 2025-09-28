import json
import uuid
from websocket import create_connection

class VTubeTracker:
	def __init__(self, name="PythonMotionTracker", debug_mode = False):
		self.debug_mode = debug_mode
		self.pname = name
		self.uri = "ws://localhost:8001"
		self.ws = None
		self.authenticated = False
		self.token = None

	def connect(self):
		"""Установка соединения"""
		if self.ws is None:
			self.ws = create_connection(self.uri)
			self.authenticated = False

	def close(self):
		"""Закрытие соединения"""
		if self.ws:
			self.ws.close()
			self.ws = None
			self.authenticated = False

	def auth(self, token=None):
		"""Аутентификация в VTuber Studio"""
		if not token:
			# Запрос токена
			token_request = {
				"apiName": "VTubeStudioPublicAPI",
				"apiVersion": "1.0",
				"requestID": str(uuid.uuid4()),
				"messageType": "AuthenticationTokenRequest",
				"data": {
					"pluginName": self.pname,
					"pluginDeveloper": "HypoxiE"
				}
			}
			self.ws.send(json.dumps(token_request))
			token_response = json.loads(self.ws.recv())
			token = token_response["data"]["authenticationToken"]

		self.token = token

		# Аутентификация
		auth_request = {
			"apiName": "VTubeStudioPublicAPI",
			"apiVersion": "1.0",
			"requestID": str(uuid.uuid4()),
			"messageType": "AuthenticationRequest",
			"data": {
				"pluginName": self.pname,
				"pluginDeveloper": "HypoxiE",
				"authenticationToken": self.token
			}
		}
		self.ws.send(json.dumps(auth_request))
		auth_response = json.loads(self.ws.recv())
		
		self.authenticated = auth_response["data"]["authenticated"]
		if not self.authenticated:
			print(auth_response)
		if self.authenticated:
			if self.debug_mode:
				print("Аутентификация успешна!")
			return token
		else:
			if self.debug_mode:
				print("Ошибка:", auth_response["data"]["message"])

	def get_all_face_data(self):
		if not self.authenticated:
			raise Exception("Сначала выполните аутентификацию!")

		results = {}

		def normalize(current, min_val, max_val, a=-1, b=1):
			if min_val == max_val:
				return (a + b) / 2  # нейтральное значение
			clipped = max(min(current, max_val), min_val)
			return a + (clipped - min_val) * (b - a) / (max_val - min_val)

		request = {
			"apiName": "VTubeStudioPublicAPI",
			"apiVersion": "1.0",
			"requestID": str(uuid.uuid4()),
			"messageType": "InputParameterListRequest"
		}
		self.ws.send(json.dumps(request))
		response = json.loads(self.ws.recv())
		if response["messageType"] == "InputParameterListResponse":
			for param in response["data"]["defaultParameters"]:
				if param["name"] == "MouthOpen" or param["name"] == "EyeOpenLeft" or param["name"] == "EyeOpenRight":
					results[param["name"]] = normalize(param['value'], param['min'], param['max'], a=0, b=1)
				else:
					results[param["name"]] = normalize(param['value'], param['min'], param['max'])
			for param in response["data"]["customParameters"]:
				results[param["name"]] = normalize(param['value'], param['min'], param['max'])
		else:
			print(response)
		return results

	def get_face_data(self, params):
		"""Получение данных о лице"""
		if not self.authenticated:
			raise Exception("Сначала выполните аутентификацию!")

		results = {}
		
		for param in params:
			request = {
				"apiName": "VTubeStudioPublicAPI",
				"apiVersion": "1.0",
				"requestID": str(uuid.uuid4()),
				"messageType": "ParameterValueRequest",
				"data": {
					"name": param
				}
			}
			self.ws.send(json.dumps(request))
			response = json.loads(self.ws.recv())
			
			if response["messageType"] == "ParameterValueResponse":
				results[param] = response["data"]["value"]
			else:
				results[param] = None
				print(f"Не удалось получить параметр {param}")
		return results

	def get_all_parameters(self):
		"""Получение списка всех параметров"""
		if not self.authenticated:
			raise Exception("Сначала выполните аутентификацию!")
		
		request = {
			"apiName": "VTubeStudioPublicAPI",
			"apiVersion": "1.0",
			"requestID": str(uuid.uuid4()),
			"messageType": "InputParameterListRequest"
		}
		self.ws.send(json.dumps(request))
		response = json.loads(self.ws.recv())
		return [param["name"] for param in response["data"]["defaultParameters"]]

	def __enter__(self):
		self.connect()
		self.auth()
		return self

	def __exit__(self, exc_type, exc_val, exc_tb):
		self.close()
		if exc_type is not None:
			if exc_type.__name__ == "KeyboardInterrupt":
				print("Программа завершила свою работу по команде")
			else:
				print(f"{exc_type.__name__}: {exc_val}")
		return True

def main():
	with VTubeTracker() as tracker:
		for name, data in tracker.get_all_face_data().items():
			print(f"{name}: {data}")

if __name__ == "__main__":
	main()