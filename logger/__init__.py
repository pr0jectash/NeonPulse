"""アプリ全体のエラーログと未処理例外の記録。"""

from importlib.metadata import PackageNotFoundError, version
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import platform
import sys
import threading
import time


LOG_DIRECTORY = Path(__file__).resolve().parent.parent / "logs"
LOG_MAX_BYTES = 2 * 1024 * 1024
LOG_BACKUP_COUNT = 3

_logger = logging.getLogger("neonpulse")
_handler = None
_started_at = time.monotonic()


def _runtime_context():
    """診断情報の取得に失敗しても、元の例外は記録する。"""
    uptime = time.monotonic() - _started_at
    try:
        import psutil

        process = psutil.Process()
        rss = process.memory_info().rss / (1024 * 1024)
        return f"uptime={uptime:.1f}s rss={rss:.1f}MiB threads={process.num_threads()}"
    except Exception:
        return f"uptime={uptime:.1f}s memory=unavailable"


def _handle_exception(exc_type, exc_value, traceback):
    """Qtのコールバックから届く例外も保存し、従来どおりコンソールへ出す。"""
    if not issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
        _logger.error("Unhandled exception (%s)", _runtime_context(),
                      exc_info=(exc_type, exc_value, traceback))
    sys.__excepthook__(exc_type, exc_value, traceback)


def _handle_thread_exception(args):
    """threading.Thread内の例外にも同じ保存先を使う。"""
    if not issubclass(args.exc_type, (KeyboardInterrupt, SystemExit)):
        _logger.error("Unhandled thread exception (%s)", _runtime_context(),
                      exc_info=(args.exc_type, args.exc_value, args.exc_traceback))
    threading.__excepthook__(args)


def setup_logging(log_directory=None):
    """起動時に一度だけ呼ぶ。保存先はカレントディレクトリに依存しない。"""
    global _handler, _started_at
    if _handler is not None:
        return Path(_handler.baseFilename)

    directory = Path(log_directory) if log_directory is not None else LOG_DIRECTORY
    try:
        directory.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            directory / "neonpulse.log", maxBytes=LOG_MAX_BYTES,
            backupCount=LOG_BACKUP_COUNT, encoding="utf-8",
        )
    except OSError as error:
        print(f"NeonPulse: ログファイルを開けません: {error}", file=sys.stderr)
        return None

    handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s pid=%(process)d thread=%(threadName)s "
        "%(name)s: %(message)s", datefmt="%Y-%m-%dT%H:%M:%S%z",
    ))
    root = logging.getLogger()
    root.setLevel(logging.ERROR)
    root.addHandler(handler)
    _logger.setLevel(logging.INFO)
    _handler = handler
    _started_at = time.monotonic()
    sys.excepthook = _handle_exception
    threading.excepthook = _handle_thread_exception

    versions = []
    for name in ("PySide6", "shiboken6", "psutil"):
        try:
            versions.append(f"{name}={version(name)}")
        except PackageNotFoundError:
            versions.append(f"{name}=not-installed")
    _logger.info("Application started: Python=%s executable=%s platform=%s %s",
                 sys.version.replace("\n", " "), sys.executable, platform.platform(),
                 " ".join(versions))
    return Path(handler.baseFilename)
