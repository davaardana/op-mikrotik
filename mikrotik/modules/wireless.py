"""
wireless.py — Wireless Scanner & Info
Melihat SSID, channel, keamanan, dan melakukan scan jaringan wireless.
"""
from __future__ import annotations
from typing import List, Dict, Any

from ..ui import clr, C, ok, err, warn, info, hdr, dim, bold, spinner, section


def _get_wireless_interfaces(api) -> List[Dict[str, Any]]:
    """Ambil semua interface wireless."""
    try:
        return api.talk(["/interface/wireless/print"])
    except Exception:
        return []


def _show_interfaces(ifaces: List[Dict[str, Any]]) -> None:
    """Tampilkan tabel interface wireless."""
    if not ifaces:
        warn("Tidak ada interface wireless ditemukan.")
        return

    hdr("Interface Wireless")
    col_w = [4, 18, 24, 10, 10, 8, 8]
    headers = ["No", "Name", "SSID", "Band", "Channel", "Freq", "Status"]
    sep = "  ".join(h.ljust(w) for h, w in zip(headers, col_w))
    print(clr("CYAN", sep))
    print(clr("CYAN", "─" * len(sep)))

    for i, iface in enumerate(ifaces, 1):
        name    = iface.get("name", "-")
        ssid    = iface.get("ssid", "-")
        band    = iface.get("band", "-")
        channel = iface.get("channel", "-")
        freq    = iface.get("frequency", "-")
        running = iface.get("running", "false")
        disabled = iface.get("disabled", "false")

        if disabled == "true":
            status = clr("RED", "disabled")
        elif running == "true":
            status = clr("GREEN", "up")
        else:
            status = clr("YELLOW", "down")

        row = [
            str(i).ljust(col_w[0]),
            name[:col_w[1]].ljust(col_w[1]),
            ssid[:col_w[2]].ljust(col_w[2]),
            band[:col_w[3]].ljust(col_w[3]),
            channel[:col_w[4]].ljust(col_w[4]),
            freq[:col_w[5]].ljust(col_w[5]),
            status,
        ]
        print("  ".join(row))


def _scan_wireless(api, iface_name: str) -> None:
    """Scan jaringan wireless di sekitar."""
    print()
    info(f"Memulai scan wireless pada interface '{iface_name}'...")
    info("(Scan berlangsung ±5 detik, harap tunggu...)")
    print()

    # Trigger scan — RouterOS v6/v7 compatible
    # Gunakan /interface/wireless/scan dengan duration
    scan_results: List[Dict[str, Any]] = []
    try:
        # Kirim perintah scan; beberapa versi RouterOS support duration parameter
        scan_results = api.talk([
            "/interface/wireless/scan",
            "=interface=" + iface_name,
            "=duration=5",
        ])
    except Exception as ex:
        # Fallback: coba tanpa duration
        try:
            scan_results = api.talk([
                "/interface/wireless/scan",
                "=interface=" + iface_name,
            ])
        except Exception as ex2:
            err(f"Scan gagal: {ex2}")
            return

    # Filter hanya result yang punya ssid
    nets = [r for r in scan_results if r.get("ssid") or r.get("address")]

    if not nets:
        warn("Tidak ada jaringan ditemukan atau router tidak mendukung scan aktif.")
        return

    # Sort by signal strength (lebih kuat = lebih tinggi = nilai lebih kecil negatif)
    def _sig(n: Dict[str, Any]) -> int:
        try:
            return int(n.get("signal-strength", "-999").replace("dBm", "").strip())
        except (ValueError, AttributeError):
            return -999

    nets.sort(key=_sig, reverse=True)

    hdr(f"Hasil Scan Wireless — {len(nets)} jaringan ditemukan")
    col_w = [4, 28, 20, 10, 10, 10, 12]
    headers = ["No", "SSID", "MAC Address", "Channel", "Signal", "Freq", "Security"]
    sep = "  ".join(h.ljust(w) for h, w in zip(headers, col_w))
    print(clr("CYAN", sep))
    print(clr("CYAN", "─" * len(sep)))

    for i, net in enumerate(nets, 1):
        ssid     = net.get("ssid", "(hidden)")
        mac      = net.get("address", "-")
        channel  = net.get("channel", "-")
        signal   = net.get("signal-strength", "-")
        freq     = net.get("frequency", "-")
        security = net.get("security-profile", net.get("authentication-types", "-"))

        # Warna signal strength
        try:
            sig_val = int(str(signal).replace("dBm", "").strip())
            if sig_val >= -60:
                sig_disp = clr("GREEN", str(signal))
            elif sig_val >= -75:
                sig_disp = clr("YELLOW", str(signal))
            else:
                sig_disp = clr("RED", str(signal))
        except (ValueError, AttributeError):
            sig_disp = str(signal)

        row = [
            str(i).ljust(col_w[0]),
            str(ssid)[:col_w[1]].ljust(col_w[1]),
            str(mac)[:col_w[2]].ljust(col_w[2]),
            str(channel)[:col_w[3]].ljust(col_w[3]),
            sig_disp.ljust(col_w[4] + 10),  # extra for color codes
            str(freq)[:col_w[5]].ljust(col_w[5]),
            str(security)[:col_w[6]],
        ]
        print("  ".join(row))


