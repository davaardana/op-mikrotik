"""modules/speedtest.py — Modul 14: Speed Test & Diagnostik Internal"""
from ..ui import clr, C, section, info, warn, err, ok, run_with_spinner


def run(api):
    section("Speed Test & Diagnostik Internal")

    SUB = [
        ("1", "Bandwidth test antar MikroTik"),
        ("2", "Ping latency detail ke 5 host (10 paket)"),
        ("3", "Cek packet drop & error semua interface"),
        ("4", "⚡ Jitter, Packet Loss & Quality Grade Test (15 paket)"),
        ("0", "Kembali"),
    ]

    while True:
        print()
        for key, label in SUB:
            print(f"  {clr(f'[{key}]', C.CYAN)} {label}")
        ch = input(f"\n  {clr('Pilih: ', C.YELLOW)}").strip()

        if ch == "0":
            break
        elif ch == "1":
            _bandwidth_test(api)
        elif ch == "2":
            _multi_ping(api)
        elif ch == "3":
            _error_check(api)
        elif ch == "4":
            _jitter_quality_test(api)


def _bandwidth_test(api):
    target = input(
        f"  {clr('IP target bandwidth-test server: ', C.YELLOW)}"
    ).strip()
    if not target:
        return
    dur = input(f"  {clr('Durasi detik [5]: ', C.DIM)}").strip() or "5"

    warn("Ini akan membebani jaringan sementara selama test!")
    if input(f"  {clr('Lanjut? [y/N]: ', C.YELLOW)}").lower() != "y":
        return

    try:
        results = run_with_spinner(
            f"Testing ke {target} ({dur}s)...",
            api.talk, [
                "/tool/bandwidth-test",
                f"=address={target}",
                f"=duration={dur}",
                "=direction=both",
                "=protocol=tcp",
            ]
        )
        if results:
            r  = results[-1]
            tx = int(r.get("tx-total-average", 0))
            rx = int(r.get("rx-total-average", 0))

            def fmt(b):
                if b >= 1_000_000: return f"{b/1_000_000:.2f} Mbps"
                if b >= 1_000:     return f"{b/1_000:.1f} Kbps"
                return f"{b} bps"

            ok(f"Upload ke {target}    : {clr(fmt(tx), C.GREEN)}")
            ok(f"Download dari {target}: {clr(fmt(rx), C.GREEN)}")
        else:
            warn("Tidak ada hasil — pastikan bandwidth-test server aktif di target")
            info("Aktifkan: /tool/bandwidth-server set enabled=yes authenticate=no")

    except Exception as e:
        err(f"Bandwidth test gagal: {e}")
        info("Aktifkan di target: /tool/bandwidth-server set enabled=yes authenticate=no")


def _multi_ping(api):
    targets = [
        ("1.1.1.1",      "Cloudflare"),
        ("8.8.8.8",      "Google"),
        ("9.9.9.9",      "Quad9"),
        ("192.168.1.1",  "Modem XPON"),
        ("10.10.10.1",   "MikroTik self"),
    ]
    print()
    print(f"  {'Host':<20} {'IP':<18} {'Min':>9} {'Avg':>9} {'Max':>9} {'Loss':>7}")
    print(clr("  " + "─" * 76, C.DIM))

    for ip, label in targets:
        try:
            res = api.talk(["/ping", f"=address={ip}", "=count=10", "=interval=0.1"])
            if res:
                r    = res[-1]
                minr = r.get("min-rtt", "?")
                avgr = r.get("avg-rtt", "?")
                maxr = r.get("max-rtt", "?")
                loss = r.get("packet-loss", "?")

                avg_num = float(str(avgr).replace("ms","")) \
                          if "ms" in str(avgr) else 999
                ac = C.GREEN if avg_num < 20 else C.YELLOW if avg_num < 60 else C.RED
                lc = C.GREEN if str(loss) == "0" else C.RED

                print(f"  {label:<20} {clr(ip, C.CYAN):<27} "
                      f"{clr(str(minr), C.DIM):>18} "
                      f"{clr(str(avgr), ac):>18} "
                      f"{clr(str(maxr), C.DIM):>18} "
                      f"{clr(str(loss)+'%', lc):>16}")
            else:
                print(f"  {label:<20} {ip:<18} {clr('no response', C.RED)}")

        except Exception as e:
            print(f"  {label:<20} {ip:<18} {clr(str(e)[:30], C.RED)}")


