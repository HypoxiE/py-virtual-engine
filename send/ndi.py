import NDIlib as ndi
import numpy as np

if __name__ != "__main__":
	from send.ndierrors import *
else:
	from ndierrors import *



class stream():
	def __init__(self, *, ndi_name = "Python_NDI_Stream", xres = 720, yres = 720):

		if not ndi.initialize():
			raise NDIInitializationError("Не удалось инициализировать NDI")

		send_settings = ndi.SendCreate()
		send_settings.ndi_name = ndi_name
		send_settings.clock_video = True

		self.sender = ndi.send_create(send_settings)
		if not self.sender:
			raise NDISenderCreationError("Не удалось создать отправитель NDI")

		self.video_frame = ndi.VideoFrameV2()
		self.video_frame.xres = xres
		self.video_frame.yres = yres
		self.video_frame.FourCC = ndi.FOURCC_VIDEO_TYPE_BGRA

	def send(self, frame: np.ndarray):
		if type(frame) != np.ndarray:
			raise TypeError("Не верные данные!")
		self.video_frame.data = frame
		self.video_frame.line_stride_in_bytes = self.video_frame.xres * 4
		ndi.send_send_video_v2(self.sender, self.video_frame)

	def destroy(self):
		ndi.send_destroy(self.sender)
		ndi.destroy()

	def __enter__(self):
		return self

	def __exit__(self, exc_type, exc_val, exc_tb):
		self.destroy()

		if exc_type.__name__ == "KeyboardInterrupt":
			print(f"Программа завершила свою работу по команде")
		elif exc_type is not None:
			print(f"{exc_type.__name__}: {exc_val}")
		return True

