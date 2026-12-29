from PySide6.QtWidgets import QWidget


class MeterBase(QWidget):
    """すべてのメーターが継承する共通クラス"""

    def __init__(self):
        super().__init__()

        # 現在の値
        self.value = 0.0

    def set_value(self, value: float):
        """値を更新し、再描画を要求する"""

        self.value = max(0.0, min(100.0, value))
        self.update()