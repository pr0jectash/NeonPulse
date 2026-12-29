"""GUIに依存しないプロセス名の照合と、パス・セッション名を省く表示整形。"""

from fnmatch import fnmatchcase
from pathlib import PurePosixPath
import re

from config.process_labels import PROCESS_LABELS


def application_command(cmdline):
    """実行ファイルとスクリプト/モジュールだけを照合対象にする。インラインコードは除く。"""
    if not cmdline:
        return ""
    executable = PurePosixPath(cmdline[0]).name
    if executable.startswith(("python", "pypy")) or executable in ("node", "ruby", "bash", "sh", "zsh"):
        skip = False
        for arg in cmdline[1:]:
            if skip:
                skip = False
                continue
            if arg in ("-c", "-e", "--eval"):
                break
            if arg in ("-W", "-X"):
                skip = True
                continue
            if not arg.startswith("-"):
                return executable + " " + arg
    return executable


def _short_path(match):
    """絶対パスを末尾の名前へ縮める。ホームそのものならユーザー名を出さず~にする。"""
    path = match.group(0)
    if re.fullmatch(r"/home/[^/]+/?|/root/?|~/?", path):
        return "~"
    compact = re.sub(r"^/home/[^/]+/|^/root/|^~/", "", path)
    short = PurePosixPath(compact)
    # main.pyだけでは見分けにくいため、ホーム名を除いたプロジェクト名を残す。
    if short.name in ("main.py", "app.py", "__main__.py"):
        parent = short.parent.parent if short.parent.name in ("src", "bin") else short.parent
        if parent.name:
            return parent.name + "/" + short.name
    return short.name or "/"


def compact_command(cmdline, fallback="PROCESS"):
    """cmdlineを表示用にする。絶対パス・user@host・制御文字・コード本文を省く。"""
    if not cmdline:
        cmdline = [fallback]
    tokens = []
    executable = PurePosixPath(cmdline[0]).name
    hidden_next = False
    sensitive = {"--password", "--token", "--api-key", "--apikey", "--secret", "--access-token", "--authorization"}
    for index, token in enumerate(cmdline):
        if hidden_next:
            tokens.append("[hidden]")
            hidden_next = False
            continue
        option = str(token).split("=", 1)[0].lower().replace("_", "-")
        if option in sensitive:
            tokens.append(option + "=[hidden]" if "=" in str(token) else option)
            hidden_next = "=" not in str(token)
            continue
        if index and cmdline[index - 1] in ("-c", "-e", "--eval") and executable.startswith(
                ("python", "pypy", "node", "ruby", "bash", "sh", "zsh")):
            tokens.append("[inline]")
            continue
        text = re.sub(r"[\x00-\x1f\x7f]", " ", str(token))
        text = re.sub(r"(?<![\w:/])(?:~/|/)[^\s'\"<>|;]+", _short_path, text)
        text = re.sub(r"\b[\w.-]+@[\w.-]+\b", "[session]", text)
        tokens.append(text[:120] + ("…" if len(text) > 120 else ""))
    result = " ".join(tokens).strip() or "PROCESS"
    return result[:512] + ("…" if len(result) > 512 else "")


def process_display_name(cmdline, fallback="PROCESS", rules=PROCESS_LABELS):
    """独自名を先に照合する。未設定の場合は整形したcmdlineを表示する。"""
    command = application_command(cmdline)
    safe = compact_command(cmdline, fallback)
    for rule in rules:
        pattern, label = rule.get("match"), rule.get("label")
        if pattern and label and command and fnmatchcase(command.casefold(), pattern.casefold()):
            return {"display_name": label, "custom_name": True, "command": safe}
    return {"display_name": safe, "custom_name": False, "command": safe}
