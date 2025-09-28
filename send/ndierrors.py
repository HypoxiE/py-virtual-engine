class NDIError(Exception):
	"""Базовое исключение для ошибок NDI"""
	pass

class NDIInitializationError(NDIError):
	"""Ошибка инициализации NDI"""
	pass

class NDISenderCreationError(NDIError):
	"""Ошибка создания отправителя NDI"""
	pass