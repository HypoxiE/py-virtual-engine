import abs_models

class HeadDrawer(abs_models.model):
	def __init__(self, face_data, *args):
		super().__init__(*args)
		self.face_data = face_data