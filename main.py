import sys
from pathlib import Path
from logger import setup_logging

def main():
    """Qtを起動し、configで選んだモニターへ設定サイズの枠なし画面を表示する。Escで終了。"""

    # QtやPanelの読み込み中のエラーも記録できるよう、先にロガーを準備する。
    log_path = setup_logging()

    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from panels.main_window import MainWindow
    from config.settings import APP_DESKTOP_FILE_NAME, APP_ICON_PATH, WINDOW_TITLE
    from logger.watchdog import GuiWatchdog

    app = QApplication(sys.argv)

    # OSにアプリ名・メニュー登録名・アイコンを伝える。Windowを作る前に設定する。
    app.setApplicationName(WINDOW_TITLE)
    app.setApplicationDisplayName(WINDOW_TITLE)
    app.setDesktopFileName(APP_DESKTOP_FILE_NAME)
    # main.pyの場所を基準にして、別のディレクトリから起動しても画像を読めるようにする。
    icon_path = Path(__file__).resolve().parent / APP_ICON_PATH
    app.setWindowIcon(QIcon(str(icon_path)))

    watchdog = GuiWatchdog(app, log_directory=log_path.parent if log_path else None)
    watchdog.start()
    app.aboutToQuit.connect(watchdog.stop)

    # Qtのイベントループを開始。
    #
    # ここから、
    #
    # ・マウス操作
    # ・画面描画
    # ・QTimer
    # ・キーボード入力
    #
    # などをQtが処理し続ける。
    try:
        window = MainWindow()
        watchdog.set_status_provider(lambda: (
            f"visible={window.isVisible()} minimized={window.isMinimized()} "
            f"sensor_timer_active={window.monitor_manager.timer.isActive()}"
        ))
        window.show_on_monitor()
        sys.exit(app.exec())
    finally:
        watchdog.stop()

if __name__ == "__main__":
    main()
