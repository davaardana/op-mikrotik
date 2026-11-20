"""modules/watchdog.py — Modul 9: Health Watchdog (monitor internet 24 jam)"""
import time
import datetime
from ..ui import clr, C, section, info, warn, err, ok


def run(api):
    section("Health Watchdog — Monitor Internet Otomatis")
    info("Watchdog cek koneksi internet tiap 30 detik.")
    info("Tekan Ctrl+C untuk berhenti.")

    CHECK_HOST = "1.1.1.1"
    fail_count = 0
    MAX_FAIL   = 3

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
                if result:
                    loss = result[-1].get("packet-loss", "0")

                if str(loss) == "0":
                    fail_count = 0
                    print(f"  {clr(ts, C.DIM)}  {clr('● Internet OK', C.GREEN)}", flush=True)
                else:
                    fail_count += 1
                    warn(f"[{ts}] Packet loss {loss}% ke {CHECK_HOST} (gagal #{fail_count})")
                    if fail_count >= MAX_FAIL:
                        print()
                        err(f"Internet terputus {MAX_FAIL}× berturut-turut!")
                        warn("Kemungkinan penyebab:")
                        info("  1. Modem GM220-S bermasalah → restart modem")
                        info("  2. ISP ring.net.id gangguan")
                        info("  3. Kabel WAN MikroTik (ether1) lepas")
                        fail_count = 0

            except Exception as e:
                warn(f"[{ts}] Gagal cek: {e} — mencoba reconnect...")
                api.reconnect()

            time.sleep(30)

    except KeyboardInterrupt:
        print()
        info("Watchdog dihentikan")
