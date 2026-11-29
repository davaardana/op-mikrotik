"""
mikrotik/main.py — Entry Point & Menu Utama
MikroTik Manager v5.0 — 28 Modul Lengkap

Jalankan dari folder op-mikrotik/:
    python3 -m mikrotik
"""

import os
import sys
import socket
from typing import Optional

from .ui      import clr, C, header, section, ok, warn, err, info
from .api     import MikroTikAPI, DEFAULT_PORT
from .session import SessionManager

from .modules import (
    # Inti
    system_info, devices, bandwidth, block, static_lease,
    deploy, backup, ping, watchdog, logs, firewall,
    wan_status, dns, speedtest, password,
    # Tambahan
    port_forward, scheduler, user_manager, iface_toggle,
    arp_scan, routing, queue_editor, wireless, fw_toggle,
    bulk_block, diff_viewer, auto_backup, ssh_runner,
    traffic_report, net_config,
)

DEFAULT_HOST = "10.10.10.1"
DEFAULT_USER = "admin"
DEFAULT_PASS = ""


# ══════════════════════════════════════════════
#  AUTO DISCOVERY
# ══════════════════════════════════════════════
def discover_mikrotik(*subnet_prefixes) -> Optional[str]:
    """
    Scan subnet untuk mencari MikroTik dengan port 8728 terbuka.
    BUG FIX: return type dulu 'str | None' (Python 3.10+) → sekarang Optional[str]
    """
    prefixes = subnet_prefixes or ("10.10.10", "192.168.88", "192.168.1")
    for prefix in prefixes:
        info(f"Scanning {prefix}.1–20 untuk MikroTik (port {DEFAULT_PORT})...")
        for i in [1, 88, 2] + list(range(3, 20)):
            ip = f"{prefix}.{i}"
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(0.4)
                if s.connect_ex((ip, DEFAULT_PORT)) == 0:
                    s.close()
                    ok(f"MikroTik ditemukan di: {clr(ip, C.GREEN)}")
                    return ip
                s.close()
            except Exception:
                pass
    return None


# ══════════════════════════════════════════════
#  DEFINISI MENU
# ══════════════════════════════════════════════
MENU = [
    # ─── Modul Inti ──────────────────────────────────────────────────
    ("1",  "Informasi Sistem",                 system_info),
    ("2",  "Daftar Perangkat Terhubung",       devices),
    ("3",  "Monitor Bandwidth Real-Time",      bandwidth),
    ("4",  "Blokir / Buka Perangkat",          block),
    ("5",  "Static DHCP Lease (IP tetap)",     static_lease),
    ("6",  "Deploy Konfigurasi (.rsc)",        deploy),
    ("7",  "Backup Konfigurasi",               backup),
    ("8",  "Ping Test dari MikroTik",          ping),
    ("9",  "Health Watchdog (monitor 24j)",    watchdog),
    ("10", "Lihat Log Router",                 logs),
    ("11", "Firewall Rules (lihat & tambah)",  firewall),
    ("12", "Status WAN & ISP Detail",          wan_status),
    ("13", "Ganti DNS Router",                 dns),
    ("14", "Speed Test & Diagnostik",          speedtest),
    ("15", "Ganti Password Router",            password),
    # ─── Modul Tambahan ──────────────────────────────────────────────
    ("16", "Port Forward Manager",             port_forward),
    ("17", "Scheduler / Jadwal Otomatis",      scheduler),
    ("18", "User & Access Manager",            user_manager),
    ("19", "Interface Toggle On/Off",          iface_toggle),
    ("20", "ARP Scanner + Identifikasi Vendor",arp_scan),
    ("21", "Routing Table Viewer",             routing),
    ("22", "Queue / QoS Editor",               queue_editor),
    ("23", "Wireless Scanner & Info",          wireless),
    ("24", "Firewall Rule Toggle",             fw_toggle),
    ("25", "Bulk Device Action",               bulk_block),
    ("26", "Config Diff Viewer",               diff_viewer),
    ("27", "Scheduled Backup Otomatis",        auto_backup),
    ("28", "RouterOS Command Runner (REPL)",   ssh_runner),
    ("29", "Traffic Report per Perangkat",     traffic_report),
    ("30", "Setting Jaringan Lokal (Mac/Win)", net_config),
    # ─── Kontrol ─────────────────────────────────────────────────────
    ("r",  "Reconnect ulang",                  None),
    ("0",  "Keluar",                           None),
]


def print_menu():
    print()
    print(clr("╔══════════════════════════════════════════════╗", C.BLUE))
    print(clr("║      MENU UTAMA  —  MikroTik Manager v5.0   ║", C.BLUE))
    print(clr("╚══════════════════════════════════════════════╝", C.BLUE))
    for key, label, _ in MENU:
        # Lebar kolom key: [10] perlu 4 char + warna ANSI
        color = C.RED if key == "0" else C.DIM if key == "r" else C.WHITE
        print(f"  {clr(f'[{key}]', C.CYAN):<18} {clr(label, color)}")


