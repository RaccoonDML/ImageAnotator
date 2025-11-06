import sys
import os
import json
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                           QHBoxLayout, QLabel, QPushButton, QFileDialog, 
                           QListWidget, QLineEdit, QScrollArea, QSplitter,
                           QListWidgetItem, QFrame)
from PyQt5.QtGui import QPixmap, QImage, QWheelEvent, QKeyEvent, QColor, QFont, QIcon
from PyQt5.QtCore import Qt
from ui_components import ImageViewer, CustomLineEdit, CustomListWidget

# 添加全局样式表
STYLE_SHEET = """
QMainWindow {
    background-color: #f0f0f0;
}

QPushButton {
    background-color: #2196F3;
    color: white;
    border: none;
    padding: 8px 16px;
    border-radius: 4px;
    font-weight: bold;
}

QPushButton:hover {
    background-color: #1976D2;
}

QPushButton:pressed {
    background-color: #0D47A1;
}

QListWidget {
    background-color: white;
    border: 1px solid #ddd;
    border-radius: 4px;
    padding: 4px;
}

QListWidget::item {
    padding: 8px;
    border-radius: 4px;
}

QListWidget::item:selected {
    background-color: #E3F2FD;
    color: #1976D2;
}

QLineEdit {
    padding: 8px;
    border: 1px solid #ddd;
    border-radius: 4px;
    background-color: white;
}

QLineEdit:focus {
    border: 2px solid #2196F3;
}

QLabel {
    color: #333;
}

QScrollArea {
    border: 1px solid #ddd;
    border-radius: 4px;
    background-color: white;
}

QSplitter::handle {
    background-color: #ddd;
}

QScrollBar:vertical {
    border: none;
    background-color: #f0f0f0;
    width: 10px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background-color: #bdbdbd;
    border-radius: 5px;
    min-height: 20px;
}

QScrollBar::handle:vertical:hover {
    background-color: #9e9e9e;
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {
    height: 0px;
}
"""

