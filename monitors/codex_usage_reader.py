"""公式Codex app-serverとの通信。認証ファイルやトークンを直接扱わない。"""

import json
import os
from pathlib import Path
import platform
import selectors
import shutil
import subprocess
import threading
import time


class CodexUsageError(Exception):
    """秘密情報を含むサーバー応答を外へ渡さず、エラーの種類だけ伝える。"""

    def __init__(self, status):
        """UIへ渡せる状態名だけを保持し、サーバーの生のエラーは保存しない。"""
        super().__init__(status)
        self.status = status


def find_codex(executable=""):
    """明示パス、PATH、VSCode拡張の順で探す。拡張のバージョンを固定しない。"""
    if executable:
        found = shutil.which(str(Path(executable).expanduser()))
        if found:
            return found
        raise CodexUsageError("CLI_NOT_FOUND")
    found = shutil.which("codex")
    if found:
        return found
    architecture = {"x86_64": "linux-x86_64", "aarch64": "linux-aarch64"}.get(platform.machine())
    candidates = []
    if platform.system() == "Linux" and architecture:
        for directory in (".vscode", ".vscode-insiders"):
            candidates.extend((Path.home() / directory / "extensions").glob(
                f"openai.chatgpt-*/bin/{architecture}/codex"))
    candidates = [path for path in candidates if path.is_file() and os.access(path, os.X_OK)]
    if candidates:
        return str(max(candidates, key=lambda path: path.stat().st_mtime))
    raise CodexUsageError("CLI_NOT_FOUND")


class CodexUsageReader:
    def __init__(self, executable="", timeout=10):
        """接続は最初のreadで作る。同じプロセスを次回の取得にも使う。"""
        self.executable, self.timeout = executable, max(.1, timeout)
        self.version = None
        self._process = None
        self._lock = threading.Lock()
        self._buffer = b""
        self._request_id = 0
        self._cancelled = False

    def _spawn(self, command):
        """終了要求とプロセス生成を同じロックで守り、中止後に新しく起動しない。"""
        with self._lock:
            if self._cancelled:
                raise CodexUsageError("CANCELLED")
            self._process = subprocess.Popen(command, stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
            self._buffer = b""
            return self._process

    def _start(self):
        """Codexを起動して初期化する。会話・推論・ログイン操作は開始しない。"""
        binary = find_codex(self.executable)
        if self.version is None:
            process = self._spawn([binary, "--version"])
            output, _ = process.communicate(timeout=self.timeout)
            self.version = output.decode("utf-8", errors="replace").strip()[:128]
            self._disconnect()
        self._spawn([binary, "app-server", "--listen", "stdio://"])
        self._request("initialize", {"clientInfo": {
            "name": "neonpulse_usage_monitor", "title": "NeonPulse", "version": "1.0.0",
        }})
        self._send({"method": "initialized", "params": {}})

    def _send(self, message):
        """JSONを1行ずつ送る。シェルを通さず、標準入力だけを使う。"""
        process = self._process
        if process is None or process.poll() is not None:
            raise CodexUsageError("CONNECTION_ERROR")
        process.stdin.write((json.dumps(message) + "\n").encode())
        return process

    def _line(self, process, deadline):
        """期限内に1行受け取る。無応答や巨大な応答で待ち続けない。"""
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            while b"\n" not in self._buffer:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not selector.select(remaining):
                    raise CodexUsageError("TIMEOUT")
                chunk = os.read(process.stdout.fileno(), 65536)
                if not chunk:
                    raise CodexUsageError("CONNECTION_ERROR")
                self._buffer += chunk
                if len(self._buffer) > 1024 * 1024:
                    raise CodexUsageError("UNSUPPORTED_SCHEMA")
        line, self._buffer = self._buffer.split(b"\n", 1)
        return line

    def _request(self, method, params=None):
        """通知を読み飛ばし、自分のリクエストIDに対応する応答を待つ。"""
        self._request_id += 1
        request_id = self._request_id
        process = self._send({"method": method, "id": request_id, "params": params})
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            message = json.loads(self._line(process, deadline))
            if not isinstance(message, dict):
                raise CodexUsageError("UNSUPPORTED_SCHEMA")
            if "method" in message:
                # 外部トークンの供給など、この読み取り専用クライアントが扱えない要求。
                if "id" in message:
                    self._send({"id": message["id"], "error": {
                        "code": -32601, "message": "Unsupported client request",
                    }})
                continue
            if message.get("id") != request_id:
                continue
            if "error" in message:
                error = message["error"]
                code = error.get("code") if isinstance(error, dict) else None
                description = str(error.get("message", "")).lower() if isinstance(error, dict) else ""
                if code == -32601:
                    raise CodexUsageError("UNSUPPORTED_SCHEMA")
                if code in (401, 403) or any(word in description for word in (
                    "unauthorized", "authentication", "not authenticated", "not logged", "sign in",
                    "login required", "invalid_grant", "refresh token", "401",
                )):
                    raise CodexUsageError("AUTH_REQUIRED")
                raise CodexUsageError("CONNECTION_ERROR")
            result = message.get("result")
            if not isinstance(result, dict):
                raise CodexUsageError("UNSUPPORTED_SCHEMA")
            return result
        raise CodexUsageError("TIMEOUT")

    def read(self):
        """保存済みアカウントを確認し、利用枠だけ取得する。メール等は返さない。"""
        try:
            if self._cancelled:
                raise CodexUsageError("CANCELLED")
            if self._process is None or self._process.poll() is not None:
                self._start()
            account = self._request("account/read", {"refreshToken": False}).get("account")
            if account is None:
                raise CodexUsageError("AUTH_REQUIRED")
            if not isinstance(account, dict) or not isinstance(account.get("type"), str):
                raise CodexUsageError("UNSUPPORTED_SCHEMA")
            if account["type"] not in ("chatgpt", "chatgptAuthTokens", "agentIdentity", "personalAccessToken"):
                raise CodexUsageError("UNSUPPORTED_AUTH")
            result = self._request("account/rateLimits/read")
            # アカウント変更を検出するためだけの内部ID。UIに個人情報は渡さない。
            identity = result.get("accountId") or account.get("email")
            return result, identity
        except CodexUsageError:
            self._disconnect()
            if self._cancelled:
                raise CodexUsageError("CANCELLED") from None
            raise
        except subprocess.TimeoutExpired:
            self._disconnect()
            raise CodexUsageError("CANCELLED" if self._cancelled else "TIMEOUT") from None
        except (json.JSONDecodeError, UnicodeError, ValueError, TypeError):
            self._disconnect()
            raise CodexUsageError("CANCELLED" if self._cancelled else "UNSUPPORTED_SCHEMA") from None
        except OSError:
            self._disconnect()
            raise CodexUsageError("CANCELLED" if self._cancelled else "CONNECTION_ERROR") from None

    def _disconnect(self):
        """接続だけを回収する。通常の通信エラーでは次回の再接続を許す。"""
        with self._lock:
            process, self._process = self._process, None
        if process is None:
            return
        if process.poll() is None:
            try:
                process.terminate()
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=.5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=.5)
        process.stdin.close()
        process.stdout.close()

    def resume(self):
        """Coreが一時停止から再開するとき、次回の接続を許可する。"""
        with self._lock:
            self._cancelled = False

    def close(self):
        """通信を中止し、終了処理と競合したプロセス生成も防ぐ。"""
        with self._lock:
            self._cancelled = True
        self._disconnect()
