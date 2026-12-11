"""Load .env (if present) so the app runs the same on Windows, macOS and Linux without shell tricks."""
import os
from pathlib import Path

_env = Path(__file__).resolve().parent.parent / ".env"
if _env.exists():
    # utf-8-sig: Windows Notepad may save .env with a byte-order mark; \r\n line endings are handled by splitlines()
    for _line in _env.read_text(encoding="utf-8-sig").splitlines():
        if "=" in _line and not _line.lstrip().startswith("#"):
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))
