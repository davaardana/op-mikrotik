"""modules/bandwidth.py — Modul 3: Monitor Bandwidth Real-Time"""
import os
import time
import datetime
from ..ui import clr, C, section, info, warn, err, header


def run(api):
    section("Monitor Bandwidth Real-Time")
    info("Tekan Ctrl+C untuk berhenti")
    time.sleep(0.8)

    def get_traffic():
        try:
            ifaces = api.cmd("/interface/print")
            return {
                i.get("name", ""): {
                    "rx":      int(i.get("rx-byte", 0)),
                    "tx":      int(i.get("tx-byte", 0)),
                    "running": i.get("running", "false"),
                }
                for i in ifaces
            }
        except Exception:
            return {}

    def fmt_speed(bps: float) -> str:
        if bps >= 1_000_000: return f"{bps/1_000_000:.2f} Mbps"
        if bps >= 1_000:     return f"{bps/1_000:.1f} Kbps"
        return f"{bps:.0f} bps"

    prev        = get_traffic()
    stall_count = 0

    try:
        while True:
            time.sleep(2)
            curr = get_traffic()

            if not curr:
                stall_count += 1
                if stall_count >= 3:
                    warn("Koneksi tidak stabil, mencoba reconnect...")
                    if api.reconnect():
                        stall_count = 0
                    else:
                        err("Reconnect gagal, monitor dihentikan")
                        return
                continue
            stall_count = 0

            os.system("clear")
            header("MONITOR BANDWIDTH REAL-TIME")
            ts = datetime.datetime.now().strftime("%H:%M:%S")
            print(f"  {clr('Waktu: ' + ts, C.DIM)}  "
                  f"{clr('refresh tiap 2 detik  |  Ctrl+C untuk berhenti', C.DIM)}")
            print()
            print(f"  {'Interface':<20} {'↓ Download':>14} {'↑ Upload':>14}  {'Status'}")
            print(clr("  " + "─" * 60, C.DIM))

            for name, cur in curr.items():
                if name not in prev:
                    continue
                prv     = prev[name]
                rx      = max(0, (cur["rx"] - prv["rx"]) * 8 / 2)
                tx      = max(0, (cur["tx"] - prv["tx"]) * 8 / 2)
                running = cur["running"] == "true"
                name_c  = C.YELLOW if "ether1" in name else C.CYAN
                st      = clr("● UP", C.GREEN) if running else clr("● DOWN", C.RED)
                dl      = fmt_speed(rx) if running else "─"
                ul      = fmt_speed(tx) if running else "─"
                dl_c    = C.GREEN if rx < 5e6 else C.YELLOW if rx < 15e6 else C.RED
                ul_c    = C.GREEN if tx < 2e6 else C.YELLOW if tx < 4e6 else C.RED
                print(f"  {clr(name, name_c):<29} {clr(dl, dl_c):>23} "
                      f"{clr(ul, ul_c):>23}  {st}")
            prev = curr

    except KeyboardInterrupt:
        print()
        info("Monitor dihentikan")
