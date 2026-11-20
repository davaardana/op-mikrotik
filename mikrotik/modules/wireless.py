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
    """Tampilkan client yang terhubung ke interface wireless."""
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

    hdr(f"Client Terhubung — {iface_name} ({len(clients)} device)")
    col_w = [4, 20, 10, 12, 12, 10, 10]
    headers = ["No", "MAC Address", "Signal", "TX Rate", "RX Rate", "Uptime", "CCQ"]
    sep = "  ".join(h.ljust(w) for h, w in zip(headers, col_w))
    print(clr("CYAN", sep))
    print(clr("CYAN", "─" * len(sep)))

    for i, cl in enumerate(clients, 1):
        mac    = cl.get("mac-address", "-")
        signal = cl.get("signal-strength", "-")
        tx     = cl.get("tx-rate", "-")
        rx     = cl.get("rx-rate", "-")
        uptime = cl.get("uptime", "-")
        ccq    = cl.get("tx-ccq", "-")

        row = [
            str(i).ljust(col_w[0]),
            str(mac)[:col_w[1]].ljust(col_w[1]),
            str(signal)[:col_w[2]].ljust(col_w[2]),
            str(tx)[:col_w[3]].ljust(col_w[3]),
            str(rx)[:col_w[4]].ljust(col_w[4]),
            str(uptime)[:col_w[5]].ljust(col_w[5]),
            str(ccq)[:col_w[6]],
        ]
        print("  ".join(row))


def run(api) -> None:
    """Entry point: Wireless Scanner & Info."""
    while True:
        print()
        hdr("📡 Wireless Scanner & Info")

        ifaces = _get_wireless_interfaces(api)

        if not ifaces:
            warn("Router ini tidak memiliki interface wireless yang terdeteksi.")
            warn("Mungkin router tidak support wireless, atau modul tidak terpasang.")
            input(dim("\nTekan Enter untuk kembali..."))
            return

        _show_interfaces(ifaces)

        print()
        print(bold("  Opsi:"))
        # Tampilkan opsi per interface
        for i, iface in enumerate(ifaces, 1):
            name = iface.get("name", f"iface{i}")
            print(f"  {clr('GREEN', str(i))}. Scan jaringan via '{name}'")
            print(f"  {clr('GREEN', chr(ord('a') + i - 1))}. Lihat client di '{name}'")
        print(f"  {clr('RED', '0')}. Kembali ke menu utama")
        print()

        choice = input("  Pilih: ").strip().lower()

        if choice == "0":
            break

        # Cek pilihan angka → scan
        if choice.isdigit():
            idx = int(choice) - 1
            if 0 <= idx < len(ifaces):
                _scan_wireless(api, ifaces[idx].get("name", "wlan1"))
            else:
                warn("Pilihan tidak valid.")

        # Cek pilihan huruf → lihat client
        elif choice.isalpha() and len(choice) == 1:
            idx = ord(choice) - ord('a')
            if 0 <= idx < len(ifaces):
                _show_clients(api, ifaces[idx].get("name", "wlan1"))
            else:
                warn("Pilihan tidak valid.")

        else:
            warn("Pilihan tidak valid.")

        input(dim("\n  Tekan Enter untuk lanjut..."))
