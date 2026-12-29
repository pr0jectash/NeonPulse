import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env", interpolate=False)

# -----------------------------
# Window
# -----------------------------

WINDOW_WIDTH = 1920
WINDOW_HEIGHT = 720
WINDOW_TITLE = "NeonPulse"

# プロジェクトルートからの相対パス。実行時のカレントディレクトリには依存しない。
APP_ICON_PATH = "assets/icons/app_icon.png"
# packaging/neonpulse.desktopのファイル名（.desktopを除く）と合わせる。
APP_DESKTOP_FILE_NAME = "neonpulse"

# 表示先のQtスクリーン名（例: "HDMI-2"）。空なら設定サイズの画面を優先し、
# 見つからなければメイン画面を使う。起動時はタイトルバーなしで上記の幅・高さを使う。
# QT_QPA_PLATFORM=xcb .venv/bin/python main.py
DISPLAY_SCREEN_NAME = os.getenv("NEONPULSE_SCREEN", "")

# -----------------------------
# Update interval
# -----------------------------

# センサー取得周期
SENSOR_INTERVAL_MS = 1000

# UIアニメーション
ANIMATION_FPS = 24
ANIMATION_INTERVAL_MS = 1000 // ANIMATION_FPS

# 履歴は時間で管理する。60秒より古い値を破棄し、ファイルには保存しない。
HISTORY_SECONDS = 60

# 共通の描画キャッシュの上限。サイズ変更を繰り返しても無制限に増やさない。
DRAW_CACHE_BYTES = 32 * 1024 * 1024

# Pの明滅は共通FPSの何割で更新するか。0.5 = 5割（24fpsなら12fps）。
# 0より大きく1以下で指定する。明るさが変わる途中だけ、この頻度で更新する。
NEON_FLICKER_FPS_RATIO = 0.8

# (目標の明るさ0〜1, そこへ変化する時間ms, 到達後に待つ時間ms)
# 点灯→ゆっくり減光→暗いまま少し待つ→ゆっくり点灯、を繰り返す。
NEON_FLICKER_SEQUENCE = (
    (1.0, 1600, 3200),
    (0.08, 1800, 600),
)

# 空ならループバック以外のインターフェースを合算する。
# VPN等との二重計上を避けたい場合、例: ("enp5s0",) のように対象を指定する。
NETWORK_INTERFACES = ()

# 機器の構成は毎フレーム調べず、30秒ごとに再確認する。速度・容量はセンサー周期で取得。
STORAGE_DISCOVERY_SECONDS = 30
# 青・Read・Write・同時アクセスの色と容量を、この時間で滑らかに切り替える。
STORAGE_TRANSITION_MS = 650
# NVMeをM.2、非回転型をSSD、回転型をHDDとして分類する。
# SATA接続のM.2等はOSから形状を判別できないので、例: {"sda": "M.2"} で上書き可能。
STORAGE_KIND_OVERRIDES = {}

# プロセス情報の取得は共通の1秒周期。変化した横棒だけをこの時間で補間する。
PROCESS_TRANSITION_MS = 650
# コマンド名の取得結果を短期保存する。execによる変更もこの秒数以内に再確認する。
PROCESS_COMMAND_CACHE_SECONDS = 10

# Memoryの外側の円弧と目盛りだけを回す。値と色はCPUと同じ時間追従で補間する。
MEMORY_ROTATION_DEGREES_PER_SECOND = 9.0

# NVMLの機器番号。複数GPUがある場合はnvidia-smiで番号を確認して変更する。
GPU_INDEX = 0
# ドライバー未起動・GPU切断時は、毎秒初期化せずこの間隔で接続を再確認する。
GPU_RETRY_SECONDS = 30
GPU_ROTATION_DEGREES_PER_SECOND = 12.0
# GPUの外リングは使用率0%で82%、100%で100%の半径になる。
GPU_OUTER_MIN_SCALE = .82

# Codexの利用枠。認証はCodexの保存済みログインに任せ、NeonPulseには保存しない。
CHAT_GPT_ENABLED = True
CHAT_GPT_POLL_SECONDS = 300
CHAT_GPT_TIMEOUT_SECONDS = 10
CHAT_GPT_STALE_SECONDS = 900
CHAT_GPT_RETRY_SECONDS = 60
CHAT_GPT_MAX_RETRY_SECONDS = 1800
# 実際の取得が連続でこの回数失敗したら、パネルに保守を促す注意表示を出す。
CHAT_GPT_FAILURE_THRESHOLD = 3
CHAT_GPT_BAR_TRANSITION_MS = 650
CHAT_GPT_DISPLAY_TIMEZONE = "Asia/Tokyo"
# 空ならPATH、続いてVSCode拡張同梱のCodexを探す。明示する場合は実行ファイルのパス。
CHAT_GPT_CODEX_EXECUTABLE = os.getenv("NEONPULSE_CODEX", "")
# 複数の枠がある場合に表示対象とする識別名。他の枠もlimits_by_idに保持する。
CHAT_GPT_LIMIT_ID = "codex"
