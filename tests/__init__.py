"""テストは実アカウントに通信しない。Codexのテストでは偽物のReaderを明示する。"""

from config import settings

settings.CHAT_GPT_ENABLED = False
