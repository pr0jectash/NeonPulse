# main_window.py

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QKeySequence, QPalette, QShortcut

from config.settings import (
    WINDOW_WIDTH,
    WINDOW_HEIGHT,
    WINDOW_TITLE,
    DISPLAY_SCREEN_NAME,
)

from core.monitor_manager import MonitorManager
from panels.cpu_panel import CpuPanel
from panels.system_panel import SystemPanel
from panels.network_panel import NetworkPanel
from panels.storage_panel import StoragePanel
from panels.process_panel import ProcessPanel
from panels.memory_panel import MemoryPanel
from panels.gpu_panel import GpuPanel
from panels.codex_panel import CodexPanel
from config.theme import BACKGROUND_COLOR, TEXT_PRIMARY


class MainWindow(QWidget):
    """NeonPulseのメイン画面"""

    def __init__(self):
        super().__init__()

        # ==========================================
        # Window設定
        # ==========================================

        self.setWindowTitle(WINDOW_TITLE)
        # タイトルバーと閉じるボタンを表示せず、専用モニターを計器盤として使う。
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.resize(WINDOW_WIDTH, WINDOW_HEIGHT)
        # バツボタンの代わりにEscで終了する。NVMLの解放は通常のcloseEventを通る。
        self._exit_shortcut = QShortcut(QKeySequence("Esc"), self)
        self._exit_shortcut.activated.connect(self.close)
        # 配色は親のパレットに設定し、メーター内ラベルの動的な色を上書きしない。
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(BACKGROUND_COLOR))
        palette.setColor(QPalette.ColorRole.WindowText, QColor(TEXT_PRIMARY))
        self.setPalette(palette)
        self.setAutoFillBackground(True)

        # ==========================================
        # MonitorManagerを生成
        # ==========================================
        
        # CPU・GPUなどの情報取得を一括管理する
        self.monitor_manager = MonitorManager()
        
        # ==========================================
        # 各Panelを生成
        #
        # CPU・System・Network・Storage・Process・Memory・GPUを組み合わせる。
        # ==========================================

        self.system_panel = SystemPanel()
        self.cpu_panel = CpuPanel()

        self.network_panel = NetworkPanel()
        self.storage_panel = StoragePanel()
        self.process_panel = ProcessPanel()

        self.memory_panel = MemoryPanel(compact=True)
        self.codex_panel = CodexPanel()
        self.gpu_panel = GpuPanel()

        # CPU名・コア数など、固定情報を一度だけ渡す
        self.cpu_panel.set_cpu_info(
            self.monitor_manager.cpu_monitor.info
        )

        # 取得データをCPUパネルへ配送する
        self.monitor_manager.cpu_updated.connect(
            self.cpu_panel.update_data
        )
        self.monitor_manager.system_updated.connect(
            self.system_panel.update_data
        )
        self.monitor_manager.network_updated.connect(
            self.network_panel.update_data
        )
        self.monitor_manager.storage_updated.connect(
            self.storage_panel.update_data
        )
        self.monitor_manager.process_updated.connect(
            self.process_panel.update_data
        )
        self.monitor_manager.memory_updated.connect(
            self.memory_panel.update_data
        )
        self.monitor_manager.gpu_updated.connect(
            self.gpu_panel.update_data
        )
        self.monitor_manager.chat_gpt_updated.connect(
            self.codex_panel.update_data
        )


        # ==========================================
        # 一番外側
        #
        # 画面全体を横に3列へ分割する。
        #
        # ┌────────┬────────┬────────┐
        # │ 左列   │ 中央列 │ 右列   │
        # └────────┴────────┴────────┘
        # ==========================================

        main_layout = QHBoxLayout()

        self._panel_margins(
            main_layout,
            0, 0, 0, 0,
            0
        )


        # ==========================================
        # 左列
        #
        # System 20%
        # CPU    80%
        #
        # ┌─────────────┐
        # │ System  20% │
        # ├─────────────┤
        # │             │
        # │ CPU     80% │
        # │             │
        # └─────────────┘
        # ==========================================

        left_layout = QVBoxLayout()

        self._panel_margins(
            left_layout,
            0, 0, 0, 0,
            0
        )

        left_layout.addWidget(self.system_panel, 2)
        left_layout.addWidget(self.cpu_panel, 8)


        # ==========================================
        # 中央列の上半分
        #
        # Network 50%
        # Storage 50%
        #
        # ┌─────────┬─────────┐
        # │ Network │ Storage │
        # └─────────┴─────────┘
        # ==========================================

        network_storage_layout = QHBoxLayout()

        self._panel_margins(
            network_storage_layout,
            0, 0, 0, 0,
            0
        )

        network_storage_layout.addWidget(
            self.network_panel,
            1
        )

        network_storage_layout.addWidget(
            self.storage_panel,
            1
        )


        # ==========================================
        # 中央列
        #
        # Network + Storage 50%
        # Process           50%
        #
        # ┌─────────────────────┐
        # │ Network │ Storage   │
        # ├─────────────────────┤
        # │      Process        │
        # └─────────────────────┘
        # ==========================================

        center_layout = QVBoxLayout()

        self._panel_margins(
            center_layout,
            0, 0, 0, 0,
            0
        )

        # Layoutを入れるので addLayout()
        center_layout.addLayout(
            network_storage_layout,
            1
        )

        # Widgetなので addWidget()
        center_layout.addWidget(
            self.process_panel,
            1
        )


        # ==========================================
        # 右列
        #
        # Memory + Codex 34%（この段を左右に等分）
        # GPU    66%
        # ==========================================

        right_layout = QVBoxLayout()

        self._panel_margins(
            right_layout,
            0, 0, 0, 0,
            0
        )

        memory_codex_layout = QHBoxLayout()
        self._panel_margins(memory_codex_layout, 0, 0, 0, 0, 0)
        memory_codex_layout.addWidget(self.memory_panel, 1)
        memory_codex_layout.addWidget(self.codex_panel, 1)
        right_layout.addLayout(memory_codex_layout, 34)

        right_layout.addWidget(
            self.gpu_panel,
            66
        )


        # ==========================================
        # 3列をMainWindowへ入れる
        #
        # ここも「Layoutを入れる」ので
        # addWidget()ではなくaddLayout()
        #
        # 33 : 34 : 33
        # ==========================================

        main_layout.addLayout(
            left_layout,
            33
        )

        main_layout.addLayout(
            center_layout,
            34
        )

        main_layout.addLayout(
            right_layout,
            33
        )


        # MainWindowのレイアウトとして設定。
        # setLayout()は最後に一度だけ。
        self.setLayout(main_layout)

        # 全てのPanelを接続してから取得開始
        self.monitor_manager.start()

    def show_on_monitor(self):
        """表示先を選び、configの幅・高さで枠なしウィンドウを表示する。"""
        screens = QGuiApplication.screens()
        screen = next((item for item in screens if DISPLAY_SCREEN_NAME and item.name() == DISPLAY_SCREEN_NAME), None)
        if screen is None:
            screen = next((item for item in screens
                           if item.geometry().width() == WINDOW_WIDTH and item.geometry().height() == WINDOW_HEIGHT),
                          QGuiApplication.primaryScreen())
        if screen is not None:
            self.setScreen(screen)
            self.move(screen.geometry().topLeft())
        # モニターの解像度に広げず、設定した1920×720のサイズで表示する。
        # 固定サイズにして、ウィンドウ管理側の自動縮小も防ぐ。
        self.setFixedSize(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.showNormal()

    def closeEvent(self, event):
        """ウィンドウを閉じたらセンサー取得を停止し、NVMLも解放する。"""
        self.monitor_manager.close()
        super().closeEvent(event)

    # TODO 共通化
    def _panel_margins(
        self,
        layout,
        left,
        top,
        right,
        bottom,
        space
    ):
        """Layoutの外側余白とWidget間の隙間を設定する"""

        layout.setContentsMargins(
            left,
            top,
            right,
            bottom
        )

        layout.setSpacing(space)
