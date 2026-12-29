"""Linux用のメニュー登録。--autostart 指定時はログイン時にも起動する。"""
import argparse
import os
from pathlib import Path
import sys

from dotenv import load_dotenv


def desktop_value(path):
    value = str(path)
    if any(c in value for c in "\n\r\t"):
        raise ValueError("パスに改行やタブは使えません")
    return value.replace(chr(92), chr(92) * 2)


def argument(path):
    # Exec の引用と desktop ファイル自体のエスケープを両方行う。
    value = str(path).replace("%", "%%")
    value = desktop_value(value).replace(chr(92), chr(92) * 2)
    for char in ( '"', '$', chr(96)):
        value = value.replace(char, chr(92) * 2 + char)
    return '"' + value + '"'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--autostart", action="store_true")
    args = parser.parse_args()
    base = Path(__file__).resolve().parents[1]
    load_dotenv(base / ".env", interpolate=False)
    root = (base / Path(os.getenv("NEONPULSE_ROOT") or base).expanduser()).resolve()
    python = root / Path(os.getenv("NEONPULSE_PYTHON") or sys.executable).expanduser()
    if not python.is_file() or not os.access(python, os.X_OK) or not (root / "main.py").is_file():
        parser.error(".env のプロジェクトと Python のパスを確認してください")
    template = Path(__file__).with_name("neonpulse.desktop")
    content = template.read_text(encoding="utf-8").replace("@ROOT@", desktop_value(root))
    content = content.replace("@PYTHON@", argument(python)).replace("@MAIN@", argument(root / "main.py"))
    data = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    targets = [data / "applications"]
    if args.autostart:
        targets.append(Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart")
    for directory in targets:
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / template.name
        target.write_text(content, encoding="utf-8")
        print(target)


if __name__ == "__main__":
    main()
