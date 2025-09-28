import numpy as np
from PIL import Image, ImageDraw, ImageFont
import asyncio
import time
from send.ndi import stream
from tracking.get_track_data import SimpleFaceDataClient
from models.model_1.model_script import FaceModelDrawer_v2

def main():
	# Инициализация объектов, которые можно вынести из цикла
	client = SimpleFaceDataClient(redis_port=6380)
	with stream() as avatar:
		def rotate_image(image_path, angle, output_path):

			# Открываем изображение
			img = Image.open(image_path)
			# Поворачиваем изображение с расширением холста
			rotated_img = img.rotate(
				angle, 
				expand=True,       # Расширяет холст, чтобы изображение не обрезалось
				resample=Image.BICUBIC,  # Сглаживание
				fillcolor=(0, 0, 0, 0)   # Прозрачный фон (для RGBA)
			)
			# Сохраняем результат
			rotated_img.save(output_path, "PNG")

		# Пример вызова
		rotate_image("models/model_1/model.png", 45, "models/model_1/human_rotated.png")

		# Создаем объекты один раз, а не на каждой итерации
		img_size = (avatar.video_frame.xres, avatar.video_frame.yres)
		img = Image.new("RGBA", img_size, (0, 0, 0, 0))
		draw = ImageDraw.Draw(img)
		model = FaceModelDrawer_v2(*img_size)
		try:
			font = ImageFont.truetype("seguisym.ttf", 25)
		except:
			# Fallback если шрифт не найден
			font = ImageFont.load_default()
		while True:
			try:
				# Получаем данные
				params = client.get_face_data()

				

				draw.rectangle([(0, 0), img_size], fill=(0, 0, 0, 0))
		
				img.alpha_composite(model.draw_model(params), (0, 0))

				image_bgra = Image.fromarray(np.array(img)[..., [2, 1, 0, 3]], "RGBA")

				# Отправляем кадр
				avatar.send(np.array(image_bgra))
				
				# Асинхронная задержка
				time.sleep(1/30)

				#print("-"*100)
				#print(params["FacePositionX"], params["FacePositionY"])

				#print("-"*100)
				#print(minX, maxX)
				#print(minY, maxY)
				
			except Exception as e:
				print(f"Error: {e}")
				time.sleep(1)  # Пауза при ошибке

if __name__ == "__main__":
	main()  # Современный способ запуска asyncio