# ══════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════
def main():
    os.system("cls" if os.name == "nt" else "clear")
    header("MikroTik Manager v5.0 — by Antigravity")

    print(f"""
  {clr('Topologi jaringan:', C.BOLD)}
  Internet → {clr('GM220-S XPON (192.168.1.1)', C.YELLOW)}
           → MikroTik ether1 (WAN)
           → {clr('MikroTik bridge-lan (10.10.10.1)', C.GREEN)}
           → Perangkat rumah (10.10.10.100–254)
    """)

    # ── Load sesi tersimpan ──────────────────────────────────
    session = SessionManager.load()
    host    = None   # type: Optional[str]
    user    = None   # type: Optional[str]
    pwd     = None   # type: Optional[str]

    if session:
        saved_id = session.get("user", "?") + "@" + session.get("host", "?")
        info(f"Sesi tersimpan: {clr(saved_id, C.GREEN)}")
        use_saved = input(
            f"  {clr('Gunakan sesi tersimpan? [Y/n]: ', C.YELLOW)}"
        ).strip().lower()
        if use_saved in ("", "y"):
            host = session["host"]
            user = session["user"]
            pwd  = session["pass"]
        else:
            SessionManager.clear()

    if not host:
        print(clr("  ── Koneksi ke MikroTik ──────────────────────────", C.DIM))
        host = input(f"  Host [{clr(DEFAULT_HOST, C.CYAN)}]: ").strip() or DEFAULT_HOST
        user = input(f"  User [{clr(DEFAULT_USER, C.CYAN)}]: ").strip() or DEFAULT_USER
        pwd  = input(f"  Pass [{clr('(kosong)', C.DIM)}]: ").strip() or DEFAULT_PASS

    # ── Koneksi ──────────────────────────────────────────────
    api = MikroTikAPI(host)
    info(f"Menghubungkan ke {clr(host + ':' + str(DEFAULT_PORT), C.CYAN)}...")

    if not api.connect(user, pwd):
        warn("Koneksi langsung gagal. Mencoba auto-discover...")
        found = discover_mikrotik()
        if found:
            api = MikroTikAPI(found)
            if not api.connect(user, pwd):
                err("Gagal login ke MikroTik yang ditemukan")
                sys.exit(1)
        else:
            err("MikroTik tidak ditemukan di jaringan ini")
            info("Pastikan:")
            info("  1. MikroTik terhubung & menyala")
            info("  2. API service aktif: IP → Services → api")
            info("  3. IP MikroTik benar (factory default: 192.168.88.1)")
            sys.exit(1)

    ok(f"Terhubung! RouterOS {clr(api.ros_version, C.GREEN)} @ {clr(api.host, C.CYAN)}")
    SessionManager.save(api.host, user, pwd)

    # ── Loop Menu ─────────────────────────────────────────────
    while True:
        # Pastikan koneksi masih aktif sebelum tampilkan menu
        if not api.is_alive():
            warn("Koneksi terputus. Mencoba reconnect...")
            if not api.reconnect():
                err("Tidak bisa reconnect. Program berhenti.")
                break

        print_menu()
        choice = input(f"\n  {clr('Pilih menu: ', C.YELLOW)}").strip()

        # ── Keluar ───────────────────────────────────────────
        if choice == "0":
            ok("Sampai jumpa! Koneksi diputus.")
            api.disconnect()
            break

        # ── Reconnect manual ─────────────────────────────────
        if choice == "r":
            if api.reconnect():
                ok("Reconnect berhasil")
            else:
                err("Reconnect gagal — cek koneksi kabel/WiFi")
            continue

        # ── Jalankan modul ───────────────────────────────────
        matched = False
        for key, label, module in MENU:
            if choice == key and module is not None:
                matched = True
                try:
                    module.run(api)
                except KeyboardInterrupt:
                    print()
                    warn("Dibatalkan oleh user (Ctrl+C)")
                except RuntimeError as exc:
                    err(f"Error: {exc}")
                    # Jika error berkaitan koneksi, coba reconnect otomatis
                    if any(x in str(exc).lower()
                           for x in ("reconnect", "terputus", "koneksi", "fatal")):
                        warn("Mencoba reconnect...")
                        api.reconnect()
                except Exception as exc:
                    err(f"Error di modul '{label}': {exc}")

                input(f"\n  {clr('Tekan Enter untuk kembali ke menu...', C.DIM)}")
                break

        if not matched and choice not in ("0", "r"):
            warn(f"Pilihan '{choice}' tidak valid — masukkan angka 0–30 atau 'r'")


if __name__ == "__main__":
    main()
