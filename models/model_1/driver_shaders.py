import moderngl
import numpy as np
from PIL import Image

# Конфигурация
IMAGE_PATH = "model.png"  # Укажите путь к вашему PNG
OUTPUT_PATH = "output.png"
WIDTH, HEIGHT = 800, 600  # Можно поменять под размер изображения

# 1. Инициализация контекста OpenGL
ctx = moderngl.create_standalone_context()

# 2. Создание фреймбуфера для оффскринного рендеринга
fbo = ctx.simple_framebuffer((WIDTH, HEIGHT))
fbo.use()

# 3. Загрузка изображения
img = Image.open(IMAGE_PATH).convert("RGBA")
img = img.transpose(Image.FLIP_TOP_BOTTOM)  # OpenGL требует перевернуть по вертикали
texture = ctx.texture(img.size, 4, img.tobytes())

# 4. Шейдеры (минимальные, без преобразований)
vertex_shader = """
#version 330 core

in vec2 in_position;
in vec2 in_uv;
out vec2 uv;

void main() {
    gl_Position = vec4(in_position, 0.0, 1.0);
    uv = in_uv;
}
"""

fragment_shader = """
#version 330 core

in vec2 uv;
out vec4 color;
uniform sampler2D u_texture;

void main() {
    color = texture(u_texture, uv);
}
"""

# 5. Создание программы
prog = ctx.program(
    vertex_shader=vertex_shader,
    fragment_shader=fragment_shader
)

# 6. Создание меша (прямоугольник на весь экран)
vertices = np.array([
    # position  # uv
    -1, -1,      0, 0,
    1, -1,       1, 0,
    -1, 1,       0, 1,
    1, 1,        1, 1,
], dtype="f4")

vbo = ctx.buffer(vertices)
vao = ctx.vertex_array(prog, [
    (vbo, "2f 2f", "in_position", "in_uv")
])

# 7. Рендеринг
texture.use(0)
prog["u_texture"] = 0

fbo.clear()
vao.render(moderngl.TRIANGLE_STRIP)

# 8. Чтение результата
data = fbo.read(components=4, dtype="f1")
output_img = Image.frombytes("RGBA", fbo.size, data)
output_img = output_img.transpose(Image.FLIP_TOP_BOTTOM)  # Возвращаем ориентацию
output_img.save(OUTPUT_PATH)

# 9. Очистка ресурсов
texture.release()
vbo.release()
vao.release()
prog.release()
fbo.release()
ctx.release()