"""独自プロセス名の設定。変更後はNeonPulseを再起動する。

matchは実行ファイル・Pythonスクリプト/モジュールに対するglobパターン。
* は任意の文字列。上から最初に一致したlabelを表示する。
引数全体を照合しないので、設定ファイル名等に偶然一致しても独自名にはしない。
"""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env", interpolate=False)


def custom_labels(value):
    """1行につきパターン=表示名。空行や不完全な行は読み飛ばす。"""
    for line in value.splitlines():
        pattern, _, label = line.partition("=")
        if pattern.strip() and label.strip():
            yield {"match": pattern.strip(), "label": label.strip()}


PROCESS_LABELS = (
    *custom_labels(os.getenv("NEONPULSE_PROCESS_LABELS", "")),
    {"match": "*blender*", "label": "BLENDER"},
    {"match": "*postgres*", "label": "POSTGRESQL"},
)