class ImageAnnotator(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('图片标注工具')
        self.setGeometry(100, 100, 1600, 1000)
        
        # 设置应用样式表
        self.setStyleSheet(STYLE_SHEET)
        
        # 初始化变量
        self.current_image_path = None
        self.image_files = []
        self.current_index = -1
        self.annotations = {}  # 现在每个图片对应一个标签列表
        self.preset_labels = set()
        self.current_folder = None
        self.is_label_list_focused = False
        
        # 添加统计信息标签
        self.stats_label = None
        self.label_counts_label = None
        
        self.init_ui()
        
    def init_ui(self):
        # 创建主窗口部件
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        
        # 创建主布局
        layout = QHBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # 创建分割器
        splitter = QSplitter(Qt.Horizontal)
        
        # 左侧面板 - 图片列表
        left_panel = QWidget()
        left_layout = QVBoxLayout()
        left_layout.setSpacing(10)
        left_layout.setContentsMargins(10, 10, 10, 10)
        
        # 添加文件夹选择按钮
        self.folder_btn = QPushButton('选择图片文件夹')
        self.folder_btn.setIcon(QIcon.fromTheme('folder-open'))
        self.folder_btn.clicked.connect(self.load_folder)
        left_layout.addWidget(self.folder_btn)
        
        # 添加统计信息标签
        self.stats_label = QLabel("已处理: 0/0")
        self.stats_label.setFont(QFont('Arial', 10))
        self.stats_label.setAlignment(Qt.AlignCenter)
        left_layout.addWidget(self.stats_label)
        
        # 添加标题
        title_label = QLabel("图片列表")
        title_label.setFont(QFont('Arial', 12, QFont.Bold))
        left_layout.addWidget(title_label)
        
        # 图片列表
        self.image_list = QListWidget()
        self.image_list.itemClicked.connect(self.show_image)
        left_layout.addWidget(self.image_list)
        
        left_panel.setLayout(left_layout)
        
        # 中间面板 - 图片显示
        middle_panel = QWidget()
        middle_layout = QVBoxLayout()
        middle_layout.setSpacing(10)
        middle_layout.setContentsMargins(10, 10, 10, 10)
        
        # 创建滚动区域来容纳图片
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        # 使用自定义的ImageViewer替换QLabel
        self.image_label = ImageViewer()
        scroll_area.setWidget(self.image_label)
        middle_layout.addWidget(scroll_area)
        
        # 导航按钮
        nav_layout = QHBoxLayout()
        nav_layout.setSpacing(10)
        
        self.prev_btn = QPushButton('上一张')
        self.next_btn = QPushButton('下一张')
        self.prev_btn.setIcon(QIcon.fromTheme('go-previous'))
        self.next_btn.setIcon(QIcon.fromTheme('go-next'))
        
        self.prev_btn.clicked.connect(self.show_prev_image)
        self.next_btn.clicked.connect(self.show_next_image)
        nav_layout.addWidget(self.prev_btn)
        nav_layout.addWidget(self.next_btn)
        middle_layout.addLayout(nav_layout)
        
        # 显示当前标签
        self.current_label_display = QLabel("当前标签：未设置")
        self.current_label_display.setAlignment(Qt.AlignCenter)
        self.current_label_display.setFont(QFont('Arial', 10))
        middle_layout.addWidget(self.current_label_display)
        
        middle_panel.setLayout(middle_layout)
        
        # 右侧面板 - 标签操作
        right_panel = QWidget()
        right_layout = QVBoxLayout()
        right_layout.setSpacing(10)
        right_layout.setContentsMargins(10, 10, 10, 10)
        
        # 预设标签列表
        title_label = QLabel("标签列表")
        title_label.setFont(QFont('Arial', 12, QFont.Bold))
        right_layout.addWidget(title_label)
        
        # 添加标签统计信息
        self.label_counts_label = QLabel("标签统计：")
        self.label_counts_label.setFont(QFont('Arial', 10))
        self.label_counts_label.setAlignment(Qt.AlignLeft)
        right_layout.addWidget(self.label_counts_label)
        
        self.preset_label_list = CustomListWidget(self)
        self.preset_label_list.itemClicked.connect(self.set_label)
        self.preset_label_list.focusInEvent = lambda e: self.on_label_list_focus_change(True)
        self.preset_label_list.focusOutEvent = lambda e: self.on_label_list_focus_change(False)
        right_layout.addWidget(self.preset_label_list)
        
        # 添加新标签输入
        self.label_input = CustomLineEdit(self)
        self.label_input.setPlaceholderText('输入新标签')
        right_layout.addWidget(self.label_input)
        
        # 添加标签按钮
        self.add_label_btn = QPushButton('添加新标签')
        self.add_label_btn.setIcon(QIcon.fromTheme('list-add'))
        self.add_label_btn.clicked.connect(self.add_new_label)
        right_layout.addWidget(self.add_label_btn)
        
        right_panel.setLayout(right_layout)
        
        # 将面板添加到分割器
        splitter.addWidget(left_panel)
        splitter.addWidget(middle_panel)
        splitter.addWidget(right_panel)
        
        # 设置初始大小比例
        splitter.setSizes([250, 1000, 250])
        splitter.setHandleWidth(2)
        
        # 将分割器添加到主布局
        layout.addWidget(splitter)
        
        main_widget.setLayout(layout)
        
        # 设置焦点策略
        self.setFocusPolicy(Qt.StrongFocus)
        
    def update_stats(self):
        """更新统计信息显示"""
        if not self.image_files:
            self.stats_label.setText("已处理: 0/0")
            self.label_counts_label.setText("标签统计：")
            return
            
        total_images = len(self.image_files)
        processed_images = len(self.annotations)
        self.stats_label.setText(f"已处理: {processed_images}/{total_images}")
        
        # 计算每个标签的使用次数
        label_counts = {}
        for labels in self.annotations.values():
            for label in labels:
                label_counts[label] = label_counts.get(label, 0) + 1
        
        # 更新标签统计显示
        stats_text = "标签统计：\n"
        for label in sorted(self.preset_labels):
            count = label_counts.get(label, 0)
            stats_text += f"{label}: {count}\n"
        self.label_counts_label.setText(stats_text)
    
    def load_folder(self):
        folder_path = QFileDialog.getExistingDirectory(self, '选择图片文件夹')
        if folder_path:
            self.current_folder = folder_path
            self.image_files = []
            self.image_list.clear()
            
            # 获取所有图片文件
            for file in os.listdir(folder_path):
                if file.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.gif')):
                    full_path = os.path.join(folder_path, file)
                    self.image_files.append(full_path)
                    # 创建列表项
                    item = QListWidgetItem(file)
                    self.image_list.addItem(item)
            
            # 加载已有的标注文件
            self.load_annotations()
            
            # 选择第一张图片
            if self.image_files:
                self.image_list.setCurrentRow(0)
                self.show_image(self.image_list.item(0))
                
            # 更新列表项颜色和统计信息
            self.update_list_colors()
            self.update_stats()
    
    def update_list_colors(self):
        """更新列表中项目的颜色，已标注的显示为红色"""
        for i in range(self.image_list.count()):
            item = self.image_list.item(i)
            full_path = self.image_files[i]
            if full_path in self.annotations:
                item.setForeground(QColor('red'))
            else:
                item.setForeground(QColor('black'))
    
    def show_image(self, item):
        image_path = self.image_files[self.image_list.row(item)]
        self.current_image_path = image_path
        self.current_index = self.image_list.row(item)
        
        # 显示图片
        pixmap = QPixmap(image_path)
        self.image_label.original_pixmap = pixmap
        self.image_label.scale_factor = 1.0  # 重置缩放因子
        
        # 获取scroll_area的大小来调整图片
        scroll_area = self.image_label.parent()
        if scroll_area:
            available_size = scroll_area.size()
            # 计算适应窗口的图片大小
            scaled_size = pixmap.size()
            scaled_size.scale(available_size, Qt.KeepAspectRatio)
            
            # 保存这个大小作为基准大小
            self.image_label.base_size = scaled_size
            
            # 显示适应窗口的图片
            scaled_pixmap = pixmap.scaled(
                scaled_size,
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )
            self.image_label.setPixmap(scaled_pixmap)
        
        # 更新当前标签显示
        self.update_current_label_display()
        
        # 确保标签列表保持焦点
        self.preset_label_list.setFocus()
    
    def update_current_label_display(self):
        if self.current_image_path in self.annotations:
            labels = self.annotations[self.current_image_path]
            label_text = "、".join(labels) if labels else "未设置"
            self.current_label_display.setText(f"当前标签：{label_text}")
        else:
            self.current_label_display.setText("当前标签：未设置")
    
    def set_label(self, item):
        if not self.current_image_path:
            return
            
        label = item.text()
        
        # 初始化标签列表（如果不存在）
        if self.current_image_path not in self.annotations:
            self.annotations[self.current_image_path] = []
            
        # 如果标签已存在则移除，否则添加（切换功能）
        current_labels = self.annotations[self.current_image_path]
        if label in current_labels:
            current_labels.remove(label)
        else:
            current_labels.append(label)
            
        # 如果标签列表为空，从字典中移除该图片
        if not current_labels:
            del self.annotations[self.current_image_path]
        
        self.update_current_label_display()
        
        # 更新当前项的颜色
        current_item = self.image_list.currentItem()
        if current_item:
            if self.current_image_path in self.annotations:
                current_item.setForeground(QColor('red'))
            else:
                current_item.setForeground(QColor('black'))
        
        # 更新统计信息
        self.update_stats()
        
        # 实时保存标注
        self.save_annotations_realtime()
    
    def add_new_label(self):
        label = self.label_input.text().strip()
        if label:
            if label not in self.preset_labels:
                self.preset_labels.add(label)
                self.preset_label_list.addItem(label)
                # 选中新添加的标签
                self.preset_label_list.setCurrentRow(self.preset_label_list.count() - 1)
                # 更新统计信息
                self.update_stats()
            self.label_input.clear()
            # 将焦点设置到标签列表
            self.preset_label_list.setFocus()
    
    def show_prev_image(self):
        if self.current_index > 0:
            self.current_index -= 1
            self.image_list.setCurrentRow(self.current_index)
            self.show_image(self.image_list.item(self.current_index))
    
    def show_next_image(self):
        if self.current_index < len(self.image_files) - 1:
            self.current_index += 1
            self.image_list.setCurrentRow(self.current_index)
            self.show_image(self.image_list.item(self.current_index))
    
    def save_annotations_realtime(self):
        if not self.current_folder or not self.annotations:
            return
            
        # 在当前文件夹中保存annotations.json
        json_path = os.path.join(self.current_folder, 'annotations.json')
        
        # 转换为相对路径
        relative_annotations = {}
        for image_path, labels in self.annotations.items():
            relative_path = os.path.basename(image_path)
            relative_annotations[relative_path] = labels
            
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(relative_annotations, f, ensure_ascii=False, indent=4)
    
    def load_annotations(self):
        if not self.current_folder:
            return
            
        json_path = os.path.join(self.current_folder, 'annotations.json')
        if os.path.exists(json_path):
            try:
                with open(json_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    # 加载预设标签
                    unique_labels = set()
                    for labels in data.values():
                        for label in labels:
                            unique_labels.add(label)
                    
                    for label in unique_labels:
                        if label not in self.preset_labels:
                            self.preset_labels.add(label)
                            self.preset_label_list.addItem(label)
                    
                    # 加载标注
                    for image_name, labels in data.items():
                        # 找到完整路径
                        for full_path in self.image_files:
                            if os.path.basename(full_path) == image_name:
                                self.annotations[full_path] = labels
                                break
                    
                    # 更新列表颜色
                    self.update_list_colors()
            except:
                pass

    def on_label_list_focus_change(self, has_focus):
        """跟踪标签列表的焦点状态"""
        self.is_label_list_focused = has_focus

    def keyPressEvent(self, event: QKeyEvent):
        # 左右方向键始终控制图片切换
        if event.key() == Qt.Key_Left:
            self.show_prev_image()
        elif event.key() == Qt.Key_Right:
            self.show_next_image()
        # 上下方向键只在标签列表有焦点时控制标签选择
        elif self.is_label_list_focused:
            if event.key() == Qt.Key_Up:
                self.select_prev_label()
            elif event.key() == Qt.Key_Down:
                self.select_next_label()
        else:
            super().keyPressEvent(event)
    
    def select_prev_label(self):
        current_row = self.preset_label_list.currentRow()
        if current_row > 0:
            self.preset_label_list.setCurrentRow(current_row - 1)
            self.preset_label_list.setFocus()
    
    def select_next_label(self):
        current_row = self.preset_label_list.currentRow()
        if current_row < self.preset_label_list.count() - 1:
            self.preset_label_list.setCurrentRow(current_row + 1)
            self.preset_label_list.setFocus()

def main():
    app = QApplication(sys.argv)
    window = ImageAnnotator()
    window.show()
    sys.exit(app.exec_())

if __name__ == '__main__':
    main() 