"""
modules/traffic_report.py — Modul 29: Traffic Report per Perangkat
Lihat siapa yang paling banyak makan kuota hari ini.
Menggunakan /ip/accounting MikroTik untuk tracking per-IP.
"""

import os
import json
import datetime
from typing import Dict, List, Tuple, Optional
from ..ui import clr, C, section, ok, warn, err, info, run_with_spinner
from ..vendor import lookup_with_fallback

REPORT_DIR = os.path.normpath(
    os.path.join(os.path.dirname(__file__), '..', '..', 'backups', 'traffic')
)


# ── Helpers ──────────────────────────────────────────────────────────

def _fmt_bytes(b: int) -> str:
    """Format bytes ke unit yang terbaca manusia."""
    if b >= 1_073_741_824:
        return f"{b / 1_073_741_824:.2f} GB"
    if b >= 1_048_576:
        return f"{b / 1_048_576:.2f} MB"
    if b >= 1_024:
        return f"{b / 1_024:.1f} KB"
    return f"{b} B"


def _bar(val: int, max_val: int, width: int = 20) -> str:
    """Progress bar sederhana."""
    if max_val == 0:
        return "░" * width
    filled = int(width * val / max_val)
    return C.CYAN + "█" * filled + C.DIM + "░" * (width - filled) + C.RESET


def _get_leases(api) -> Dict[str, Tuple[str, str]]:
    """Ambil map IP → (hostname, mac)."""
    result = {}
    try:
        leases = api.cmd('/ip/dhcp-server/lease/print')
        for l in leases:
            ip  = l.get('address', '')
            mac = l.get('mac-address', '')
            hn  = l.get('host-name', '') or ''
            if ip:
                result[ip] = (hn, mac)
    except Exception:
        pass
    return result


def _enable_accounting(api) -> bool:
    """Aktifkan IP accounting jika belum aktif."""
    try:
        status = api.cmd('/ip/accounting/print')
        if status and status[0].get('enabled', 'false') != 'true':
            api.talk(['/ip/accounting/set',
                '=enabled=yes',
                '=account-local-traffic=yes',
                '=threshold=2048',
            ])
            info("IP Accounting diaktifkan.")
        return True
    except Exception as e:
        warn(f"Tidak bisa aktifkan accounting: {e}")
        return False


def _get_snapshot(api) -> List[Dict]:
    """Ambil snapshot traffic accounting."""
    try:
        # Trigger snapshot baru
        api.talk(['/ip/accounting/snapshot/take'])
        rows = api.cmd('/ip/accounting/snapshot/print')
        return rows
    except Exception as e:
        warn(f"Gagal ambil snapshot: {e}")
        return []


def _aggregate(rows: List[Dict], local_prefix: str = "10.10.10.") -> Dict[str, Dict]:
    """
    Agregasi traffic per IP lokal.
    Upload = src adalah IP lokal (kirim ke internet)
    Download = dst adalah IP lokal (terima dari internet)
    """
    stats: Dict[str, Dict] = {}

    for row in rows:
        src   = row.get('src-address', '')
        dst   = row.get('dst-address', '')
        try:
            byt = int(row.get('bytes', 0))
            pkt = int(row.get('packets', 0))
        except (ValueError, TypeError):
            byt, pkt = 0, 0

        # Upload: src adalah IP lokal
        if src.startswith(local_prefix) or src.startswith("192.168."):
            if src not in stats:
                stats[src] = {'upload': 0, 'download': 0, 'packets': 0}
            stats[src]['upload']  += byt
            stats[src]['packets'] += pkt

        # Download: dst adalah IP lokal
        if dst.startswith(local_prefix) or dst.startswith("192.168."):
            if dst not in stats:
                stats[dst] = {'upload': 0, 'download': 0, 'packets': 0}
            stats[dst]['download'] += byt
            stats[dst]['packets']  += pkt

    return stats


