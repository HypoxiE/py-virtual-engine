from PIL import Image, ImageDraw
import os
from typing import Dict, Tuple
import models.model_1.abs_models as abs_models
import random
from time import perf_counter


class FaceModelDrawer_v2():
	def __init__(self, width: int, height: int):
		self.width = width
		self.height = height
		self.img_size = (self.width, self.height)
		self.current_dir = os.path.dirname(os.path.abspath(__file__))
		
		self.background_color = (0, 0, 0, 0)

		self.crack_params = None

	def draw_model(self, face_data):
		try:
			main_img = abs_models.model(filename = os.path.join(self.current_dir, "background.png"), size = self.img_size)
		except FileNotFoundError:
			main_img = abs_models.model(color = self.background_color, size = self.img_size)

		head = abs_models.model(filename = os.path.join(self.current_dir, "model_0002_head.png"))


		eyes_koeff = 0.7

		left_eye = abs_models.model(filename = os.path.join(self.current_dir, "model_0000_left_eye.png"))
		original_width, original_height = left_eye.get_size()
		l_eye_size = (original_width, original_height if face_data["EyeOpenLeft"]>eyes_koeff else int(original_height*face_data["EyeOpenLeft"]) if face_data["EyeOpenLeft"]>0 else 1)
		head.add_part(name = "left_eye", pos = (-0.45, -0.05), size = l_eye_size, new_model = left_eye, layer = 1, rotate = 0)

		right_eye = abs_models.model(filename = os.path.join(self.current_dir, "model_0001_right_eye.png"))
		original_width, original_height = right_eye.get_size()
		r_eye_size = (original_width, original_height if face_data["EyeOpenRight"]>eyes_koeff else int(original_height*face_data["EyeOpenRight"]) if face_data["EyeOpenRight"]>0 else 1)
		head.add_part(name = "right_eye", pos = (0.45, -0.05), size = r_eye_size, new_model = right_eye, layer = 1, rotate = 0)

			

		if face_data['MouthOpen'] < 0.005 and not self.crack_params is None:
			if perf_counter() - self.crack_params['last_time'] > 1:
				self.crack_params = None
		else:
			if self.crack_params is None:
				self.crack_params = {'last_time': perf_counter()}
				for i in range(random.randint(1, 6)):
					self.crack_params[i] = {'pos': (random.randint(-80, 80)/100, random.randint(-80, 80)/100), 'size_koeff': random.randint(1, 4)*0.1, 'rotate': random.randint(0, 360)}
			elif face_data['MouthOpen'] >= 0.005:
				self.crack_params['last_time'] = perf_counter()

		if face_data['MouthOpen'] < 0.005:
			mouth = None
		elif face_data['MouthOpen'] < 0.1:
			mouth = abs_models.model(filename = os.path.join(self.current_dir, "cracks/crack_0000_1.png"))
		elif face_data['MouthOpen'] < 0.2:
			mouth = abs_models.model(filename = os.path.join(self.current_dir, "cracks/crack_0001_2.png"))
		elif face_data['MouthOpen'] < 0.3:
			mouth = abs_models.model(filename = os.path.join(self.current_dir, "cracks/crack_0002_3.png"))
		elif face_data['MouthOpen'] < 0.4:
			mouth = abs_models.model(filename = os.path.join(self.current_dir, "cracks/crack_0003_4.png"))
		elif face_data['MouthOpen'] < 0.6:
			mouth = abs_models.model(filename = os.path.join(self.current_dir, "cracks/crack_0004_5.png"))
		elif face_data['MouthOpen'] < 0.8:
			mouth = abs_models.model(filename = os.path.join(self.current_dir, "cracks/crack_0005_6.png"))
		elif face_data['MouthOpen'] < 0.9:
			mouth = abs_models.model(filename = os.path.join(self.current_dir, "cracks/crack_0006_7.png"))
		elif face_data['MouthOpen'] >= 0.9:
			mouth = abs_models.model(filename = os.path.join(self.current_dir, "cracks/crack_0007_8.png"))


		if not (mouth is None):
			for m in self.crack_params.keys():
				if type(m)==int:
					main_img.add_part(name = f"mouth{m}", pos = self.crack_params[m]['pos'], size = (round(mouth.get_size()[0]*self.crack_params[m]['size_koeff']), round(mouth.get_size()[1]*self.crack_params[m]['size_koeff'])), new_model = mouth, layer = 40, rotate = self.crack_params[m]['rotate'])

		body = abs_models.model(filename = os.path.join(self.current_dir, "model_0003_body.png"))
		main_img.add_part(name = "body", pos = (face_data.get('FacePositionX', 0), face_data.get('FacePositionY', 0)+1.15), size = (body.get_size()), new_model = body, layer = 30, rotate = 0)

		main_img.add_part(name = "head", pos = (face_data.get('FacePositionX', 0), face_data.get('FacePositionY', 0)), size = (head.get_size()), new_model = head, layer = 20, rotate = 0)

		return main_img.draw()