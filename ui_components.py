from PyQt5.QtWidgets import (QLabel, QListWidget, QLineEdit, QScrollArea)
from PyQt5.QtGui import QPixmap, QWheelEvent, QKeyEvent
from PyQt5.QtCore import Qt

class ImageViewer(QLabel):
    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignCenter)
        self.scale_factor = 1.0
        self.original_pixmap = None
        self.base_size = None
        self.setStyleSheet("""
            QLabel {
                background-color: white;
                border: 1px solid #ddd;
                border-radius: 4px;
            }
        """)
        
    def wheelEvent(self, event: QWheelEvent):
        if self.original_pixmap and self.base_size:
            # 获取鼠标位置
            pos = event.pos()
            
            # 计算缩放因子（减小缩放步长）
            delta = event.angleDelta().y()
            if delta > 0:
                self.scale_factor *= 1.05  # 放大5%
            else:
                self.scale_factor *= 0.95  # 缩小5%
            
            # 限制缩放范围（相对于基准大小）
            self.scale_factor = max(0.1, min(5.0, self.scale_factor))
            
            # 基于基准大小计算新的图片大小
            new_size = self.base_size * self.scale_factor
            
            # 更新图片
            scaled_pixmap = self.original_pixmap.scaled(
                new_size,
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )
            self.setPixmap(scaled_pixmap)

class CustomLineEdit(QLineEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent = parent
    
    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key_Return or event.key() == Qt.Key_Enter:
            # 触发添加标签
            self.parent.add_new_label()
        else:
            super().keyPressEvent(event)

class CustomListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent = parent
    
    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key_Return or event.key() == Qt.Key_Enter:
            # 获取当前选中的标签项
            current_item = self.currentItem()
            if current_item:
                self.parent.set_label(current_item)
        else:
            super().keyPressEvent(event) 