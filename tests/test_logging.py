"""別プロセスで実際の例外フック・Qt Timer・ログ上限を検証する。"""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class LoggingTests(unittest.TestCase):
    def run_script(self, directory, code):
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
        env["PYTHONPATH"] = str(PROJECT_ROOT)
        return subprocess.run(
            [sys.executable, "-c", textwrap.dedent(code), str(directory)],
            cwd=directory, env=env, capture_output=True, text=True, timeout=15,
        )

    def read_log(self, directory):
        return (Path(directory) / "logs" / "neonpulse.log").read_text(encoding="utf-8")

    def test_unhandled_exception_records_traceback_and_runtime_context(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_script(directory, """
                from pathlib import Path
                import sys
                from logger import setup_logging
                setup_logging(Path(sys.argv[1]) / 'logs')
                raise TypeError('履歴生成エラー')
            """)
            self.assertNotEqual(result.returncode, 0)
            log = self.read_log(directory)
            for expected in ("TypeError: 履歴生成エラー", "Traceback", "uptime=",
                             "rss=", "threads=", "Python=", "PySide6=", "pid="):
                self.assertIn(expected, log)
            self.assertIn("TypeError: 履歴生成エラー", result.stderr)

    def test_repeated_qt_timer_monitor_errors_are_recorded(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_script(directory, """
                from pathlib import Path
                import sys
                from unittest.mock import patch
                from logger import setup_logging
                setup_logging(Path(sys.argv[1]) / 'logs')
                import tests
                from PySide6.QtCore import QTimer
                from PySide6.QtWidgets import QApplication
                from core.monitor_manager import MonitorManager
                app = QApplication([])
                manager = MonitorManager()
                with patch.object(manager.cpu_monitor, 'read', return_value={'usage': 50}), \\
                     patch.object(manager.cpu_history, 'append', side_effect=TypeError('history-test-error')):
                    QTimer.singleShot(0, manager.update_all)
                    QTimer.singleShot(5, manager.update_all)
                    QTimer.singleShot(30, app.quit)
                    app.exec()
                manager.close()
            """)
            self.assertEqual(result.returncode, 0, result.stderr)
            log = self.read_log(directory)
            self.assertEqual(log.count("TypeError: history-test-error"), 2)
            self.assertIn("monitor_manager.py", log)

    def test_thread_exception_and_explicit_logging(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_script(directory, """
                from pathlib import Path
                import logging
                import sys
                import threading
                from logger import setup_logging
                setup_logging(Path(sys.argv[1]) / 'logs')
                def fail():
                    raise RuntimeError('worker-test-error')
                thread = threading.Thread(target=fail, name='test-worker')
                thread.start()
                thread.join()
                try:
                    raise ValueError('handled-test-error')
                except ValueError:
                    logging.getLogger('neonpulse.test').exception('handled failure')
            """)
            self.assertEqual(result.returncode, 0, result.stderr)
            log = self.read_log(directory)
            self.assertIn("RuntimeError: worker-test-error", log)
            self.assertIn("thread=test-worker", log)
            self.assertIn("ValueError: handled-test-error", log)

    def test_rotation_and_repeated_setup_do_not_duplicate_handlers(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_script(directory, """
                from pathlib import Path
                import logging
                import sys
                import logger
                logger.LOG_MAX_BYTES = 512
                directory = Path(sys.argv[1]) / 'logs'
                first = logger.setup_logging(directory)
                assert logger.setup_logging(directory) == first
                log = logging.getLogger('neonpulse.test')
                for i in range(20):
                    log.error('rotation-%s %s', i, 'x' * 120)
                log.error('latest-error-marker')
            """)
            self.assertEqual(result.returncode, 0, result.stderr)
            files = sorted(p.name for p in (Path(directory) / "logs").iterdir())
            self.assertEqual(files, ["neonpulse.log", "neonpulse.log.1",
                                     "neonpulse.log.2", "neonpulse.log.3"])
            self.assertEqual(self.read_log(directory).count("latest-error-marker"), 1)

    def test_log_directory_failure_does_not_abort_startup(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_script(directory, """
                from pathlib import Path
                import sys
                from logger import setup_logging
                blocked = Path(sys.argv[1]) / 'blocked'
                blocked.write_text('file')
                assert setup_logging(blocked / 'logs') is None
                print('continued')
            """)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("continued", result.stdout)
            self.assertIn("ログファイルを開けません", result.stderr)

    def test_watchdog_records_gui_stall_health_and_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_script(directory, """
                from pathlib import Path
                import sys
                import time
                from logger import setup_logging
                directory = Path(sys.argv[1]) / 'logs'
                setup_logging(directory)
                from PySide6.QtCore import QTimer
                from PySide6.QtWidgets import QApplication
                from logger.watchdog import GuiWatchdog
                app = QApplication([])
                watchdog = GuiWatchdog(app, log_directory=directory, stall_seconds=.3,
                                       health_seconds=.1, heartbeat_ms=20, check_seconds=.02)
                watchdog.set_status_provider(lambda: 'test-state')
                watchdog.start()
                def block_gui():
                    time.sleep(.8)
                QTimer.singleShot(100, block_gui)
                QTimer.singleShot(1200, app.quit)
                app.aboutToQuit.connect(watchdog.stop)
                app.exec()
                watchdog.stop()
            """)
            self.assertEqual(result.returncode, 0, result.stderr)
            log = self.read_log(directory)
            self.assertEqual(log.count("GUI unresponsive:"), 1)
            self.assertIn("GUI recovered", log)
            self.assertIn("Health:", log)
            self.assertIn("last_state=[test-state]", log)
            self.assertEqual(log.count("Application stopped"), 1)
            stacks = (Path(directory) / "logs/neonpulse-stacks.log").read_text()
            self.assertEqual(stacks.count("Timeout"), 1)
            self.assertIn("block_gui", stacks)
            self.assertIn("pid=", stacks)

    @unittest.skipUnless(sys.platform == "linux", "LinuxのGIL保持中のC呼び出しを使う")
    def test_watchdog_captures_stack_while_gil_is_held(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_script(directory, """
                import ctypes
                from pathlib import Path
                import sys
                from logger import setup_logging
                directory = Path(sys.argv[1]) / 'logs'
                setup_logging(directory)
                from PySide6.QtCore import QTimer
                from PySide6.QtWidgets import QApplication
                from logger.watchdog import GuiWatchdog
                app = QApplication([])
                watchdog = GuiWatchdog(app, log_directory=directory, stall_seconds=.3,
                                       heartbeat_ms=20, check_seconds=.02)
                watchdog.start()
                # PyDLLは呼び出し中にGILを解放しない。
                library = ctypes.PyDLL(None)
                library.usleep.argtypes = [ctypes.c_uint]
                library.usleep.restype = ctypes.c_int
                def hold_gil():
                    library.usleep(800_000)
                QTimer.singleShot(100, hold_gil)
                QTimer.singleShot(1100, app.quit)
                app.aboutToQuit.connect(watchdog.stop)
                app.exec()
            """)
            self.assertEqual(result.returncode, 0, result.stderr)
            stacks = (Path(directory) / "logs/neonpulse-stacks.log").read_text()
            self.assertIn("Timeout", stacks)
            self.assertIn("hold_gil", stacks)

    @unittest.skipUnless(sys.platform == "linux", "コアダンプを無効にしてSIGABRTを検証する")
    def test_watchdog_records_native_abort(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_script(directory, """
                import os
                from pathlib import Path
                import resource
                import sys
                from logger import setup_logging
                directory = Path(sys.argv[1]) / 'logs'
                setup_logging(directory)
                from PySide6.QtWidgets import QApplication
                from logger.watchdog import GuiWatchdog
                resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
                app = QApplication([])
                watchdog = GuiWatchdog(app, log_directory=directory)
                watchdog.start()
                os.abort()
            """)
            self.assertLess(result.returncode, 0)
            stacks = (Path(directory) / "logs/neonpulse-stacks.log").read_text()
            self.assertIn("Fatal Python error: Aborted", stacks)

    def test_watchdog_rotates_stacks_and_cancels_timeout_on_shutdown(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_script(directory, """
                from pathlib import Path
                import sys
                import time
                from logger import setup_logging
                directory = Path(sys.argv[1]) / 'logs'
                setup_logging(directory)
                from PySide6.QtWidgets import QApplication
                import logger.watchdog as module
                module.LOG_MAX_BYTES = 512
                path = directory / 'neonpulse-stacks.log'
                path.write_text('previous-stack-marker' + 'x' * 600)
                app = QApplication([])
                watchdog = module.GuiWatchdog(app, log_directory=directory, stall_seconds=.3)
                watchdog.start()
                watchdog.stop()
                before = path.read_text()
                time.sleep(.5)
                assert path.read_text() == before
                assert 'previous-stack-marker' in path.with_suffix('.log.1').read_text()
            """)
            self.assertEqual(result.returncode, 0, result.stderr)
