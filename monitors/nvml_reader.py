"""NVIDIAドライバーのNVMLを、Python標準のctypesで読み取る小さな窓口。

追加のPythonパッケージや、毎秒のnvidia-smiプロセス起動は不要。
ABIの参照: https://docs.nvidia.com/deploy/nvml-api/latest/api/group__nvmlDeviceQueries.html
NVML特有のポインター処理をここに隔離し、GpuMonitorには通常のdictだけ返す。
"""

import ctypes as ct


class NvmlError(RuntimeError):
    def __init__(self, code):
        """NVMLのエラー番号を保持し、未対応とGPU切断を区別できるようにする。"""
        self.code = code
        super().__init__(f"NVML error {code}")


class _Utilization(ct.Structure):
    """nvmlUtilization_t: GPU稼働率とメモリーアクセス稼働率。容量使用率とは別。"""
    _fields_ = [("gpu", ct.c_uint), ("memory", ct.c_uint)]


class _Memory(ct.Structure):
    """nvmlMemory_tのABI順序はtotal → free → used。単位はバイト。"""
    _fields_ = [("total", ct.c_ulonglong), ("free", ct.c_ulonglong), ("used", ct.c_ulonglong)]


class NvmlReader:
    def __init__(self, index):
        """ライブラリ・機器ハンドルを一度だけ開き、名前も一度だけ取得する。"""
        self._initialized = False
        self._lib = ct.CDLL("libnvidia-ml.so.1")
        self._init = self._bind("nvmlInit_v2", [])
        self._shutdown = self._bind("nvmlShutdown", [])
        self._handle = self._bind("nvmlDeviceGetHandleByIndex_v2", [ct.c_uint, ct.POINTER(ct.c_void_p)])
        self._name = self._bind("nvmlDeviceGetName", [ct.c_void_p, ct.POINTER(ct.c_char), ct.c_uint])
        self._utilization = self._bind("nvmlDeviceGetUtilizationRates", [ct.c_void_p, ct.POINTER(_Utilization)])
        self._memory = self._bind("nvmlDeviceGetMemoryInfo", [ct.c_void_p, ct.POINTER(_Memory)])
        self._temperature = self._bind("nvmlDeviceGetTemperature", [ct.c_void_p, ct.c_uint, ct.POINTER(ct.c_uint)])
        self._clock = self._bind("nvmlDeviceGetClockInfo", [ct.c_void_p, ct.c_uint, ct.POINTER(ct.c_uint)])
        result = self._init()
        if not self._check(result):
            raise NvmlError(result)
        self._initialized = True
        try:
            self.device = ct.c_void_p()
            result = self._handle(index, ct.byref(self.device))
            if not self._check(result):
                raise NvmlError(result)
            name = ct.create_string_buffer(128)
            result = self._name(self.device, name, len(name))
            self.name = name.value.decode("utf-8", errors="replace") if self._check(result) else None
        except Exception:
            self.close()
            raise

    def _bind(self, name, arguments):
        """C関数の引数・戻り値を明示し、64bitの機器ポインターを安全に扱う。"""
        function = getattr(self._lib, name)
        function.argtypes, function.restype = arguments, ct.c_int
        return function

    @staticmethod
    def _check(result):
        """成功はTrue、未対応・権限不足はFalse、機器切断等は例外にする。"""
        if result == 0:
            return True
        if result in (3, 4):  # NVML_ERROR_NOT_SUPPORTED / NVML_ERROR_NO_PERMISSION
            return False
        raise NvmlError(result)

    def read(self):
        """GPU使用率・温度・Graphicsクロック・VRAM容量を取得する。未対応項目はNone。"""
        utilization, memory = _Utilization(), _Memory()
        temperature, clock = ct.c_uint(), ct.c_uint()
        has_usage = self._check(self._utilization(self.device, ct.byref(utilization)))
        has_memory = self._check(self._memory(self.device, ct.byref(memory)))
        # NVML_TEMPERATURE_GPUとNVML_CLOCK_GRAPHICSはどちらも列挙値0。
        has_temperature = self._check(self._temperature(self.device, 0, ct.byref(temperature)))
        has_clock = self._check(self._clock(self.device, 0, ct.byref(clock)))
        return {"name": self.name, "usage": utilization.gpu if has_usage else None,
                "temperature": temperature.value if has_temperature else None,
                "frequency_mhz": clock.value if has_clock else None,
                "vram_total_bytes": memory.total if has_memory else None,
                "vram_used_bytes": memory.used if has_memory else None}

    def close(self):
        """NVMLの初期化を解放する。閉じた後に再度呼ばれても何もしない。"""
        if self._initialized:
            self._shutdown()
            self._initialized = False

    def __del__(self):
        """独立して使う場合の解放漏れも防ぐ。通常のアプリ終了ではcloseを明示的に呼ぶ。"""
        if getattr(self, "_initialized", False):
            self.close()
