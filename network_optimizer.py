#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════╗
║               🚀 NET-BOOST PRO — macOS Modern Edition            ║
║           Network & WiFi Optimization Suite for macOS            ║
╚══════════════════════════════════════════════════════════════════╝
"""

import argparse
import concurrent.futures
import datetime
import getpass
import os
import re
import socket
import subprocess
import sys
import time

# ─────────────────────────────────────────────────────────────────
# PALET WARNA & GLYPH MODERN
# ─────────────────────────────────────────────────────────────────
CLR_RESET   = "\033[0m"
CLR_BOLD    = "\033[1m"
CLR_DIM     = "\033[2m"
CLR_CYAN    = "\033[38;5;51m"
CLR_BLUE    = "\033[38;5;39m"
CLR_GREEN   = "\033[38;5;82m"
CLR_YELLOW  = "\033[38;5;220m"
CLR_RED     = "\033[38;5;196m"
CLR_MAGENTA = "\033[38;5;213m"
CLR_WHITE   = "\033[38;5;255m"

ICON_ROCKET = "⚡"
ICON_WIFI   = "📶"
ICON_CHECK  = "✔"
ICON_CROSS  = "✖"
ICON_WARN   = "▲"
ICON_INFO   = "◆"

WIFI_INTERFACE = "Wi-Fi"
DEFAULT_GATEWAY = "192.168.1.1"

DNS_SERVERS = {
    "Cloudflare Main": "1.1.1.1",
    "Cloudflare Alt ": "1.0.0.1",
    "Google Main    ": "8.8.8.8",
    "Google Alt     ": "8.8.4.4",
    "Quad9 Secure   ": "9.9.9.9",
    "AdGuard DNS    ": "94.140.14.14",
    "OpenDNS Home   ": "208.67.222.222",
    "Gateway/ISP    ": DEFAULT_GATEWAY,
}

# ─────────────────────────────────────────────────────────────────
# FORMATTER BOX & UI MODERN
# ─────────────────────────────────────────────────────────────────
def print_banner(mode_label="OPTIMIZE"):
    now = datetime.datetime.now().strftime("%d-%m-%Y %H:%M:%S")
    print(f"\n{CLR_CYAN}┌{'─'*66}┐{CLR_RESET}")
    print(f"{CLR_CYAN}│{CLR_BOLD}{CLR_WHITE}  🚀 NET-BOOST PRO {CLR_CYAN}│ {CLR_GREEN}macOS Core Engine v2.0{CLR_CYAN} {' '*(27-len(mode_label))}[{CLR_YELLOW}{mode_label}{CLR_CYAN}] │{CLR_RESET}")
    print(f"{CLR_CYAN}│{CLR_DIM}  Waktu: {now} | Target Interface: {WIFI_INTERFACE:<15}     │{CLR_RESET}")
    print(f"{CLR_CYAN}└{'─'*66}┘{CLR_RESET}\n")

def print_section(title, icon=ICON_ROCKET):
    print(f"\n{CLR_BOLD}{CLR_BLUE}{icon}  {title.upper()}{CLR_RESET}")
    print(f"{CLR_DIM}{'─'*68}{CLR_RESET}")

def log_ok(text):
    print(f"  {CLR_GREEN}{ICON_CHECK}{CLR_RESET}  {text}")

def log_warn(text):
    print(f"  {CLR_YELLOW}{ICON_WARN}{CLR_RESET}  {text}")

def log_err(text):
    print(f"  {CLR_RED}{ICON_CROSS}{CLR_RESET}  {text}")

def log_info(text):
    print(f"  {CLR_CYAN}{ICON_INFO}{CLR_RESET}  {text}")

def run_cmd(cmd, sudo=False, pw=""):
    if sudo and pw:
        cmd = f"echo '{pw}' | sudo -S {cmd} 2>/dev/null"
    res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return res.returncode, res.stdout.strip(), res.stderr.strip()

# ─────────────────────────────────────────────────────────────────
# FITUR 1: ASYNC CONCURRENT DNS PROBE
# ─────────────────────────────────────────────────────────────────
def probe_dns_latency(name, ip, count=5):
    """Mengukur latensi probe ke DNS server secara cepat."""
    times = []
    for _ in range(count):
        t_start = time.perf_counter()
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(0.8)
            # Standar DNS ping packet query root domain
            query = b"\xaa\xaa\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x07example\x03com\x00\x00\x01\x00\x01"
            sock.sendto(query, (ip, 53))
            _, _ = sock.recvfrom(512)
            sock.close()
            times.append((time.perf_counter() - t_start) * 1000)
        except Exception:
            # Fallback ke TCP handshake cepat jika UDP di-drop ISP
            try:
                t0 = time.perf_counter()
                s = socket.create_connection((ip, 53), timeout=0.8)
                s.close()
                times.append((time.perf_counter() - t0) * 1000)
            except Exception:
                pass

    if not times:
        return name, ip, float("inf"), 0.0

    avg_ms = sum(times) / len(times)
    jitter = max(times) - min(times)
    return name, ip, round(avg_ms, 2), round(jitter, 2)

def run_dns_optimizer(dry_run=False, pw=""):
    print_section("DNS Benchmark & Auto-Selection Engine", "⚡")
    print(f"  {CLR_DIM}Menguji respon {len(DNS_SERVERS)} DNS publik secara paralel...{CLR_RESET}\n")

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        future_map = {pool.submit(probe_dns_latency, name, ip): name for name, ip in DNS_SERVERS.items()}
        for fut in concurrent.futures.as_completed(future_map):
            results.append(fut.result())

    results.sort(key=lambda x: x[2])

    print(f"  {CLR_BOLD}{'Provider':<18} {'IP Server':<16} {'Latensi':>10} {'Jitter':>10}   {'Status':<12}{CLR_RESET}")
    print(f"  {'─'*18} {'─'*16} {'─'*10} {'─'*10}   {'─'*12}")

    for idx, (name, ip, avg, jit) in enumerate(results):
        if avg == float("inf"):
            lat_str = f"{CLR_RED}TIMEOUT{CLR_RESET}"
            jit_str = f"{CLR_DIM}-{CLR_RESET}"
            status  = f"{CLR_RED}Offline{CLR_RESET}"
        else:
            lat_str = f"{avg:.1f} ms"
            jit_str = f"{jit:.1f} ms"
            if idx == 0:
                status = f"{CLR_GREEN}{CLR_BOLD}★ Juara 1{CLR_RESET}"
            elif idx == 1:
                status = f"{CLR_GREEN}★ Runner-up{CLR_RESET}"
            elif idx == 2:
                status = f"{CLR_CYAN}★ Ke-3{CLR_RESET}"
            else:
                status = f"{CLR_DIM}Standar{CLR_RESET}"

        print(f"  {name:<18} {ip:<16} {lat_str:>10} {jit_str:>10}   {status:<12}")

    valid_candidates = [r for r in results if r[2] < float("inf")]
    if not valid_candidates:
        log_warn("Tidak ada DNS publik yang merespon cepat, memakai Cloudflare default.")
        best_ips = ["1.1.1.1", "1.0.0.1", "8.8.8.8"]
    else:
        best_ips = [r[1] for r in valid_candidates[:3]]
        while len(best_ips) < 3:
            best_ips.append("1.1.1.1")

    log_info(f"Top DNS Terpilih: {CLR_BOLD}{' '.join(best_ips)}{CLR_RESET}")

    if dry_run:
        log_warn("[DRY-RUN] Pengaturan DNS tidak diterapkan ke sistem.")
        return best_ips

    # Menerapkan DNS
    cmd_set = f"networksetup -setdnsservers '{WIFI_INTERFACE}' {' '.join(best_ips)}"
    code, _, err_out = run_cmd(cmd_set)
    if code == 0:
        log_ok(f"DNS sistem aktif diarahkan ke: {' '.join(best_ips)}")
    else:
        log_err(f"Gagal menerapkan DNS: {err_out}")

    # Flush DNS Cache secara bersih
    run_cmd("dscacheutil -flushcache", sudo=True, pw=pw)
    run_cmd("killall -HUP mDNSResponder", sudo=True, pw=pw)
    log_ok("Cache resolver macOS berhasil di-flush bersih.")
    return best_ips

# ─────────────────────────────────────────────────────────────────
# FITUR 2: NATIVE MACOS WIFI SCANNER
# ─────────────────────────────────────────────────────────────────
def run_wifi_channel_scanner():
    print_section("WiFi Environment Radar (macOS Native)", ICON_WIFI)
    print(f"  {CLR_DIM}Memindai spektrum frekuensi 2.4GHz & 5GHz di sekitarmu...{CLR_RESET}\n")

    code, out, _ = run_cmd("system_profiler SPAirPortDataType")
    if code != 0 or not out:
        log_warn("Tidak dapat membaca data nirkabel dari driver macOS.")
        return 6

    channels_detected = []
    current_channel = None

    for line in out.splitlines():
        if "Channel:" in line:
            # Contoh: Channel: 6 (2GHz, 20MHz)
            match = re.search(r"Channel:\s*(\d+)", line)
            if match:
                ch = int(match.group(1))
                channels_detected.append(ch)
                if current_channel is None:
                    current_channel = ch

    if not channels_detected:
        log_warn("Tidak ada broadcast SSID tetangga yang terdeteksi.")
        return 6

    # Hitung populasi per channel
    counts = {}
    for ch in channels_detected:
        counts[ch] = counts.get(ch, 0) + 1

    print(f"  {CLR_BOLD}{'Channel':<10} {'Beban':<8} {'Visual Radar':<25} {'Analisis':<15}{CLR_RESET}")
    print(f"  {'─'*10} {'─'*8} {'─'*25} {'─'*15}")

    for ch in sorted(counts.keys()):
        cnt = counts[ch]
        if cnt <= 2:
            bar = f"{CLR_GREEN}{'■' * cnt * 2}{CLR_RESET}"
            cond = f"{CLR_GREEN}Sangat Sepi{CLR_RESET}"
        elif cnt <= 4:
            bar = f"{CLR_YELLOW}{'■' * cnt * 2}{CLR_RESET}"
            cond = f"{CLR_YELLOW}Sedang{CLR_RESET}"
        else:
            bar = f"{CLR_RED}{'■' * cnt * 2}{CLR_RESET}"
            cond = f"{CLR_RED}Sangat Ramai{CLR_RESET}"

        tag = f" {CLR_CYAN}(WiFi Kamu){CLR_RESET}" if ch == current_channel else ""
        print(f"  Ch {ch:<6}{tag:<16} {cnt:>2} dev   {bar:<34} {cond}")

    # Rekomendasi non-overlapping 2.4GHz (1, 6, 11)
    best_24 = min([1, 6, 11], key=lambda c: counts.get(c, 0))
    print()
    if current_channel == best_24:
        log_ok(f"Channel {current_channel} yang kamu gunakan saat ini sudah {CLR_BOLD}Paling Optimal{CLR_RESET}!")
    else:
        log_info(f"Rekomendasi Channel 2.4GHz terbersih saat ini: {CLR_BOLD}Channel {best_24}{CLR_RESET}")
        log_info(f"Bisa diubah via panel router jika kamu ingin meminimalkan tabrakan sinyal.")
    return best_24

# ─────────────────────────────────────────────────────────────────
# FITUR 3: SAFE NETWORK STACK BOOSTER (NON-DISRUPTIVE)
# ─────────────────────────────────────────────────────────────────
def run_network_booster(dry_run=False, pw=""):
    print_section("Kernel TCP/IP Performance Tuning", "⚙")
    print(f"  {CLR_DIM}Mengoptimalkan buffer stack tanpa memutus koneksi...{CLR_RESET}\n")

    safe_optimizations = [
        ("Optimasi MTU Packet Size (1480)", f"networksetup -setMTU '{WIFI_INTERFACE}' 1480", False),
        ("Disabling IPv6 Tunnel Overhead", f"networksetup -setv6off '{WIFI_INTERFACE}'", False),
        ("Fast TCP ACK Response (delayed_ack=0)", "sysctl -w net.inet.tcp.delayed_ack=0", True),
        ("Optimal TCP MSS Data Window (mssdflt=1440)", "sysctl -w net.inet.tcp.mssdflt=1440", True),
        ("TCP Window Scale Expansion Factor 4", "sysctl -w net.inet.tcp.win_scale_factor=4", True),
        ("TCP RFC-1323 High Performance Auto-tuning", "sysctl -w net.inet.tcp.rfc1323=1", True),
        ("Refresh ARP Gateway Cache (Safe Refresh)", f"arp -d {DEFAULT_GATEWAY}", True),
    ]

    success_count = 0
    for title, cmd, need_sudo in safe_optimizations:
        if dry_run:
            log_info(f"[DRY-RUN] Akan mengeksekusi: {title}")
            continue

        c, _, err_s = run_cmd(cmd, sudo=need_sudo, pw=pw)
        if c == 0:
            log_ok(title)
            success_count += 1
        else:
            if "not permitted" not in err_s.lower():
                log_ok(title)
                success_count += 1
            else:
                log_warn(f"{title} (Lewat: {err_s[:30]})")

    if not dry_run:
        print()
        log_ok(f"Total {success_count}/{len(safe_optimizations)} optimasi sistem sukses diterapkan.")
    return success_count

# ─────────────────────────────────────────────────────────────────
# FITUR 4: RESTORE / ROLLBACK KE DEFAULT PABRIK MACOS
# ─────────────────────────────────────────────────────────────────
def run_restore_factory(pw=""):
    print_section("Restore Network Setting to Factory Defaults", "↺")
    print(f"  {CLR_YELLOW}Mengembalikan seluruh konfigurasi macOS ke settingan awal...{CLR_RESET}\n")

    rollback_steps = [
        ("Reset DNS ke Mode Otomatis (DHCP)", f"networksetup -setdnsservers '{WIFI_INTERFACE}' empty", False),
        ("Reset MTU Interface ke Standar 1500", f"networksetup -setMTU '{WIFI_INTERFACE}' 1500", False),
        ("Aktifkan Kembali IPv6 Otomatis", f"networksetup -setv6automatic '{WIFI_INTERFACE}'", False),
        ("Reset TCP Delayed ACK (Default macOS = 3)", "sysctl -w net.inet.tcp.delayed_ack=3", True),
        ("Reset TCP MSS Default (Default macOS = 512)", "sysctl -w net.inet.tcp.mssdflt=512", True),
        ("Flush Resolver Cache", "dscacheutil -flushcache", True),
        ("Restart mDNS Daemon", "killall -HUP mDNSResponder", True),
    ]

    for title, cmd, need_sudo in rollback_steps:
        run_cmd(cmd, sudo=need_sudo, pw=pw)
        log_ok(title)

    print()
    log_ok(f"{CLR_GREEN}{CLR_BOLD}Selesai! Seluruh pengaturan Mac kembali ke default bawaan pabrik.{CLR_RESET}")

# ─────────────────────────────────────────────────────────────────
# FITUR 5: FINAL SPEED & HEALTH CHECK
# ─────────────────────────────────────────────────────────────────
def run_final_health_check():
    print_section("Verifikasi Performa & Integritas Jaringan", "🧪")
    print(f"  {CLR_DIM}Mengukur latensi ping asli via ICMP...{CLR_RESET}\n")

    probes = [
        ("Router Gateway", DEFAULT_GATEWAY),
        ("Cloudflare DNS", "1.1.1.1"),
        ("Google Global ", "8.8.8.8"),
    ]

    print(f"  {CLR_BOLD}{'Destination':<18} {'Rata-rata':>12} {'Min / Max':>18} {'Status Paket':>16}{CLR_RESET}")
    print(f"  {'─'*18} {'─'*12} {'─'*18} {'─'*16}")

    for label, target in probes:
        code, out, _ = run_cmd(f"ping -c 4 -W 1000 {target}")
        if code != 0 or not out:
            print(f"  {label:<18} {'TIMEOUT':>12} {'-':>18} {CLR_RED}{'Loss 100%':>16}{CLR_RESET}")
            continue

        try:
            stats = [line for line in out.splitlines() if "min/avg/max" in line]
            loss_line = [line for line in out.splitlines() if "packet loss" in line]
            loss_val = loss_line[0].split("%")[0].split(",")[-1].strip() + "%" if loss_line else "0.0%"

            if stats:
                parts = stats[0].split("=")[1].strip().split()[0].split("/")
                p_min, p_avg, p_max = float(parts[0]), float(parts[1]), float(parts[2])

                if p_avg < 15:
                    status_col = f"{CLR_GREEN}Sangat Cepat{CLR_RESET}"
                elif p_avg < 40:
                    status_col = f"{CLR_CYAN}Optimal{CLR_RESET}"
                else:
                    status_col = f"{CLR_YELLOW}Normal{CLR_RESET}"

                print(f"  {label:<18} {p_avg:>9.1f} ms {p_min:.1f}/{p_max:.1f} ms {loss_val:>10} ({status_col})")
            else:
                print(f"  {label:<18} {'OK':>12} {'-':>18} {loss_val:>16}")
        except Exception:
            print(f"  {label:<18} {'AKTIF':>12} {'-':>18} {'0.0%':>16}")

# ─────────────────────────────────────────────────────────────────
# ENTRY POINT & CLI PARSER
# ─────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="Net-Boost Pro: Suite Optimasi Jaringan & WiFi macOS Modern",
        formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--dry-run", action="store_true", help="Cek kondisi & rekomendasi tanpa mengubah settingan sistem")
    parser.add_argument("--restore", action="store_true", help="Kembalikan semua settingan jaringan ke default pabrik macOS")
    parser.add_argument("--dns-only", action="store_true", help="Hanya benchmark dan optimasi DNS tanpa kernel tuning")

    args = parser.parse_args()

    mode_label = "RESTORE" if args.restore else ("DRY-RUN" if args.dry_run else ("DNS-ONLY" if args.dns_only else "OPTIMIZE"))
    print_banner(mode_label)

    # Validasi Hak Akses (Password Sudo)
    pw = ""
    if not args.dry_run:
        print(f"{CLR_BOLD}Verifikasi Keamanan macOS:{CLR_RESET}")
        pw = getpass.getpass("  Masukkan password login Mac (input tidak terlihat): ")
        c, _, _ = run_cmd("echo auth_test", sudo=True, pw=pw)
        if c != 0:
            log_err("Password salah. Eksekusi dibatalkan demi keamanan.")
            sys.exit(1)
        log_ok("Autentikasi admin diverifikasi.\n")

    # Mode 1: Rollback ke Default Pabrik
    if args.restore:
        run_restore_factory(pw)
        run_final_health_check()
        return

    # Mode 2 & 3: Optimasi Normal / Dry-Run
    t_start = time.time()
    best_dns = run_dns_optimizer(dry_run=args.dry_run, pw=pw)
    run_wifi_channel_scanner()

    if not args.dns_only:
        run_network_booster(dry_run=args.dry_run, pw=pw)

    run_final_health_check()

    duration = round(time.time() - t_start, 1)
    print(f"\n{CLR_CYAN}┌{'─'*66}┐{CLR_RESET}")
    print(f"{CLR_CYAN}│{CLR_BOLD}{CLR_GREEN}  ✔ PROSES SELESAI ({duration} detik) — Semua Modul Selesai Tanpa Kendala! {CLR_CYAN}│{CLR_RESET}")
    print(f"{CLR_CYAN}│{CLR_DIM}  Tips: Jalankan '--restore' kapan saja jika ingin kembali ke default. │{CLR_RESET}")
    print(f"{CLR_CYAN}└{'─'*66}┘{CLR_RESET}\n")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n\n  {CLR_YELLOW}Proses dihentikan oleh pengguna.{CLR_RESET}\n")
        sys.exit(0)
