import os
# 屏蔽底层 FFmpeg 无关警告
os.environ["QT_LOGGING_RULES"] = "*.debug=false;qt.multimedia.*=false"
os.environ["AV_LOG_FORCE_NOCOLOR"] = "1"
os.environ["FFREPORT"] = "level=16"

import sys
from html import escape
from datetime import datetime, timedelta
from lunar_python import Solar
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, 
                             QLabel, QPushButton, QListWidget, QComboBox, QSplitter)
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtCore import QUrl, Qt

# 兼容开发运行与 PyInstaller 打包后的路径
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

VIDEO_DIR = os.path.join(BASE_DIR, "videos")

# 视频文件路径映射配置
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

# 全年主要佛菩萨圣诞日及重要农历节日表 {(农历月, 农历日): ("节日名称", "是否佛教殊胜日")}
FESTIVALS = {
    (1, 1): ("弥勒菩萨圣诞 · 春节", True),
    (1, 15): ("元宵节", False),
    (2, 8): ("释迦牟尼佛出家日", True),
    (2, 15): ("释迦牟尼佛涅槃日", True),
    (2, 19): ("观世音菩萨圣诞", True),
    (2, 21): ("普贤菩萨圣诞", True),
    (3, 16): ("准提菩萨圣诞", True),
    (4, 4): ("文殊菩萨圣诞", True),
    (4, 8): ("释迦牟尼佛圣诞（浴佛节）", True),
    (5, 5): ("端午节", False),
    (5, 13): ("伽蓝菩萨圣诞", True),
    (6, 3): ("韦驮菩萨圣诞", True),
    (6, 19): ("观世音菩萨成道日", True),
    (7, 15): ("佛欢喜日 · 盂兰盆节", True),
    (7, 30): ("地藏王菩萨圣诞", True),
    (8, 15): ("中秋节", True),
    (9, 9): ("重阳节", False),
    (9, 19): ("观世音菩萨出家日", True),
    (12, 8): ("释迦牟尼佛成道日（腊八节）", True),
    (12, 23): ("小年", True),
}


class VideoWidget(QVideoWidget):
    """自定义视频组件：支持双击切换全屏"""
    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            window = self.window()
            if hasattr(window, "toggle_fullscreen"):
                window.toggle_fullscreen()
            event.accept()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            window = self.window()
            if hasattr(window, "exit_fullscreen"):
                window.exit_fullscreen()
            event.accept()
        elif event.key() == Qt.Key.Key_F11:
            window = self.window()
            if hasattr(window, "toggle_fullscreen"):
                window.toggle_fullscreen()
            event.accept()


