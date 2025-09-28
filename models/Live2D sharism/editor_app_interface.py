import sys
from PyQt6.QtWidgets import QApplication, QMainWindow, QSplitter, QTextEdit
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtCore import Qt
import markdown

class EditorApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.initUI()

    def initUI(self):
        self.setWindowTitle("Markdown Editor")
        self.setGeometry(100, 100, 800, 600)

        # Создаем сплиттер (разделение окна)
        splitter = QSplitter(Qt.Orientation.Horizontal, self)

        # Текстовый редактор (левая панель)
        self.editor = QTextEdit()
        self.editor.textChanged.connect(self.update_preview)

        # Веб-виджет для превью (правая панель)
        self.preview = QWebEngineView()

        splitter.addWidget(self.editor)
        splitter.addWidget(self.preview)
        splitter.setSizes([400, 400])

        self.setCentralWidget(splitter)

    def update_preview(self):
        markdown_text = self.editor.toPlainText()
        html = markdown.markdown(markdown_text)
        self.preview.setHtml(html)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = EditorApp()
    window.show()
    sys.exit(app.exec())