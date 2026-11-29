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

from .ui      import (
    clr, C, header, section, ok, warn, err, info,
    show_banner, pad_ansi, mini_bar,
)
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


def _fetch_router_summary(api: MikroTikAPI) -> dict:
    """Ambil ringkasan cepat router untuk dashboard header."""
    summary = {
        "identity": "MikroTik",
        "board": "-",
        "version": api.ros_version or "?",
        "uptime": "-",
        "cpu": 0,
        "ram_used_pct": 0,
        "ram_free_mb": 0.0,
        "ram_total_mb": 0.0,
        "wan_ip": "-",
        "clients": 0,
    }
    try:
        res = api.cmd("/system/resource/print")
        if res:
            r = res[0]
            summary["board"] = r.get("board-name", "-")
            summary["version"] = r.get("version", summary["version"])
            summary["uptime"] = r.get("uptime", "-")
            cpu_raw = str(r.get("cpu-load", "0")).replace("%", "").strip()
            summary["cpu"] = int(cpu_raw) if cpu_raw.isdigit() else 0
            free_b = int(r.get("free-memory", 0) or 0)
            tot_b = int(r.get("total-memory", 1) or 1)
            summary["ram_free_mb"] = free_b / 1048576
            summary["ram_total_mb"] = tot_b / 1048576
            summary["ram_used_pct"] = int(round((tot_b - free_b) * 100 / tot_b))
    except Exception:
        pass

    try:
        ident = api.cmd("/system/identity/print")
        if ident:
            summary["identity"] = ident[0].get("name", "MikroTik")
    except Exception:
        pass

    try:
        addrs = api.cmd("/ip/address/print")
        for a in addrs:
            if a.get("interface") == "ether1":
                summary["wan_ip"] = a.get("address", "-").split("/")[0]
                break
    except Exception:
        pass

    try:
        leases = api.cmd("/ip/dhcp-server/lease/print")
        summary["clients"] = sum(1 for l in leases if l.get("status") == "bound")
    except Exception:
        pass

    return summary


def print_status_card(api: MikroTikAPI) -> None:
    """Tampilkan status card modern ala PM2 di atas menu."""
    s = _fetch_router_summary(api)
    W = 84

    def box_line(content: str) -> str:
        return f"  {clr('│', C.CYAN)} {pad_ansi(content, W - 2)} {clr('│', C.CYAN)}"

    status_badge = clr("● ONLINE", C.BOLD + C.GREEN)
    top_info = (
        f"{status_badge}  {clr(s['identity'], C.BOLD + C.WHITE)} "
        f"{clr('(' + s['board'] + ')', C.DIM)}   "
        f"{clr('ROS:', C.DIM)} {clr(s['version'], C.CYAN)}   "
        f"{clr('Uptime:', C.DIM)} {clr(s['uptime'], C.YELLOW)}"
    )
    net_info = (
        f"{clr('LAN:', C.DIM)} {clr(api.host, C.GREEN)}   "
        f"{clr('WAN:', C.DIM)} {clr(s['wan_ip'], C.CYAN)}   "
        f"{clr('Perangkat Aktif:', C.DIM)} {clr(str(s['clients']) + ' online', C.BOLD + C.WHITE)}"
    )
    ram_txt = f"{s['ram_used_pct']}% ({s['ram_free_mb']:.1f}/{s['ram_total_mb']:.0f} MB free)"
    res_info = (
        f"{clr('CPU:', C.DIM)} {mini_bar(s['cpu'], 10)} {clr(str(s['cpu']) + '%', C.WHITE)}   "
        f"{clr('RAM:', C.DIM)} {mini_bar(s['ram_used_pct'], 10)} {clr(ram_txt, C.WHITE)}"
    )

    print()
    print(f"  {clr('╭─', C.CYAN)} {clr('ROUTER STATUS', C.BOLD + C.CYAN)} {clr('─' * (W - 15) + '╮', C.CYAN)}")
    print(box_line(top_info))
    print(box_line(net_info))
    print(box_line(res_info))
    print(f"  {clr('╰' + '─' * W + '╯', C.CYAN)}")


