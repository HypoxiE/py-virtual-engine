import cv2

def list_cameras_opencv():
    print("Поиск камер через OpenCV (по индексам):")
    for i in range(0, 10):  # Проверяем первые 10 индексов
        cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
        if cap.isOpened():
            print(f"Камера {i}: найдена (разрешение: {int(cap.get(3))}x{int(cap.get(4))})")
            cap.release()
        else:
            print(f"Камера {i}: не найдена")

list_cameras_opencv()