"""modules/bandwidth.py — Modul 3: Monitor Bandwidth Real-Time + Live Torch Inspector"""
import os
import time
import datetime
from ..ui import clr, C, section, info, warn, err, mini_bar, run_with_spinner


def _fmt_speed(bps: float) -> str:
    if bps >= 1_000_000:
        return f"{bps / 1_000_000:.2f} Mbps"
    if bps >= 1_000:
        return f"{bps / 1_000:.1f} Kbps"
    return f"{bps:.0f} bps"


def _monitor_interfaces(api):
    info("Tekan Ctrl+C untuk berhenti")
    time.sleep(0.5)

    def get_traffic():
        try:
            ifaces = api.cmd("/interface/print")
            return {
                i.get("name", ""): {
                    "rx": int(i.get("rx-byte", 0)),
                    "tx": int(i.get("tx-byte", 0)),
                    "running": i.get("running", "false"),
                }
                for i in ifaces
            }
        except Exception:
            return {}

    prev = get_traffic()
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

            os.system("cls" if os.name == "nt" else "clear")
            ts = datetime.datetime.now().strftime("%H:%M:%S")
            print()
            print(f"  {clr('╭─ MONITOR BANDWIDTH REAL-TIME ────────────────────────────────────────╮', C.CYAN)}")
            print(f"  {clr('│', C.CYAN)}  Update: {clr(ts, C.WHITE)}  │  Refresh 2s  │  Ctrl+C untuk berhenti        {clr('│', C.CYAN)}")
            print(f"  {clr('├' + '─' * 70 + '┤', C.CYAN)}")
            print(f"  {clr('│', C.CYAN)} {'Interface':<18} {'↓ Download':>12} {'↑ Upload':>12} {'Load':<12} {'Status':<8} {clr('│', C.CYAN)}")
            print(f"  {clr('├' + '─' * 70 + '┤', C.CYAN)}")

            for name, cur in curr.items():
                if name not in prev:
                    continue
                prv = prev[name]
                rx = max(0, (cur["rx"] - prv["rx"]) * 8 / 2)
                tx = max(0, (cur["tx"] - prv["tx"]) * 8 / 2)
                running = cur["running"] == "true"
                name_c = C.YELLOW if "ether1" in name else C.CYAN
                st = clr("● UP  ", C.GREEN) if running else clr("● DOWN", C.RED)
                dl = _fmt_speed(rx) if running else "─"
                ul = _fmt_speed(tx) if running else "─"
                dl_c = C.GREEN if rx < 5e6 else C.YELLOW if rx < 15e6 else C.RED
                ul_c = C.GREEN if tx < 2e6 else C.YELLOW if tx < 4e6 else C.RED
                load_pct = min(100, int((rx + tx) / 250_000)) if running else 0
                print(
                    f"  {clr('│', C.CYAN)} {clr(name[:17], name_c):<27} "
                    f"{clr(dl, dl_c):>21} {clr(ul, ul_c):>21} "
                    f"{mini_bar(load_pct, 10)}  {st} {clr('│', C.CYAN)}"
                )
            print(f"  {clr('╰' + '─' * 70 + '╯', C.CYAN)}")
            prev = curr

    except KeyboardInterrupt:
        print()
        info("Monitor dihentikan")


def _live_torch(api):
    section("Live Deep Packet Torch (/tool/torch)")
    iface = input(f"  {clr('Interface yang dipantau [bridge]: ', C.YELLOW)}").strip() or "bridge"
    dur = input(f"  {clr('Durasi scan detik [4]: ', C.DIM)}").strip() or "4"
    if not dur.isdigit():
        dur = "4"

    try:
        rows = run_with_spinner(
            f"Menangkap paket live di {iface} ({dur}s)...",
            api.talk,
            [
                "/tool/torch",
                f"=interface={iface}",
                f"=duration={dur}",
                "=src-address=0.0.0.0/0",
                "=dst-address=0.0.0.0/0",
                "=port=any",
                "=ip-protocol=any",
            ],
        )
    except Exception as e:
        err(f"Torch gagal: {e}")
        return

    flows = [r for r in (rows or []) if isinstance(r, dict) and ("src-address" in r or "rx" in r)]
    if not flows:
        warn("Tidak ada trafik aktif terdeteksi selama scan.")
        return

    flows.sort(
        key=lambda r: int(r.get("rx", 0) or 0) + int(r.get("tx", 0) or 0),
        reverse=True,
    )

    print()
    print(f"  {clr(f'╭─ TOP LIVE FLOWS ON {iface.upper()} ─────────────────────────────────────────────╮', C.CYAN)}")
    print(f"  {clr('│', C.CYAN)} {'Sumber':<18} {'Tujuan':<18} {'Proto/Port':<13} {'↓ RX':>11} {'↑ TX':>11} {clr('│', C.CYAN)}")
    print(f"  {clr('├' + '─' * 78 + '┤', C.CYAN)}")

    for f in flows[:20]:
        src = f.get("src-address", "?")[:17]
        dst = f.get("dst-address", "?")[:17]
        proto = f.get("ip-protocol", "any")
        port = f.get("dst-port", f.get("port", "*"))
        pp = f"{proto}:{port}"[:12]
        rx_bps = int(f.get("rx", 0) or 0)
        tx_bps = int(f.get("tx", 0) or 0)
        print(
            f"  {clr('│', C.CYAN)} {clr(src, C.CYAN):<27} {dst:<18} {pp:<13} "
            f"{clr(_fmt_speed(rx_bps), C.GREEN):>20} {clr(_fmt_speed(tx_bps), C.YELLOW):>20} {clr('│', C.CYAN)}"
        )
    print(f"  {clr('╰' + '─' * 78 + '╯', C.CYAN)}")


def run(api):
    while True:
        section("Monitor Bandwidth & Deep Torch [3]")
        print(f"  {clr('[1]', C.CYAN)} Monitor Interface Real-Time (RX/TX per 2 detik)")
        print(f"  {clr('[2]', C.CYAN)} Live Deep Packet Torch (lihat HP mana buka IP/Port apa)")
        print(f"  {clr('[0]', C.RED)} Kembali")
        ch = input(f"\n  {clr('Pilih [0-2]: ', C.YELLOW)}").strip()
        if ch == "0" or not ch:
            break
        elif ch == "1":
            _monitor_interfaces(api)
        elif ch == "2":
            _live_torch(api)
        else:
            warn("Pilihan tidak valid.")