def _save_report(stats: Dict, leases: Dict, vendor_map: Dict) -> Optional[str]:
    """Simpan report ke JSON untuk histori."""
    try:
        os.makedirs(REPORT_DIR, exist_ok=True)
        fname = os.path.join(
            REPORT_DIR,
            f"traffic_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        payload = {
            'generated_at': datetime.datetime.now().isoformat(),
            'devices': []
        }
        for ip, s in stats.items():
            hn, mac = leases.get(ip, ('', ''))
            vendor  = vendor_map.get(ip, 'Unknown')
            payload['devices'].append({
                'ip': ip,
                'mac': mac,
                'hostname': hn,
                'vendor': vendor,
                'upload_bytes': s['upload'],
                'download_bytes': s['download'],
                'total_bytes': s['upload'] + s['download'],
                'packets': s['packets'],
            })
        payload['devices'].sort(key=lambda x: x['total_bytes'], reverse=True)
        with open(fname, 'w', encoding='utf-8') as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        return fname
    except Exception:
        return None


def _print_report(stats: Dict, leases: Dict) -> None:
    """Tampilkan tabel traffic report."""
    if not stats:
        warn("Tidak ada data traffic. Coba tunggu beberapa detik lalu refresh.")
        return

    # Buat daftar perangkat dengan info lengkap
    devices = []
    for ip, s in stats.items():
        hn, mac = leases.get(ip, ('', ip))
        vendor  = lookup_with_fallback(mac) if mac else 'Unknown'
        total   = s['upload'] + s['download']
        devices.append({
            'ip': ip, 'mac': mac, 'hostname': hn, 'vendor': vendor,
            'upload': s['upload'], 'download': s['download'],
            'total': total, 'packets': s['packets']
        })

    # Urutkan dari total terbesar
    devices.sort(key=lambda x: x['total'], reverse=True)
    max_total = devices[0]['total'] if devices else 1

    print()
    print(clr("  ╔══════════════════════════════════════════════════════════════════════╗", C.BLUE))
    print(clr("  ║              TRAFFIC REPORT — Penggunaan Kuota per Perangkat        ║", C.BLUE))
    print(clr("  ╚══════════════════════════════════════════════════════════════════════╝", C.BLUE))
    print()

    # Header
    hdr = f"  {'#':<3} {'IP':<16} {'Perangkat':<22} {'Vendor':<12} {'↑ Upload':<12} {'↓ Download':<12} {'Total':<10} Bar"
    print(clr(hdr, C.YELLOW))
    print(clr("  " + "─" * 100, C.DIM))

    for rank, dev in enumerate(devices, 1):
        name  = (dev['hostname'] or dev['ip'])[:20]
        vnd   = dev['vendor'][:10]
        up    = _fmt_bytes(dev['upload'])
        dl    = _fmt_bytes(dev['download'])
        tot   = _fmt_bytes(dev['total'])
        bar   = _bar(dev['total'], max_total, 18)

        # Warna rank
        if rank == 1:
            rank_c = C.RED
        elif rank == 2:
            rank_c = C.YELLOW
        elif rank == 3:
            rank_c = C.GREEN
        else:
            rank_c = C.DIM

        print(
            f"  {clr(str(rank), rank_c):<12} "
            f"{clr(dev['ip'], C.CYAN):<26} "
            f"{name:<22} "
            f"{clr(vnd, C.DIM):<20} "
            f"{clr(up, C.GREEN):<20} "
            f"{clr(dl, C.BLUE):<20} "
            f"{clr(tot, C.WHITE):<18} "
            f"{bar}"
        )

    print(clr("  " + "─" * 100, C.DIM))

    # Ringkasan total
    grand_total = sum(d['total'] for d in devices)
    grand_up    = sum(d['upload'] for d in devices)
    grand_dl    = sum(d['download'] for d in devices)
    print(f"\n  {'Total jaringan':<42} "
          f"{clr(_fmt_bytes(grand_up), C.GREEN):<20} "
          f"{clr(_fmt_bytes(grand_dl), C.BLUE):<20} "
          f"{clr(_fmt_bytes(grand_total), C.WHITE)}")

    if devices:
        print(f"\n  🏆 Pemakai terbesar: "
              f"{clr(devices[0]['hostname'] or devices[0]['ip'], C.RED)} "
              f"({clr(_fmt_bytes(devices[0]['total']), C.WHITE)})")

    return devices