def _jitter_quality_test(api):
    section("Jitter, Stability & Gaming Quality Grade [14]")
    try:
        res = run_with_spinner(
            "Menguji 15 paket stabilitas ke 1.1.1.1...",
            api.talk, ["/ping", "=address=1.1.1.1", "=count=15", "=interval=0.15"],
        )
        if not res:
            err("Tidak ada respons ping.")
            return
        last = res[-1]
        min_r = float(str(last.get("min-rtt", "0")).replace("ms", "") or 0)
        avg_r = float(str(last.get("avg-rtt", "0")).replace("ms", "") or 0)
        max_r = float(str(last.get("max-rtt", "0")).replace("ms", "") or 0)
        loss  = int(str(last.get("packet-loss", "0")).replace("%", "") or 0)
        jitter = max(0.0, max_r - min_r)

        if loss == 0 and avg_r < 15 and jitter < 10:
            grade, g_col = "A+ (Sangat Stabil / Ideal Gaming & Call)", C.GREEN
        elif loss == 0 and avg_r < 35 and jitter < 25:
            grade, g_col = "A  (Stabil)", C.GREEN
        elif loss <= 2 and avg_r < 70:
            grade, g_col = "B  (Cukup Baik)", C.YELLOW
        else:
            grade, g_col = "C/D (Kurang Stabil / Ada Jitter Tinggi)", C.RED

        print()
        print(f"  {clr('╭─ QUALITY & JITTER REPORT (1.1.1.1) ─────────────────────────────╮', C.CYAN)}")
        print(f"  {clr('│', C.CYAN)}  Min / Avg / Max : {min_r:.1f} ms / {avg_r:.1f} ms / {max_r:.1f} ms                  {clr('│', C.CYAN)}")
        print(f"  {clr('│', C.CYAN)}  Jitter (Max-Min): {clr(f'{jitter:.1f} ms', C.GREEN if jitter < 15 else C.YELLOW):<57} {clr('│', C.CYAN)}")
        print(f"  {clr('│', C.CYAN)}  Packet Loss     : {clr(f'{loss}%', C.GREEN if loss == 0 else C.RED):<57} {clr('│', C.CYAN)}")
        print(f"  {clr('│', C.CYAN)}  Grade Koneksi   : {clr(grade, g_col):<57} {clr('│', C.CYAN)}")
        print(f"  {clr('╰' + '─' * 67 + '╯', C.CYAN)}")
    except Exception as e:
        err(f"Gagal uji stabilitas: {e}")


def _error_check(api):
    section("Packet Drop & Error per Interface")
    try:
        ifaces = run_with_spinner("Mengambil data interface...", api.cmd, "/interface/print")
        print(f"\n  {'Interface':<22} {'RX-err':>8} {'TX-err':>8} {'RX-drop':>9} {'TX-drop':>9}")
        print(clr("  " + "─" * 60, C.DIM))
        has_error = False

        for i in ifaces:
            name   = i.get("name", "?")
            rx_err = int(i.get("rx-error", 0))
            tx_err = int(i.get("tx-error", 0))
            rx_drp = int(i.get("rx-drop", 0))
            tx_drp = int(i.get("tx-drop", 0))
            total  = rx_err + tx_err + rx_drp + tx_drp
            c      = C.RED if total > 0 else C.DIM
            if total > 0:
                has_error = True

            print(f"  {clr(name, C.CYAN):<31} "
                  f"{clr(str(rx_err), c):>17} {clr(str(tx_err), c):>17} "
                  f"{clr(str(rx_drp), c):>18} {clr(str(tx_drp), c):>18}")

        print()
        if has_error:
            warn("Ada error/drop terdeteksi! Periksa kabel atau driver interface.")
        else:
            ok("Semua interface bersih — tidak ada error/drop ✅")

    except Exception as e:
        err(f"Gagal: {e}")