def _show_clients(api, iface_name: str) -> None:
    """Tampilkan client wireless lengkap dengan CCQ, SNR, Signal & Vendor."""
    from ..vendor import lookup_with_fallback
    try:
        clients = api.talk([
            "/interface/wireless/registration-table/print",
            "?interface=" + iface_name,
        ])
    except Exception as ex:
        err(f"Gagal mengambil data client: {ex}")
        return

    if not clients:
        info("Tidak ada client terhubung saat ini.")
        return

    hdr(f"RF Client Health — {iface_name} ({len(clients)} device)")
    print(f"  {'No':<3} {'MAC Address':<18} {'Vendor':<12} {'Signal':<12} {'SNR':<6} {'CCQ(Tx/Rx)':<12} {'TX Rate':<18} {'Uptime'}")
    print(clr("  " + "─" * 95, C.CYAN))

    for i, cl in enumerate(clients, 1):
        mac    = cl.get("mac-address", "-")
        vendor = lookup_with_fallback(mac)[:11]
        signal = cl.get("signal-strength", "-")
        snr    = cl.get("signal-to-noise", "-")
        tx_ccq = cl.get("tx-ccq", "-")
        rx_ccq = cl.get("rx-ccq", "-")
        ccq    = f"{tx_ccq}%/{rx_ccq}%" if tx_ccq != "-" else "-"
        tx     = cl.get("tx-rate", "-")[:17]
        uptime = cl.get("uptime", "-")

        try:
            ccq_val = int(str(tx_ccq).replace("%", ""))
            ccq_col = C.GREEN if ccq_val >= 80 else C.YELLOW if ccq_val >= 55 else C.RED
        except Exception:
            ccq_col = C.DIM

        print(
            f"  {str(i):<3} {mac:<18} {vendor:<12} {signal:<12} {str(snr):<6} "
            f"{clr(ccq.ljust(12), ccq_col)} {tx:<18} {uptime}"
        )


def _rf_health_analyzer(api, iface_name: str) -> None:
    """Analisis RF noise floor & rekomendasi channel paling sepi."""
    hdr(f"RF Health & Channel Analyzer — {iface_name}")
    try:
        mon = api.talk(["/interface/wireless/monitor", f"=numbers={iface_name}", "=once="])
        if mon:
            m = mon[0]
            print(f"  Channel Aktif  : {clr(m.get('channel', '?'), C.CYAN)}")
            print(f"  Noise Floor    : {clr(m.get('noise-floor', '?'), C.YELLOW)}")
            print(f"  Overall CCQ    : {clr(m.get('overall-tx-ccq', '?') + '%', C.GREEN)}")
            print(f"  Registered     : {clr(m.get('registered-clients', '?') + ' client', C.WHITE)}")
    except Exception as e:
        warn(f"Info monitor RF tidak tersedia: {e}")

    info("Memindai kepadatan channel 2.4GHz sekitar (5 detik)...")
    try:
        scan_results = api.talk(["/interface/wireless/scan", f"=interface={iface_name}", "=duration=5"])
        ch_counts = {"1 (2412)": 0, "6 (2437)": 0, "11 (2462)": 0}
        for r in scan_results:
            freq = str(r.get("frequency", ""))
            if "2412" in freq or "2417" in freq or "2422" in freq:
                ch_counts["1 (2412)"] += 1
            elif "2432" in freq or "2437" in freq or "2442" in freq:
                ch_counts["6 (2437)"] += 1
            elif "2457" in freq or "2462" in freq or "2467" in freq:
                ch_counts["11 (2462)"] += 1

        print(f"\n  {clr('Kepadatan Channel Non-Overlapping:', C.BOLD + C.YELLOW)}")
        for ch_name, cnt in ch_counts.items():
            bar = "█" * cnt
            print(f"    Channel {ch_name:<10} : {clr(bar or 'kosong', C.CYAN)} ({cnt} AP)")
        best_ch = min(ch_counts.items(), key=lambda x: x[1])[0]
        ok(f"Rekomendasi channel paling sepi: {clr('Channel ' + best_ch, C.GREEN)}")
    except Exception as e:
        warn(f"Scan channel gagal: {e}")


def run(api) -> None:
    """Entry point: Wireless Scanner & Info."""
    while True:
        print()
        hdr("📡 Wireless RF Scanner & Health Analyzer [23]")

        ifaces = _get_wireless_interfaces(api)

        if not ifaces:
            warn("Router ini tidak memiliki interface wireless yang terdeteksi.")
            warn("Mungkin router tidak support wireless, atau modul tidak terpasang.")
            input(dim("\nTekan Enter untuk kembali..."))
            return

        _show_interfaces(ifaces)

        print()
        print(bold("  Opsi:"))
        for i, iface in enumerate(ifaces, 1):
            name = iface.get("name", f"iface{i}")
            print(f"  {clr('GREEN', str(i))}. Scan jaringan sekitar via '{name}'")
            print(f"  {clr('GREEN', chr(ord('a') + i - 1))}. Lihat RF Client Health (CCQ & SNR) di '{name}'")
        print(f"  {clr('CYAN', 'r')}. RF Noise Floor & Rekomendasi Channel Sepi")
        print(f"  {clr('RED', '0')}. Kembali ke menu utama")
        print()

        choice = input("  Pilih: ").strip().lower()

        if choice == "0":
            break
        elif choice == "r":
            _rf_health_analyzer(api, ifaces[0].get("name", "wlan1"))
        elif choice.isdigit():
            idx = int(choice) - 1
            if 0 <= idx < len(ifaces):
                _scan_wireless(api, ifaces[idx].get("name", "wlan1"))
            else:
                warn("Pilihan tidak valid.")
        elif choice.isalpha() and len(choice) == 1:
            idx = ord(choice) - ord('a')
            if 0 <= idx < len(ifaces):
                _show_clients(api, ifaces[idx].get("name", "wlan1"))
            else:
                warn("Pilihan tidak valid.")
        else:
            warn("Pilihan tidak valid.")

        input(dim("\n  Tekan Enter untuk lanjut..."))
