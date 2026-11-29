"""
ui.py — Terminal UI helpers
Warna ANSI, header, section, spinner, ok/warn/err/info

Alias tersedia:
  hdr()  → section() (judul blok)
  dim()  → teks redup (DIM)
  bold() → teks tebal (BOLD)
  MAGENTA / PURPLE tersedia di class C
"""
import os
import sys
import threading
import time


def _init_windows_console() -> None:
    """Aktifkan dukungan warna ANSI & UTF-8 di Windows CMD / PowerShell."""
    if sys.platform != "win32":
        return
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_ulong()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
    except Exception:
        os.system("")


_init_windows_console()


class C:
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    DIM     = "\033[2m"
    RED     = "\033[91m"
    GREEN   = "\033[92m"
    YELLOW  = "\033[93m"
    BLUE    = "\033[94m"
    MAGENTA = "\033[95m"
    PURPLE  = "\033[95m"   # alias
    CYAN    = "\033[96m"
    WHITE   = "\033[97m"


def clr(text_or_color=None, color_or_text=None) -> str:
    """
    Aplikasikan warna ANSI ke teks.

    Tiga mode pemanggilan:
      1. clr()                    — bersihkan layar (clear screen)
      2. clr(text, C.GREEN)       — text dulu, lalu ANSI code
      3. clr("GREEN", text)       — nama warna dulu, lalu text
    """
    if text_or_color is None:
        print("\033[2J\033[H", end="", flush=True)
        return ""
    _NAME_MAP = {
        "RED": C.RED, "GREEN": C.GREEN, "YELLOW": C.YELLOW,
        "BLUE": C.BLUE, "CYAN": C.CYAN, "WHITE": C.WHITE,
        "PURPLE": C.PURPLE, "MAGENTA": C.MAGENTA,
        "BOLD": C.BOLD, "DIM": C.DIM,
    }
    if color_or_text is None:
        # Hanya 1 argumen — kembalikan apa adanya
        return str(text_or_color)

    # Cek apakah argumen pertama adalah nama warna
    if isinstance(text_or_color, str) and text_or_color.upper() in _NAME_MAP:
        color = _NAME_MAP[text_or_color.upper()]
        text  = color_or_text
    else:
        text  = text_or_color
        color = color_or_text

    return f"{color}{text}{C.RESET}"


def ok(msg):
    print(f"  {clr('✓', C.GREEN)}  {msg}")

def warn(msg):
    print(f"  {clr('⚠', C.YELLOW)}  {msg}")

def err(msg):
    print(f"  {clr('✗', C.RED)}  {msg}")

def info(msg):
    print(f"  {clr('ℹ', C.BLUE)}  {msg}")

def retry_msg(n: int, mx: int):
    print(f"  {clr(f'↻  Retry {n}/{mx}...', C.YELLOW)}")


def header(title: str):
    w = 62
    print()
    print(clr("╔" + "═" * w + "╗", C.CYAN))
    pad = (w - len(title)) // 2
    print(clr("║" + " " * pad + title + " " * (w - pad - len(title)) + "║", C.CYAN))
    print(clr("╚" + "═" * w + "╝", C.CYAN))


def section(title: str):
    print(f"\n{clr('▶', C.GREEN)} {clr(title, C.BOLD + C.WHITE)}")
    print(clr("─" * 60, C.DIM))


def spinner(msg: str, done_event: threading.Event):
    """Animasi spinner saat menunggu proses selesai."""
    frames = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
    i = 0
    while not done_event.is_set():
        print(f"\r  {clr(frames[i % len(frames)], C.CYAN)}  {msg}   ",
              end="", flush=True)
        time.sleep(0.1)
        i += 1
    print(f"\r  {clr('✓', C.GREEN)}  {msg}   ")


def run_with_spinner(msg: str, fn, *args, **kwargs):
    """Jalankan fn() sambil tampilkan spinner. Return hasil fn()."""
    done = threading.Event()
    t = threading.Thread(target=spinner, args=(msg, done))
    t.start()
    try:
        result = fn(*args, **kwargs)
    finally:
        done.set()
        t.join()
    return result


# ─── Alias helpers (kompatibilitas modul baru) ─────────────────────────────

def hdr(title: str) -> None:
    """Alias section() — judul blok dengan garis bawah."""
    section(title)


def dim(text: str) -> str:
    """Kembalikan teks dengan warna redup (DIM)."""
    return f"{C.DIM}{text}{C.RESET}"


def bold(text: str) -> str:
    """Kembalikan teks tebal (BOLD)."""
    return f"{C.BOLD}{text}{C.RESET}"

