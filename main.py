import sys
import os
from datetime import datetime
from lunar_python import Solar
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, 
                             QLabel, QPushButton, QListWidget, QComboBox, QSplitter)
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtCore import QUrl, Qt, QEvent

# 视频文件路径映射配置
VIDEO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "videos")
TRACKS = {
    "炉香赞": "xiangzan.mp4",
    "宝鼎赞": "baodingzan.mp4",
    "楞严咒": "lengyanzhou.mp4",
    "大悲咒": "dabeizhou.mp4",
    "十小咒": "shixiaozhou.mp4",
    "心经": "xinjing.mp4",
    "阿弥陀经": "amituojing.mp4",
    "八十八佛大忏悔文": "bashibafo.mp4",
    "蒙山施食": "mengshan.mp4",
    "三皈依": "sanguiyi.mp4",
    "韦驮赞": "qielanzan.mp4",
}

class VideoWidget(QVideoWidget):
    """自定义视频组件：支持双击切换全屏"""
    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFullScreen(not self.isFullScreen())
            event.accept()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.isFullScreen():
            self.setFullScreen(False)
            event.accept()

class ChantVideoPlayer(QWidget):
    def __init__(self):
        super().__init__()
        self.playlist = []
        self.current_index = 0
        self.init_ui()
        self.init_player()
        self.auto_load_schedule()

    def init_ui(self):
        self.setWindowTitle("佛教早晚课自动视频播放器")
        self.resize(1000, 620)
        main_layout = QVBoxLayout()

        # 1. 顶部日期与模式栏
        top_layout = QHBoxLayout()
        self.info_label = QLabel()
        self.info_label.setStyleSheet("font-size: 15px; font-weight: bold;")
        top_layout.addWidget(self.info_label)
        top_layout.addStretch()

        top_layout.addWidget(QLabel("课诵模式："))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["自动识别", "强制早课", "强制晚课"])
        self.mode_combo.currentIndexChanged.connect(self.auto_load_schedule)
        top_layout.addWidget(self.mode_combo)
        main_layout.addLayout(top_layout)

        # 2. 中部核心区：左侧视频画面 + 右侧播放列表
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        self.video_widget = VideoWidget()
        self.video_widget.setStyleSheet("background-color: black;")
        splitter.addWidget(self.video_widget)

        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet("font-size: 14px;")
        self.list_widget.setMaximumWidth(280)
        self.list_widget.itemDoubleClicked.connect(self.play_selected_item)
        splitter.addWidget(self.list_widget)

        splitter.setSizes([720, 280])  # 默认左右比例
        main_layout.addWidget(splitter, stretch=1)

        # 3. 底部控制按钮栏
        btn_layout = QHBoxLayout()
        self.btn_play = QPushButton("开始播放")
        self.btn_pause = QPushButton("暂停 / 继续")
        self.btn_next = QPushButton("下一段")
        self.btn_fullscreen = QPushButton("全屏观看 (双击画面亦可)")
        
        self.btn_play.clicked.connect(self.start_playlist)
        self.btn_pause.clicked.connect(self.toggle_pause)
        self.btn_next.clicked.connect(self.play_next)
        self.btn_fullscreen.clicked.connect(lambda: self.video_widget.setFullScreen(True))

        btn_layout.addWidget(self.btn_play)
        btn_layout.addWidget(self.btn_pause)
        btn_layout.addWidget(self.btn_next)
        btn_layout.addWidget(self.btn_fullscreen)
        main_layout.addLayout(btn_layout)

        self.setLayout(main_layout)

    def init_player(self):
        self.player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.player.setAudioOutput(self.audio_output)
        self.player.setVideoOutput(self.video_widget)  # 绑定视频输出组件
        self.audio_output.setVolume(0.8)
        self.player.mediaStatusChanged.connect(self.on_media_status_changed)

    def get_chant_list(self, lunar_month, lunar_day, is_morning):
        is_shuo_wang = (lunar_day == 1 or lunar_day == 15)
        is_odd_day = (lunar_day % 2 != 0)

        if is_morning:
            first_chant = "宝鼎赞" if is_shuo_wang else "炉香赞"
            return [first_chant, "楞严咒", "大悲咒", "十小咒", "心经", "三皈依", "韦驮赞"]
        else:
            if is_odd_day:
                return ["炉香赞", "阿弥陀经", "心经", "三皈依", "韦驮赞"]
            else:
                return ["炉香赞", "八十八佛大忏悔文", "心经", "三皈依", "韦驮赞"]

    def auto_load_schedule(self):
        now = datetime.now()
        solar = Solar.fromYmd(now.year, now.month, now.day)
        lunar = solar.getLunar()
        
        l_month = abs(lunar.getMonth())
        l_day = lunar.getDay()
        lunar_str = f"农历 {lunar.getMonthInChinese()}月{lunar.getDayInChinese()}"

        mode = self.mode_combo.currentText()
        if mode == "自动识别":
            is_morning = (now.hour < 12)
        else:
            is_morning = (mode == "强制早课")

        session_name = "早课" if is_morning else "晚课"
        day_type = "单日" if (l_day % 2 != 0) else "双日"
        if l_day in (1, 15):
            day_type += " · 朔望日"

        self.info_label.setText(f"公历 {now.strftime('%Y-%m-%d')} | {lunar_str} —— 今日自动匹配：【{session_name}】（{day_type}）")

        self.playlist = self.get_chant_list(l_month, l_day, is_morning)
        self.list_widget.clear()
        for idx, name in enumerate(self.playlist, 1):
            self.list_widget.addItem(f"{idx}. {name}")
        
        self.current_index = 0
        if self.playlist:
            self.list_widget.setCurrentRow(0)

    def play_track(self, index):
        if 0 <= index < len(self.playlist):
            self.current_index = index
            self.list_widget.setCurrentRow(index)
            track_name = self.playlist[index]
            file_name = TRACKS.get(track_name, "")
            file_path = os.path.join(VIDEO_DIR, file_name)

            if os.path.exists(file_path):
                self.player.setSource(QUrl.fromLocalFile(file_path))
                self.player.play()
            else:
                print(f"提示：找不到视频文件 {file_path}，自动跳过。")
                self.play_next()

    def start_playlist(self):
        self.play_track(self.current_index)

    def toggle_pause(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def play_next(self):
        if self.current_index + 1 < len(self.playlist):
            self.play_track(self.current_index + 1)
        else:
            self.player.stop()
            self.info_label.setText(self.info_label.text() + "   ✅ 今日功课已圆满")

    def play_selected_item(self, item):
        row = self.list_widget.row(item)
        self.play_track(row)

    def on_media_status_changed(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.play_next()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ChantVideoPlayer()
    window.show()
    sys.exit(app.exec())