if __name__ == "__main__":
	
	import cv2
	from PIL import Image, ImageDraw, ImageFont
	import time

	with stream() as avatar:
		while True:
			# Создаем изображение через PIL
			img = Image.new("RGBA", (avatar.video_frame.xres, avatar.video_frame.yres), (0, 0, 0, 0))
			draw = ImageDraw.Draw(img)
			font = ImageFont.truetype("seguisym.ttf", 25)

			ascii_art ='''
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⣀⣤⣴⣶⣿⣿⣿⣿⣿⣿⢻⡿⡷⠶⠦⣤⣀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⣀⣴⣶⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⠃⣾⣽⣿⣿⡦⣤⣝⡻⣦⡀⠀⠀
⠀⠀⠀⢀⣴⣾⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣏⣼⣿⣿⣿⣿⣿⣿⣿⣿⣿⣷⡀⠀
⠀⣠⡶⢫⣿⣿⣿⣿⣿⣿⠿⠋⣾⣿⡋⡏⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⠇⠀⠀
⣴⢫⣾⣿⣵⣟⡿⣿⡿⠁⠀⠀⣿⣿⣿⣿⣿⣿⣷⣼⣮⣻⣟⣟⡿⣿⣿⡿⣿⣿⣷⣦⣄
⣇⣿⣿⣿⣿⣿⣱⠏⠀⠀⠀⠀⠹⣟⢿⣿⣿⣿⣿⣿⡝⢿⣿⣿⣿⣿⡿⣦⣄⢻⣿⣿⡇
⣿⣿⣿⣿⣿⣿⠏⢀⡴⠚⠉⣉⠉⠛⠷⠄⠉⠉⠛⠿⠛⠋⢉⠉⠛⠿⣿⠘⣿⣿⣧⣼⡇
⠙⣿⣿⣿⣿⡿⠰⠃⠀⣴⣿⣿⣿⣧⠀⠀⠀⠀⠀⠀⢰⣿⣿⣿⣷⠀⠘⠧⠸⣿⣿⠟⠀
⠀⠻⣹⣿⣿⣷⣄⠀⠀⠻⣿⣿⣿⡿⠀⠀⠀⠀⠀⠀⠸⣿⣿⣿⡿⠀⠀⠀⠀⠿⠟⠻⣄
⠀⠀⣏⣿⣿⡇⠀⠐⠢⣄⣈⣉⣁⠴⠂⠀⠀⠀⠀⠀⠢⣄⣉⣉⣀⠤⠂⠀⠀⣠⢾⠇⢸
⠀⠀⠙⣿⣿⣇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⣿⡽⢠⠏
⠀⠀⠀⣿⣿⣿⡄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⣾⣤⠶⠋⠀
⠀⠀⠀⣿⣿⣿⣿⣆⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⣠⣾⡿⣿⠀⠀⠀
⠀⠀⠀⣿⣿⣿⣿⣿⣿⣦⣄⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⣠⣴⣿⣿⣿⡇⣿⠀⠀⠀
⠀⠀⠀⡟⢻⣿⡿⣿⣿⣿⣿⣿⣿⣶⣦⣄⠀⠀⢠⣶⣶⣿⣿⣿⣿⣿⣿⣿⢳⢿⠀⠀⠀
⠀⠀⠀⣷⣮⣽⢀⣿⠉⣹⣿⣿⣿⣿⣿⡇⠀⠀⢸⣿⣿⣿⣿⣿⣟⣟⣫⣤⢸⢸⡄⠀⠀
⠀⠀⠀⣿⣿⣿⣾⣿⣿⣿⣿⣿⣿⠟⠀⣇⠀⠀⣸⠀⠹⣿⣿⣿⣿⣿⣾⣿⣿⡆⣧⠀⠀
⠀⢀⣾⣿⣿⣿⣿⣿⠿⠛⠛⢩⠏⠀⠀⠸⡆⢠⠏⠀⠀⠹⡍⠙⠛⠿⢿⣿⣿⣿⠸⡄⠀
⠀⣼⣿⣿⣿⣿⡅⠀⠀⠀⢀⡞⣀⣠⣴⢦⣽⣿⡤⣶⣤⣀⡹⡄⠀⠀⠀⢨⢻⣿⡇⣧⠀
⠀⣿⣿⣿⣿⢱⡀⠀⠀⢸⣻⢻⣿⣿⣷⣿⣷⣿⣿⣿⣿⣿⣿⡏⠀⠀⠀⡞⠀⢿⣿⢹⠀
⢸⣿⣿⣿⣿⣷⣷⠀⠀⠈⣯⣿⡿⣿⣿⡟⢻⣿⢿⢿⣿⣿⠃⠀⢀⡼⠁⠀⠸⣿⣼⠀
'''
			
			# Рисуем Unicode-текст
			draw.text((0, 0), ascii_art, font=font, fill=(255, 192, 203, 255))

			frame = np.array(img)
			
			avatar.send(frame)
			time.sleep(1/5)

			img = Image.new("RGBA", (avatar.video_frame.xres, avatar.video_frame.yres), (0, 0, 0, 0))
			font = ImageFont.truetype("seguisym.ttf", 35)
			draw = ImageDraw.Draw(img)

			ascii_art ='''
⠄⠄⡇⠄⡾⡀⠄⠄⠄⠄⣀⣹⣆⡀⠄⠄⠄⠄⠄⠄⠄⠄⠄⠄⠄⠄⢹
⠄⢸⠃⢀⣇⡈⠄⠄⠄⠄⠄⠄⢀⡑⢄⡀⢀⡀⠄⠄⠄⠄⠄⠄⠄⠄⢸
⠄⢸⠄⢻⡟⡻⢶⡆⠄⠄⠄⠄⡼⠟⡳⢿⣦⡑⢄⠄⠄⠄⠄⠄⠄⠄⢸
⠄⣸⠄⢸⠃⡇⢀⠇⠄⠄⠄⠄⠄⡼⠄⠄⠈⣿⡗⠂⠄⠄⠄⠄⠄⠄⢸
⠄⡏⠄⣼⠄⢳⠊⠄⠄⠄⠄⠄⠄⠱⣀⣀⠔⣸⠁⠄⠄⠄⠄⠄⠄⢠⡟
⠄⡇⢀⡇⠄⠄⠄⠄⠄⠄⠄⠄⠄⠄⠄⠠⠄⡇⠄⠄⠄⠄⠄⠄⠄⢸⠃
⢸⠃⠘⡇⠄⠄⠄⠄⠄⠄⠄⠄⠄⠄⠄⠄⢸⠁⠄⠄⢀⠄⠄⠄⠄⣾
⣸⠄⠄⠹⡄⠄⠄⠈⠁⠄⠄⠄⠄⠄⠄⠄⡞⠄⠄⠄⠸⠄⠄⠄⠄⡇
⡏⠄⠄⠄⠙⣆⠄⠄⠄⠄⠄⠄⠄⢀⣠⢶⡇⠄⠄⢰⡀⠄⠄⠄⠄⡇
⠇⡄⠄⠄⠄⡿⢣⣀⣀⣀⡤⠴⡞⠉⠄⢸⠄⠄⠄⣿⡇⠄⠄⠄⠄⣧
⠄⡇⠄⠄⠄⠄⠄⠄⠉⠄⠄⠄⢹⠄⠄⢸⠄⠄⢀⣿⠇⠄⠄⠄⠁⢸
⠄⡇⠄⠄⠄⠄⠄⢀⡤⠤⠶⠶⠾⠤⠄⢸⠄⡀⠸⣿⣀⠄⠄⠄⠄⠈⣇
'''
			
			# Рисуем Unicode-текст
			draw.text((0, 0), ascii_art, font=font, fill=(66, 170, 255, 255))

			frame = np.array(img)
			
			avatar.send(frame)
			time.sleep(1/5)