def print_menu():
    """Tampilkan menu 2 kolom modern yang dikelompokkan berdasarkan fungsi."""
    menu_map = {k: label for k, label, _ in MENU if _ is not None}

    left_groups = [
        ("⚡ MONITORING & DIAGNOSTIK", ["1", "2", "3", "29", "12", "14", "8", "9", "10"]),
        ("🌐 JARINGAN, WIFI & LOKAL",  ["13", "23", "20", "21", "16", "19", "30"]),
    ]
    right_groups = [
        ("🛡️  KEAMANAN & KONTROL",      ["4", "25", "5", "22", "11", "24", "15", "18"]),
        ("🔧 SISTEM, BACKUP & CLI",    ["7", "27", "6", "26", "17", "28"]),
    ]

    def build_col(groups):
        lines = []
        for idx, (title, keys) in enumerate(groups):
            if idx > 0:
                lines.append("")
            lines.append(clr(title, C.BOLD + C.YELLOW))
            for k in keys:
                label = menu_map.get(k, "")
                key_str = clr(f"[{k:>2}]", C.CYAN)
                lines.append(f" {key_str} {clr(label, C.WHITE)}")
        return lines

    left_col = build_col(left_groups)
    right_col = build_col(right_groups)
    max_rows = max(len(left_col), len(right_col))
    while len(left_col) < max_rows:
        left_col.append("")
    while len(right_col) < max_rows:
        right_col.append("")

    COL_W = 40
    TOTAL_W = COL_W * 2 + 4
    print()
    print(f"  {clr('╭─', C.BLUE)} {clr('DAVA OPM — MENU UTAMA (30 MODUL)', C.BOLD + C.WHITE)} {clr('─' * (TOTAL_W - 35) + '╮', C.BLUE)}")
    for l_txt, r_txt in zip(left_col, right_col):
        print(
            f"  {clr('│', C.BLUE)} {pad_ansi(l_txt, COL_W)} "
            f"{clr('│', C.DIM)} {pad_ansi(r_txt, COL_W)} {clr('│', C.BLUE)}"
        )
    print(f"  {clr('├' + '─' * TOTAL_W + '┤', C.BLUE)}")
    ctrl_line = (
        f"  {clr('[r]', C.YELLOW)} Reconnect ulang     "
        f"{clr('[c]', C.CYAN)} Refresh status & clear     "
        f"{clr('[0]', C.RED)} Keluar"
    )
    print(f"  {clr('│', C.BLUE)} {pad_ansi(ctrl_line, TOTAL_W - 2)} {clr('│', C.BLUE)}")
    print(f"  {clr('╰' + '─' * TOTAL_W + '╯', C.BLUE)}")


# ══════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════
def main():
    os.system("cls" if os.name == "nt" else "clear")
    show_banner()

    print(f"""
  {clr('Topologi Jaringan:', C.BOLD)}
  Internet → {clr('Modem XPON (192.168.1.1)', C.YELLOW)} → MikroTik WAN → {clr('LAN (10.10.10.1)', C.GREEN)} → Perangkat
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

        print_status_card(api)
        print_menu()
        prompt_str = f"\n  {clr('dava-opm', C.BOLD + C.CYAN)} {clr('(' + api.host + ')', C.DIM)} {clr('❯', C.YELLOW)} "
        choice = input(prompt_str).strip().lower()

        # ── Keluar ───────────────────────────────────────────
        if choice == "0":
            ok("Sampai jumpa! Koneksi diputus.")
            api.disconnect()
            break

        # ── Clear & Refresh Status ───────────────────────────
        if choice == "c":
            os.system("cls" if os.name == "nt" else "clear")
            show_banner()
            continue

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

        if not matched and choice not in ("0", "r", "c"):
            warn(f"Pilihan '{choice}' tidak valid — masukkan angka 1–30, 'c', 'r', atau '0'")


if __name__ == "__main__":
    main()
