"""modules/logs.py — Modul 10: Lihat Log Router MikroTik"""
from ..ui import clr, C, section, warn, err, run_with_spinner


def run(api):
    section("Log Router MikroTik")
    try:
        n_str = input(f"  {clr('Tampilkan berapa baris terakhir? [50]: ', C.DIM)}").strip()
        n = int(n_str) if n_str.isdigit() else 50

        logs = run_with_spinner("Mengambil log...", api.cmd, "/log/print")

        if not logs:
            warn("Tidak ada log")
            return

        recent = logs[-n:] if len(logs) > n else logs
        print()

        for log in recent:
            ts_str  = log.get("time", "")
            topics  = log.get("topics", "")
            message = log.get("message", "")

            if any(x in topics for x in ("error", "critical")):
                tc = C.RED
            elif "warning" in topics:
                tc = C.YELLOW
            elif "info" in topics:
                tc = C.BLUE
            else:
                tc = C.DIM

            print(f"  {clr(ts_str, C.DIM):<20} {clr(topics, tc):<18} {message}")

    except Exception as e:
        err(f"Gagal ambil log: {e}")
