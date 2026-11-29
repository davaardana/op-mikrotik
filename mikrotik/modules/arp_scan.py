"""modules/arp_scan.py — [20] ARP Scanner, Vendor Lookup, Spoofing & Rogue Detector"""
import os
import json
from ..ui import clr, C, section, ok, warn, err, info, run_with_spinner
from ..vendor import lookup_with_fallback

KNOWN_MACS_PATH = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "backups", "known_macs.json")
)


def _load_known_macs() -> dict:
    if os.path.exists(KNOWN_MACS_PATH):
        try:
            with open(KNOWN_MACS_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_known_macs(data: dict) -> bool:
    try:
        os.makedirs(os.path.dirname(KNOWN_MACS_PATH), exist_ok=True)
        with open(KNOWN_MACS_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return True
    except Exception:
        return False


def _vendor_category(vendor: str) -> str:
    if vendor == "Apple":
        return "Apple"
    if vendor in ("Samsung", "Xiaomi", "Redmi", "POCO", "OPPO", "Realme", "OnePlus", "Vivo", "Huawei"):
        return "Android/Mobile"
    if vendor in ("TP-Link", "MikroTik", "ASUS", "Ubiquiti", "Tenda", "D-Link"):
        return "Network Device"
    if vendor in ("Intel", "Realtek", "Broadcom", "Dell", "HP", "Lenovo", "Acer"):
        return "PC/Laptop"
    if vendor == "Random MAC":
        return "Random MAC"
    return "Other/Unknown"


def _fetch(api):
    return (
        api.cmd("/ip/arp/print"),
        api.cmd("/ip/dhcp-server/lease/print"),
    )


def run(api):
    section("ARP Scanner, Spoofing & Rogue Device Detector [20]")

    try:
        arp_data, leases = run_with_spinner("Scanning tabel ARP & DHCP...", _fetch, api)

        dhcp_map = {}
        for l in leases:
            ip = l.get("address", "")
            if ip:
                dhcp_map[ip] = l

        entries = []
        ip_to_macs = {}
        mac_to_ips = {}
        for a in arp_data:
            ip = a.get("address", "")
            mac = a.get("mac-address", "").upper()
            iface = a.get("interface", "")
            if not ip or not mac:
                continue
            vendor = lookup_with_fallback(mac)
            hostname = dhcp_map.get(ip, {}).get("host-name", "─") or "─"
            status = dhcp_map.get(ip, {}).get("status", "arp-only")
            entries.append((ip, mac, vendor, hostname, status, iface))
            ip_to_macs.setdefault(ip, set()).add(mac)
            mac_to_ips.setdefault(mac, set()).add(ip)

        entries.sort(key=lambda x: tuple(int(p) for p in x[0].split(".") if p.isdigit()))

        if not entries:
            warn("Tidak ada entri ARP di tabel router")
            return

        known = _load_known_macs()
        has_whitelist = len(known) > 0

        print()
        print(f"  {clr('╭─ HASIL ARP SCAN & DETEKSI ANOMALI ───────────────────────────────────────────────────────╮', C.CYAN)}")
        print(f"  {clr('│', C.CYAN)} {'IP Address':<16} {'MAC Address':<18} {'Vendor':<15} {'Hostname':<17} {'Trust / Status':<17} {clr('│', C.CYAN)}")
        print(f"  {clr('├' + '─' * 90 + '┤', C.CYAN)}")

        vendor_summary = {}
        spoof_alerts = []
        rogue_list = []

        for ip, mac, vendor, hostname, status, iface in entries:
            vc = (
                C.WHITE if vendor == "Apple"
                else C.GREEN if _vendor_category(vendor) == "Android/Mobile"
                else C.CYAN if vendor == "MikroTik"
                else C.YELLOW if vendor == "Random MAC"
                else C.DIM
            )
            is_dup_ip = len(ip_to_macs.get(ip, set())) > 1
            is_known = mac in known or iface == "ether1"

            if is_dup_ip:
                spoof_alerts.append(f"IP {ip} dipakai oleh beberapa MAC ({', '.join(ip_to_macs[ip])})")
                trust_txt = clr("⚠ DUP IP!", C.RED)
            elif has_whitelist and not is_known:
                rogue_list.append((ip, mac, vendor, hostname))
                trust_txt = clr("⚠ ASING  ", C.RED)
            elif is_known:
                trust_txt = clr("✓ TRUSTED", C.GREEN)
            else:
                trust_txt = clr(status[:15].ljust(15), C.GREEN if status == "bound" else C.DIM)

            cat = _vendor_category(vendor)
            vendor_summary[cat] = vendor_summary.get(cat, 0) + 1

            print(
                f"  {clr('│', C.CYAN)} {ip:<16} {mac:<18} {clr(vendor[:14].ljust(15), vc)} "
                f"{hostname[:16]:<17} {trust_txt:<26} {clr('│', C.CYAN)}"
            )
        print(f"  {clr('╰' + '─' * 90 + '╯', C.CYAN)}")

        print()
        ok(f"Total: {len(entries)} entri ARP aktif")

        if spoof_alerts:
            for al in set(spoof_alerts):
                err(f"Indikasi ARP Spoofing / IP Conflict: {al}")
        else:
            ok("ARP Integrity: Bersih (tidak ada IP conflict / spoofing)")

        if has_whitelist:
            if rogue_list:
                warn(f"Terdeteksi {len(rogue_list)} perangkat ASING (belum ada di whitelist):")
                for rip, rmac, rvnd, rhn in rogue_list:
                    print(f"    • {clr(rip, C.RED)} ({rmac}) — {rvnd} [{rhn}]")
            else:
                ok(f"Semua perangkat lokal terdaftar di whitelist ({len(known)} MAC).")
        else:
            info("Whitelist perangkat rumah belum dibuat (semua dianggap netral).")

        print(f"\n  {clr('═══ Ringkasan Kategori ═══', C.BOLD + C.YELLOW)}")
        for cat, count in sorted(vendor_summary.items(), key=lambda x: -x[1]):
            bar = "█" * count
            print(f"  {cat:<18}: {clr(bar, C.CYAN)} {count}")

        print()
        if input(f"  {clr('Simpan semua MAC aktif saat ini ke Whitelist Terpercaya? [y/N]: ', C.YELLOW)}").strip().lower() == "y":
            new_known = dict(known)
            for ip, mac, vendor, hostname, _, iface in entries:
                if iface != "ether1":
                    new_known[mac] = {"hostname": hostname, "vendor": vendor, "last_ip": ip}
            if _save_known_macs(new_known):
                ok(f"Whitelist diperbarui ({len(new_known)} perangkat tersimpan di backups/known_macs.json) ✅")

    except Exception as exc:
        err(f"Gagal scan ARP: {exc}")
