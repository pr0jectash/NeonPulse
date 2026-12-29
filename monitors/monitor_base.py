"""取得処理の共通基底。累積値の基準更新をGUIと独立して管理する。"""

from abc import ABC, abstractmethod
import math


class MonitorBase(ABC):
    def __init__(self):
        """測定対象ごとの前回値を保存する。温度などの実測値はここへ通さない。"""
        self._baselines = {}

    @abstractmethod
    def read(self) -> dict:
        """各Monitorが現在値を取得する。返すdictの内容は子クラスが決める。"""
        raise NotImplementedError

    def counter_deltas(self, key, counters):
        """累積値の差分を返す。初回は基準だけ作り、Noneを返す。

        前回1000→今回200なら差分0とし、基準を200に更新する。
        次回250なら差分50。他の項目の差分は、その項目自身の基準で計算する。
        """
        current = dict(counters)
        if not current or any(not math.isfinite(value) for value in current.values()):
            self._baselines.pop(key, None)
            return None
        previous = self._baselines.get(key)
        # 通常・リセット時とも、今回の累積値を次回の基準にする。
        # intのまま保持し、大きなバイト数をfloatへ変換して精度を落とさない。
        self._baselines[key] = current
        if previous is None or previous.keys() != current.keys():
            return None
        return {field: max(0, value - previous[field]) for field, value in current.items()}

    def retain_baselines(self, keys):
        """消えたCPUや接続機器の基準を捨てる。再登場時は初回として測定する。"""
        self._baselines = {key: value for key, value in self._baselines.items() if key in keys}

    def reset_baselines(self):
        """取得失敗時などに基準を消す。次回は古い値との比較を行わない。"""
        self._baselines.clear()
