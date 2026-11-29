"""modules/watchdog.py — Modul 9: Health & Intrusion Watchdog (24 Jam)"""
import os
import json
import time
import datetime
from ..ui import clr, C, section, info, warn, err
from ..vendor import lookup_with_fallback

KNOWN_MACS_PATH = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "backups", "known_macs.json")
)


def _load_known() -> set:
    if os.path.exists(KNOWN_MACS_PATH):
        try:
            with open(KNOWN_MACS_PATH, "r", encoding="utf-8") as f:
                return {k.upper() for k in json.load(f).keys()}
        except Exception:
            pass
    return set()


def run(api):
    section("Health & Intrusion Watchdog [9]")
    info("Memantau koneksi internet + mendeteksi perangkat baru masuk setiap 20 detik.")
    info("Tekan Ctrl+C untuk berhenti.")

    CHECK_HOST = "1.1.1.1"
    fail_count = 0
    MAX_FAIL = 3
    known_macs = _load_known()
    seen_macs = set(known_macs)

    # Seed baseline MAC yang sedang aktif saat mulai
    try:
        for l in api.cmd("/ip/dhcp-server/lease/print"):
            mac = l.get("mac-address", "").upper()
            if mac:
                seen_macs.add(mac)
    except Exception:
        pass

    print()
    try:
        while True:
            ts = datetime.datetime.now().strftime("%H:%M:%S")
            try:
                result = api.talk([
                    "/ping",
                    f"=address={CHECK_HOST}",
                    "=count=3",
                    "=interval=0.5",
                ])
                loss = "0"
                avg_rtt = "?"
                if result:
                    loss = result[-1].get("packet-loss", "0")
                    avg_rtt = result[-1].get("avg-rtt", "?")

                if str(loss) == "0":
                    fail_count = 0
                    print(
                        f"  {clr(ts, C.DIM)}  {clr('● Internet OK', C.GREEN)}  "
                        f"{clr(f'RTT: {avg_rtt}', C.CYAN)}",
                        flush=True,
                    )
                else:
                    fail_count += 1
                    warn(f"[{ts}] Packet loss {loss}% ke {CHECK_HOST} (gagal #{fail_count})")
                    if fail_count >= MAX_FAIL:
                        print()
                        err(f"Internet terputus {MAX_FAIL}x berturut-turut!")
                        warn("Kemungkinan penyebab:")
                        info("  1. Modem XPON bermasalah → cek lampu PON/LOS")
                        info("  2. ISP gangguan / kabel WAN (ether1) lepas")
                        fail_count = 0

                # Cek perangkat baru (intrusion check)
                leases = api.cmd("/ip/dhcp-server/lease/print")
                for l in leases:
                    mac = l.get("mac-address", "").upper()
                    if mac and mac not in seen_macs:
                        seen_macs.add(mac)
                        ip = l.get("address", "?")
                        hn = l.get("host-name", "Unknown") or "Unknown"
                        vnd = lookup_with_fallback(mac)
                        warn(f"[{ts}] 🚨 PERANGKAT BARU MASUK: {ip} | {mac} | {vnd} ({hn})")

            except Exception as e:
                warn(f"[{ts}] Gagal cek: {e} — mencoba reconnect...")
                api.reconnect()

            time.sleep(20)

    except KeyboardInterrupt:
        print()
        info("Watchdog dihentikan")