class ChantVideoPlayer(QWidget):
    def __init__(self):
        super().__init__()
        self.playlist = []
        self.current_index = 0
        self.info_base_text = ""
        self.info_tip_text = ""
        self.info_extra_text = ""
        self.playlist_was_visible = True
        self.init_ui()
        self.init_player()
        self.auto_load_schedule()

    def update_info_label(self):
        html = escape(self.info_base_text)
        if self.info_tip_text:
            html += (
                ' | <span style="background-color:#FFF3CD; color:#7A5A00; '
                'font-size:16px; font-weight:bold; padding:2px 6px;">'
                f"{escape(self.info_tip_text)}</span>"
            )
        if self.info_extra_text:
            html += f" &nbsp;&nbsp; <span style=\"color:#3F6F46;\">{escape(self.info_extra_text)}</span>"
        self.info_label.setText(html)

    def init_ui(self):
        self.setWindowTitle("佛教早晚课自动视频播放器")
        self.resize(1020, 660)
        main_layout = QVBoxLayout()

        # 1. 顶部日期与模式栏
        top_layout = QHBoxLayout()
        self.info_label = QLabel()
        self.info_label.setStyleSheet("font-size: 15px; font-weight: bold;")
        self.info_label.setTextFormat(Qt.TextFormat.RichText)
        top_layout.addWidget(self.info_label)
        top_layout.addStretch()

        top_layout.addWidget(QLabel("课诵模式："))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["自动识别", "强制早课", "强制晚课"])
        self.mode_combo.currentIndexChanged.connect(self.auto_load_schedule)
        top_layout.addWidget(self.mode_combo)
        self.top_container = QWidget()
        self.top_container.setLayout(top_layout)
        main_layout.addWidget(self.top_container)

        # 2. 中部核心区：左侧视频画面 + 右侧播放列表
        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.central_splitter = splitter
        
        self.video_widget = VideoWidget()
        self.video_widget.setStyleSheet("background-color: black;")
        splitter.addWidget(self.video_widget)

        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet("font-size: 14px;")
        self.list_widget.setMaximumWidth(200)
        self.list_widget.itemDoubleClicked.connect(self.play_selected_item)
        splitter.addWidget(self.list_widget)

        splitter.setSizes([820, 200])
        main_layout.addWidget(splitter, stretch=1)

        # 4. 底部控制按钮栏
        btn_layout = QHBoxLayout()
        self.btn_play = QPushButton("开始播放")
        self.btn_pause = QPushButton("暂停 / 继续")
        self.btn_previous = QPushButton("上一段")
        self.btn_next = QPushButton("下一段")
        self.btn_fullscreen = QPushButton("全屏观看 (双击画面亦可)")
        self.btn_toggle_list = QPushButton("隐藏播放列表")
        self.btn_exit = QPushButton("退出")
        
        self.btn_play.clicked.connect(self.start_playlist)
        self.btn_pause.clicked.connect(self.toggle_pause)
        self.btn_previous.clicked.connect(self.play_previous)
        self.btn_next.clicked.connect(self.play_next)
        self.btn_fullscreen.clicked.connect(self.toggle_fullscreen)
        self.btn_toggle_list.clicked.connect(self.toggle_playlist_list)
        self.btn_exit.clicked.connect(QApplication.instance().quit)

        btn_layout.addWidget(self.btn_play)
        btn_layout.addWidget(self.btn_pause)
        btn_layout.addWidget(self.btn_previous)
        btn_layout.addWidget(self.btn_next)
        btn_layout.addWidget(self.btn_fullscreen)
        btn_layout.addWidget(self.btn_toggle_list)
        btn_layout.addWidget(self.btn_exit)
        self.bottom_container = QWidget()
        self.bottom_container.setLayout(btn_layout)
        main_layout.addWidget(self.bottom_container)

        self.setLayout(main_layout)

    def init_player(self):
        self.player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.player.setAudioOutput(self.audio_output)
        self.player.setVideoOutput(self.video_widget)
        self.audio_output.setVolume(0.8)
        self.player.mediaStatusChanged.connect(self.on_media_status_changed)

    def check_festivals_and_solar_terms(self, now, lunar):
        """检测当天是否为佛菩萨圣诞、传统节日、除夕、朔望日及二十四节气"""
        raw_month = lunar.getMonth()
        l_month = abs(raw_month)
        l_day = lunar.getDay()
        is_leap = (raw_month < 0)

        messages = []
        tags = []
        is_buddhist_special = False

        # 1. 佛菩萨圣诞与传统节日
        if not is_leap and (l_month, l_day) in FESTIVALS:
            name, is_buddhist = FESTIVALS[(l_month, l_day)]
            messages.append(name)
            if is_buddhist:
                is_buddhist_special = True

        # 2. 动态判断除夕（明天如果是农历正月初一，则今天就是除夕，兼容腊月廿九与腊月三十）
        tomorrow = now + timedelta(days=1)
        tmr_lunar = Solar.fromYmd(tomorrow.year, tomorrow.month, tomorrow.day).getLunar()
        if tmr_lunar.getMonth() == 1 and tmr_lunar.getDay() == 1:
            messages.append("除夕（岁除）")
            tags.append("除夕")

        # 3. 获取二十四节气
        jie_qi = lunar.getJieQi()
        if jie_qi:
            tags.append(f"节气·{jie_qi}")
            if jie_qi in ("清明", "冬至"):
                messages.append(f"节气：{jie_qi}（传统祭祖追思日）")
            else:
                messages.append(f"二十四节气：{jie_qi}")

        # 4. 判断朔望日（初一、十五）
        if l_day == 1:
            tags.append("朔日（初一）")
            is_buddhist_special = True
        elif l_day == 15:
            tags.append("望日（十五）")
            is_buddhist_special = True

        return messages, tags, is_buddhist_special

    def get_chant_list(self, lunar_month, lunar_day, is_morning, is_buddhist_special):
        """核心规则引擎：初一、十五或佛菩萨圣诞早课起《宝鼎赞》，平日起《香赞》"""
        use_baoding = (lunar_day in (1, 15)) or is_buddhist_special
        is_odd_day = (lunar_day % 2 != 0)

        if is_morning:
            first_chant = "宝鼎赞" if use_baoding else "炉香赞"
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

        # 获取节日与节气信息
        fest_msgs, day_tags, is_buddhist_special = self.check_festivals_and_solar_terms(now, lunar)

        # 判断早晚课
        mode = self.mode_combo.currentText()
        if mode == "自动识别":
            is_morning = (now.hour < 12)
        else:
            is_morning = (mode == "强制早课")

        session_name = "早课" if is_morning else "晚课"
        day_type = "单日" if (l_day % 2 != 0) else "双日"
        tag_str = f" · {' / '.join(day_tags)}" if day_tags else ""

        self.info_base_text = (
            f"公历 {now.strftime('%Y-%m-%d')} | {lunar_str} "
            f"—— 自动匹配：【{session_name}】（{day_type}{tag_str}）"
        )

        # 今日提示合并到顶部信息栏
        self.info_tip_text = ""
        self.info_extra_text = ""
        if fest_msgs:
            self.info_tip_text = "【" + " 、 ".join(fest_msgs) + "】"
            if is_buddhist_special and is_morning:
                self.info_tip_text += "（《宝鼎赞》起腔）"
        self.update_info_label()

        # 生成曲目列表并刷新 UI
        self.playlist = self.get_chant_list(l_month, l_day, is_morning, is_buddhist_special)
        self.list_widget.clear()
        for idx, name in enumerate(self.playlist, 1):
            self.list_widget.addItem(f"{idx}. {name}")
        
        self.current_index = 0
        self.btn_previous.setEnabled(False)
        self.btn_next.setEnabled(bool(self.playlist) and len(self.playlist) > 1)
        if self.playlist:
            self.list_widget.setCurrentRow(0)

    def play_track(self, index):
        if 0 <= index < len(self.playlist):
            self.current_index = index
            self.list_widget.setCurrentRow(index)
            self.btn_previous.setEnabled(index > 0)
            self.btn_next.setEnabled(index + 1 < len(self.playlist))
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

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.exit_fullscreen()
        else:
            self.playlist_was_visible = self.list_widget.isVisible()
            self.top_container.hide()
            self.bottom_container.hide()
            self.list_widget.hide()
            self.central_splitter.setSizes([1020, 0])
            self.showFullScreen()
            self.btn_fullscreen.setText("退出全屏")

    def exit_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        self.top_container.show()
        self.bottom_container.show()
        self.list_widget.setVisible(self.playlist_was_visible)
        self.central_splitter.setSizes([820, 200])
        self.btn_fullscreen.setText("全屏观看 (双击画面亦可)")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.exit_fullscreen()
            event.accept()
        elif event.key() == Qt.Key.Key_F11:
            self.toggle_fullscreen()
            event.accept()
        else:
            super().keyPressEvent(event)

    def play_previous(self):
        if self.current_index > 0:
            self.play_track(self.current_index - 1)

    def toggle_playlist_list(self):
        list_is_visible = self.list_widget.isVisible()
        if list_is_visible:
            self.list_widget.setVisible(False)
            self.btn_toggle_list.setText("显示播放列表")
            self.central_splitter.setSizes([1020, 0])
        else:
            self.list_widget.setVisible(True)
            self.btn_toggle_list.setText("隐藏播放列表")
            self.central_splitter.setSizes([820, 200])

    def play_next(self):
        if self.current_index + 1 < len(self.playlist):
            self.play_track(self.current_index + 1)
        else:
            self.player.stop()
            self.btn_next.setEnabled(False)
            if not self.info_extra_text:
                self.info_extra_text = "✅ 今日功课已圆满"
                self.update_info_label()

    def play_selected_item(self, item):
        row = self.list_widget.row(item)
        self.play_track(row)

    def on_media_status_changed(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.play_next()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ChantVideoPlayer()
    window.showMaximized()
    sys.exit(app.exec())
