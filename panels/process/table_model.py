"""プロセス一覧の表示用モデル。取得は行わず、最新のスナップショットを保持する。"""

import math

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt


class ProcessTableModel(QAbstractTableModel):
    HEADERS = ("PROCESS NAME", "PID", "CPU %", "RAM %")

    def __init__(self, parent=None):
        """実測値・補間開始値・現在表示値をPIDと起動時刻の組で管理する。"""
        super().__init__(parent)
        self.rows = []
        self._display = {}
        self._starts = {}
        self._targets = {}

    def rowCount(self, parent=QModelIndex()):
        """取得したプロセス数をQtの表に知らせる。子階層は持たない。"""
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        """名前・PID・CPU・RAMの4列をQtへ知らせる。"""
        return 0 if parent.isValid() else 4

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        """ネオンヘッダーへ表示する文字を返す。"""
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole and 0 <= section < 4:
            return self.HEADERS[section]
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        """セルの表示文字・実測値・補間値・安全なTooltipを役割ごとに返す。"""
        if not index.isValid() or not 0 <= index.row() < len(self.rows):
            return None
        row, column = self.rows[index.row()], index.column()
        identity = row["identity"]
        if role == Qt.ItemDataRole.DisplayRole:
            return row["display_name"] if column == 0 else str(row["pid"]) if column == 1 else None
        if role == Qt.ItemDataRole.BackgroundRole:
            return "#071015" if index.row() % 2 == 0 else "#050A0E"
        if role == Qt.ItemDataRole.ToolTipRole:
            ram = row.get("ram_bytes")
            amount = f"{ram / 1024**2:.1f} MiB RSS" if ram is not None else "RSS unavailable"
            return f"{row.get('command', row['display_name'])}\nPID {row['pid']} · {amount}"
        if column in (2, 3):
            item = column - 2
            if role == Qt.ItemDataRole.UserRole:
                return self._targets[identity][item]
            if role == Qt.ItemDataRole.UserRole + 1:
                return self._display[identity][item]
        if column == 0 and role == Qt.ItemDataRole.UserRole:
            ram = row.get("ram_bytes")
            amount = f"{ram / 1024**2:.0f} MiB RSS" if ram is not None else "RSS —"
            return ("● ONLINE · " if row.get("custom_name") else "") + amount
        return None

    def flags(self, index):
        """一覧は読み取り専用。プロセス操作やセル編集は行わない。"""
        return Qt.ItemFlag.ItemIsEnabled if index.isValid() else Qt.ItemFlag.NoItemFlags

    def set_snapshot(self, rows):
        """RAM降順の実測一覧を保持する。同じプロセスの補間値は並び替え後も引き継ぐ。"""
        rows = [dict(row) for row in rows]
        targets, starts = {}, {}
        for row in rows:
            values = tuple(row.get(field) for field in ("cpu_percent", "ram_percent"))
            values = tuple(max(0, min(100, value)) if value is not None and math.isfinite(value) else None for value in values)
            identity = row["identity"]
            targets[identity] = values
            starts[identity] = tuple(self._display.get(identity, (0, 0)))
        old_order = [row["identity"] for row in self.rows]
        new_order = [row["identity"] for row in rows]
        reset = old_order != new_order
        if reset:
            self.beginResetModel()
        self.rows, self._targets, self._starts = rows, targets, starts
        self._display = {key: list(value) for key, value in starts.items()}
        # 欠測値は棒を空にする。前の測定値を、取得できた値として表示しない。
        for key, values in targets.items():
            for item, value in enumerate(values):
                if value is None:
                    self._display[key][item] = 0
                    self._starts[key] = tuple(self._display[key])
        if reset:
            self.endResetModel()
        elif rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(rows) - 1, 3))
        return reset

    def is_changing(self):
        """有効な目標と現在の棒に差があるときだけ補間を要求する。"""
        return any(target is not None and abs(target - self._display[key][item]) > .001
                   for key, values in self._targets.items() for item, target in enumerate(values))

    def advance(self, blend):
        """全行の補間値を軽い数値計算で更新する。描画する行はViewが決める。"""
        for key, values in self._targets.items():
            for item, target in enumerate(values):
                if target is not None:
                    start = self._starts[key][item]
                    self._display[key][item] = start + (target - start) * blend
