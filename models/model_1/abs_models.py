from PIL import Image, ImageDraw
import os
from typing import Dict, Tuple

class model():
	def __init__(self, *, filename: str = None, color: tuple = None, size: tuple = None):
		if filename is None and color is None:
			raise ValueError("use 'filename' or 'color' for model")
		if (not filename is None) and type(filename) != str:
			raise TypeError("filename arg need be str type")
		if not size is None:
			if type(size) != tuple:
				raise TypeError("size arg need be tuple type")
			if len(size) != 2:
				raise TypeError("size must have 2 elements")
		if not color is None:
			if type(color) != tuple:
				raise TypeError("color need be tuple")
			if len(color) != 4:
				raise TypeError("use RGBA format for color")
			if size is None:
				raise TypeError("specify the image size")
		# {"head": {"pos": (2, 2), "size": (4, 5), "model": <__name__ == model>, "layer": 1}, }
		self._parts = {}
		self._size = size
		self._filename = filename
		self._color = color

	def add_part(self, name: str, pos: tuple, size: tuple, new_model, *, layer: int = 0, rotate: int = 0):
		if (not model in new_model.__class__.__bases__) and (model != new_model.__class__):
			raise TypeError("new_model must have a parent class model")
		if len(pos) != 2:
			raise TypeError("len(pos) != 2")
		if (not size is None) and len(size) != 2:
			raise TypeError("len(size) != 2")
		if size is None:
			size = new_model.get_size()
		self._parts[name] = {'pos': pos, 'size': size, 'model': new_model, 'layer': layer, 'name': name, 'rotate': rotate}
		self._parts = dict(sorted(self._parts.items(), key=lambda item: item[1]["layer"], reverse = True))
		return self._parts

	def __getitem__(self, index: int = 0):
		return self._parts[list(self._parts)[index]]

	def __setitem__(self, index, value):
		raise TypeError("'model' object does not support item assignment.\nUse .add_part() method")

	def __delitem__(self, index):
		del self._parts[list(self._parts)[index]]

	def __str__(self):
		return str(self._parts)

	def get_size(self):
		if not self._size:
			self._size = Image.open(self._filename).convert("RGBA").size
		return self._size

	def draw(self) -> Image.Image:
		if self._filename:
			main_img = Image.open(self._filename).convert("RGBA")
			if not self._size is None:
				main_img = main_img.resize(self._size)
			self._size = main_img.size
		else:
			main_img = Image.new("RGBA", self._size, self._color)

		for name, part in self._parts.items():
			part_img = part["model"].draw()

			if (not part["size"] is None):
				part_img = part_img.resize(part["size"])

			part_img = part_img.rotate(part["rotate"], expand=True)
			'''
				x = 0.5*<Позиция части [-1, 1]>+0.5
				<Нахождение детали(pixel)> = x*<Размер фона> - 0.5*<Размер детали>
			'''
			x = ((0.5*part["pos"][0]+0.5), (0.5*part["pos"][1]+0.5))
			pos_x = round(x[0]*self._size[0]-0.5*part["size"][0])
			pos_y = round(x[1]*self._size[1]-0.5*part["size"][1])
			main_img.alpha_composite(part_img, (pos_x, pos_y))

		return main_img
if __name__ == "__main__":
	current_dir = os.path.dirname(os.path.abspath(__file__))

	a = model(filename = os.path.join(current_dir, "model_0000_left_eye.png"))
	b = model(filename = os.path.join(current_dir, "model_0002_head.png"))
	c = model(filename = os.path.join(current_dir, "background.png"), size = (680, 480))

	b.add_part(name = "left_eye", pos = (0, 0), size = (a.get_size()), new_model = a, layer = 1)
	c.add_part(name = "head", pos = (0.7, 0.55), size = (round(b.get_size()[0]*0.5), round(b.get_size()[1]*0.5)), new_model = b, layer = 1)
	c.draw().save("test_image.png")

