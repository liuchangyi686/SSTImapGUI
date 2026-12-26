"""Headless worker for SSTImap 1.4 used by the graphical front-end.

The GUI starts its own executable as ``--cli <sstimap arguments>``.  The
windowed (GUI subsystem) frozen build re-attaches inherited stdio handles so
SSTImap logging and the interactive cmd.Cmd prompt work through pipes.
"""
from __future__ import annotations

import builtins
import os
import runpy
import sys
import traceback

# Imported eagerly so PyInstaller's static analysis bundles SSTImap's third-party runtime deps.
import requests  # noqa: F401
import urllib3  # noqa: F401
import mechanize  # noqa: F401
from mechanize._form import parse_forms  # noqa: F401
import html5lib  # noqa: F401
from html5lib import parse as _html5lib_parse  # noqa: F401

if not hasattr(builtins, "exit"):
    builtins.exit = sys.exit


def resource_base() -> str:
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def vendor_dir() -> str:
    return os.path.join(resource_base(), "vendor", "SSTImap-1.4")


def _writable(path: str) -> bool:
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, ".write_test")
        with open(probe, "w", encoding="utf-8") as fh:
            fh.write("ok")
        os.remove(probe)
        return True
    except Exception:
        return False


def sstimap_home() -> str:
    """Writable directory for SSTImap logs/saved state."""
    override = os.environ.get("SSTIMAP_HOME")
    if override:
        return override
    candidates = []
    if os.environ.get("LOCALAPPDATA"):
        candidates.append(os.path.join(os.environ["LOCALAPPDATA"], "SSTImapGUI", "sstimap_home"))
    if os.environ.get("APPDATA"):
        candidates.append(os.path.join(os.environ["APPDATA"], "SSTImapGUI", "sstimap_home"))
    try:
        candidates.append(os.path.join(os.path.dirname(sys.executable), "userdata", "sstimap_home"))
    except Exception:
        pass
    import tempfile
    candidates.append(os.path.join(tempfile.gettempdir(), "SSTImapGUI", "sstimap_home"))
    for candidate in candidates:
        if _writable(candidate):
            return candidate
    return candidates[-1]


def _ensure_standard_streams() -> None:
    """Re-attach stdin/stdout/stderr in PyInstaller --windowed builds."""
    if sys.stdin is not None and sys.stdout is not None and sys.stderr is not None:
        return
    try:
        import ctypes
        import msvcrt

        k32 = ctypes.windll.kernel32
        k32.GetStdHandle.restype = ctypes.c_void_p
        invalid = ctypes.c_void_p(-1).value
        specs = ((-10, "stdin", "r", os.O_RDONLY), (-11, "stdout", "w", os.O_WRONLY), (-12, "stderr", "w", os.O_WRONLY))
        for std_id, name, mode, access in specs:
            if getattr(sys, name) is not None:
                continue
            handle = k32.GetStdHandle(std_id)
            if not handle or handle == invalid:
                continue
            try:
                fd = msvcrt.open_osfhandle(int(handle), access | getattr(os, "O_TEXT", 0))
                if mode == "r":
                    stream = os.fdopen(fd, "r", encoding="utf-8", errors="replace", buffering=1)
                else:
                    stream = os.fdopen(fd, "w", encoding="utf-8", errors="replace", buffering=1)
                setattr(sys, name, stream)
            except Exception:
                pass
    except Exception:
        pass


def run_cli(argv) -> int:
    _ensure_standard_streams()
    vendor = vendor_dir()
    script = os.path.join(vendor, "sstimap.py")
    if not os.path.isfile(script):
        print("ERROR: bundled SSTImap engine not found: %s" % script, flush=True)
        return 2
    os.environ["SSTIMAP_GUI"] = "1"
    os.environ["SSTIMAP_HOME"] = sstimap_home()
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    os.environ.setdefault("PYTHONUTF8", "1")
    os.environ.setdefault("PYTHONUNBUFFERED", "1")
    try:
        os.chdir(vendor)
    except Exception:
        pass
    # SSTImap's plugin loader and utils.config expect sys.path[0] to be the project root.
    if vendor in sys.path:
        sys.path.remove(vendor)
    sys.path.insert(0, vendor)
    sys.argv = [script] + list(argv)
    try:
        runpy.run_path(script, run_name="__main__")
    except SystemExit as exc:
        code = exc.code
        if code in (0, None):
            return 0
        return int(code) if isinstance(code, int) else 1
    except KeyboardInterrupt:
        return 130
    except Exception:
        traceback.print_exc()
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli(sys.argv[1:]))