def _update_persistent_history(stats: Dict, leases: Dict) -> Dict[str, Dict]:
    """Akumulasikan snapshot ke backups/traffic/history.json (lintas reboot)."""
    os.makedirs(REPORT_DIR, exist_ok=True)
    hist_path = os.path.join(REPORT_DIR, "history.json")
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    hist = {"days": {}}
    if os.path.exists(hist_path):
        try:
            with open(hist_path, "r", encoding="utf-8") as f:
                hist = json.load(f)
        except Exception:
            hist = {"days": {}}

    day_map = hist.setdefault("days", {}).setdefault(today, {})
    for ip, s in stats.items():
        hn, mac = leases.get(ip, ("", ""))
        vendor = lookup_with_fallback(mac) if mac else "Unknown"
        entry = day_map.setdefault(ip, {
            "hostname": hn or ip,
            "vendor": vendor,
            "upload": 0,
            "download": 0,
            "packets": 0,
        })
        if hn:
            entry["hostname"] = hn
        entry["vendor"] = vendor
        entry["upload"] += s["upload"]
        entry["download"] += s["download"]
        entry["packets"] += s["packets"]

    try:
        with open(hist_path, "w", encoding="utf-8") as f:
            json.dump(hist, f, indent=2, ensure_ascii=False)
    except Exception:
        pass
    return day_map


def run(api) -> None:
    section("Traffic Report — Penggunaan Kuota per Perangkat [29]")

    # 1. Aktifkan accounting
    info("Mengaktifkan IP Accounting (jika belum aktif)...")
    if not _enable_accounting(api):
        err("IP Accounting tidak tersedia di router ini.")
        return

    # 2. Ambil data
    leases  = None
    rows    = None

    def _fetch():
        nonlocal leases, rows
        leases = _get_leases(api)
        rows   = _get_snapshot(api)

    run_with_spinner("Mengambil data traffic dari router...", _fetch)

    if rows is None:
        err("Gagal mengambil data traffic.")
        return

    if not rows:
        warn("Belum ada data traffic (accounting baru diaktifkan).")
        info("Tunggu beberapa detik lalu jalankan lagi — router sedang mulai merekam.")
        return

    # Deteksi prefix LAN
    local_prefix = "10.10.10."
    for ip in leases:
        if ip.startswith("192.168."):
            local_prefix = ip[:ip.rfind('.') + 1]
            break

    # 3. Agregasi & tampilkan snapshot saat ini
    stats = _aggregate(rows, local_prefix)
    if not stats:
        warn("Tidak ada traffic lokal yang tercatat.")
        info("Coba gunakan internet sebentar lalu refresh.")
        return

    devices = _print_report(stats, leases)

    # 4. Akumulasi ke histori harian (lintas reboot)
    day_map = _update_persistent_history(stats, leases)
    if day_map:
        today = datetime.datetime.now().strftime("%Y-%m-%d")
        print(f"\n  {clr(f'📊 AKUMULASI KUOTA HARI INI ({today}) — TERSIMPAN LINTAS REBOOT:', C.BOLD + C.YELLOW)}")
        sorted_day = sorted(day_map.items(), key=lambda x: x[1]["upload"] + x[1]["download"], reverse=True)
        for ip, d in sorted_day[:8]:
            tot = d["upload"] + d["download"]
            print(f"    • {clr(ip, C.CYAN):<24} {d['hostname'][:18]:<18} "
                  f"↑{_fmt_bytes(d['upload']):<10} ↓{_fmt_bytes(d['download']):<10} Total: {clr(_fmt_bytes(tot), C.WHITE)}")

    print()
    choice = input(f"  {clr('Simpan snapshot terpisah ke JSON? [y/N]: ', C.DIM)}").strip().lower()
    if choice == 'y' and devices:
        vendor_map = {d['ip']: d['vendor'] for d in devices}
        path = _save_report(stats, leases, vendor_map)
        if path:
            ok(f"Report disimpan: {clr(path, C.GREEN)}")
        else:
            warn("Gagal menyimpan report.")
