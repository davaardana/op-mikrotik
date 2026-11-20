"""modules/arp_scan.py — [20] ARP Scanner + Identifikasi Vendor MAC"""
from ..ui import clr, C, section, ok, warn, info, run_with_spinner

# OUI database offline (3 oktet pertama MAC → vendor)
# Format: "XX:XX:XX" uppercase → nama vendor
OUI_DB = {
    # Apple
    "00:03:93": "Apple", "00:0A:27": "Apple", "00:0A:95": "Apple",
    "00:11:24": "Apple", "00:14:51": "Apple", "00:16:CB": "Apple",
    "00:17:F2": "Apple", "00:19:E3": "Apple", "00:1B:63": "Apple",
    "00:1C:B3": "Apple", "00:1D:4F": "Apple", "00:1E:52": "Apple",
    "00:1E:C2": "Apple", "00:1F:5B": "Apple", "00:1F:F3": "Apple",
    "00:21:E9": "Apple", "00:22:41": "Apple", "00:23:12": "Apple",
    "00:23:32": "Apple", "00:23:6C": "Apple", "00:23:DF": "Apple",
    "00:24:36": "Apple", "00:25:00": "Apple", "00:25:4B": "Apple",
    "00:25:BC": "Apple", "00:26:08": "Apple", "00:26:4A": "Apple",
    "00:26:B0": "Apple", "00:26:BB": "Apple", "00:30:65": "Apple",
    "04:0C:CE": "Apple", "04:15:52": "Apple", "04:26:65": "Apple",
    "04:48:9A": "Apple", "04:52:F3": "Apple", "04:54:53": "Apple",
    "04:69:F8": "Apple", "08:00:07": "Apple", "08:6D:41": "Apple",
    "0C:3E:9F": "Apple", "0C:4D:E9": "Apple", "0C:51:01": "Apple",
    "0C:74:C2": "Apple", "10:1C:0C": "Apple", "10:40:F3": "Apple",
    "10:94:BB": "Apple", "14:10:9F": "Apple", "14:5A:05": "Apple",
    "18:34:51": "Apple", "18:9E:FC": "Apple", "1C:36:BB": "Apple",
    "20:78:F0": "Apple", "24:AB:81": "Apple", "28:CF:DA": "Apple",
    "2C:BE:08": "Apple", "34:12:98": "Apple", "38:0F:4A": "Apple",
    "3C:07:54": "Apple", "40:3C:FC": "Apple", "44:00:10": "Apple",
    "48:60:BC": "Apple", "4C:57:CA": "Apple", "50:EA:D6": "Apple",
    "54:26:96": "Apple", "58:55:CA": "Apple", "5C:59:48": "Apple",
    "60:03:08": "Apple", "64:76:BA": "Apple", "68:AB:1E": "Apple",
    "6C:40:08": "Apple", "70:3E:AC": "Apple", "78:31:C1": "Apple",
    "7C:04:D0": "Apple", "80:00:6E": "Apple", "84:38:35": "Apple",
    "88:1F:A1": "Apple", "8C:00:6D": "Apple", "90:72:40": "Apple",
    "94:BF:2D": "Apple", "98:01:A7": "Apple", "9C:20:7B": "Apple",
    "A4:5E:60": "Apple", "A8:51:5B": "Apple", "AC:3C:0B": "Apple",
    "B0:65:BD": "Apple", "B4:18:D1": "Apple", "B8:09:8A": "Apple",
    "BC:52:B7": "Apple", "C0:CC:F8": "Apple", "C4:2C:03": "Apple",
    "C8:33:4B": "Apple", "CC:08:8D": "Apple", "D0:03:4B": "Apple",
    "D4:9A:20": "Apple", "D8:00:4D": "Apple", "DC:2B:2A": "Apple",
    "E0:5F:45": "Apple", "E4:98:D6": "Apple", "E8:04:0B": "Apple",
    "EC:35:86": "Apple", "F0:18:98": "Apple", "F4:F1:5A": "Apple",
    "F8:1E:DF": "Apple", "FC:25:3F": "Apple",
    # Samsung
    "00:07:AB": "Samsung", "00:12:47": "Samsung", "00:15:99": "Samsung",
    "00:17:C9": "Samsung", "00:1A:8A": "Samsung", "00:1D:25": "Samsung",
    "00:1E:7D": "Samsung", "00:21:19": "Samsung", "00:23:39": "Samsung",
    "00:24:54": "Samsung", "00:26:37": "Samsung", "08:08:C2": "Samsung",
    "0C:14:20": "Samsung", "10:1D:C0": "Samsung", "14:49:E0": "Samsung",
    "18:3A:2D": "Samsung", "1C:62:B8": "Samsung", "20:13:E0": "Samsung",
    "24:4B:03": "Samsung", "28:39:5E": "Samsung", "2C:AE:2B": "Samsung",
    "30:19:66": "Samsung", "34:14:5F": "Samsung", "38:16:D1": "Samsung",
    "3C:5A:B4": "Samsung", "40:0E:85": "Samsung", "44:F4:59": "Samsung",
    "48:5A:3F": "Samsung", "4C:66:41": "Samsung", "50:01:BB": "Samsung",
    "54:88:0E": "Samsung", "58:C3:8B": "Samsung", "5C:0A:5B": "Samsung",
    "60:6B:BD": "Samsung", "64:B3:10": "Samsung", "68:EB:AE": "Samsung",
    "6C:2F:2C": "Samsung", "70:28:8B": "Samsung", "74:45:8A": "Samsung",
    "78:1F:DB": "Samsung", "7C:0B:C6": "Samsung", "80:65:6D": "Samsung",
    "84:11:9E": "Samsung", "88:32:9B": "Samsung", "8C:71:F8": "Samsung",
    "90:18:7C": "Samsung", "94:51:03": "Samsung", "98:52:B1": "Samsung",
    "9C:3A:AF": "Samsung", "A0:0B:BA": "Samsung", "A4:EB:D3": "Samsung",
    "A8:7D:12": "Samsung", "AC:36:13": "Samsung", "B0:72:BF": "Samsung",
    "B4:3A:28": "Samsung", "B8:5E:7B": "Samsung", "BC:14:85": "Samsung",
    "C0:BD:D1": "Samsung", "C4:42:02": "Samsung", "C8:7F:54": "Samsung",
    "CC:07:AB": "Samsung", "D0:17:6A": "Samsung", "D4:88:90": "Samsung",
    "D8:57:EF": "Samsung", "DC:71:96": "Samsung", "E4:12:1D": "Samsung",
    "E8:50:8B": "Samsung", "EC:1F:72": "Samsung", "F0:72:EA": "Samsung",
    "F4:7B:5E": "Samsung", "F8:04:2E": "Samsung", "FC:00:12": "Samsung",
    # Xiaomi
    "00:9E:C8": "Xiaomi", "10:2A:B3": "Xiaomi", "14:F6:5A": "Xiaomi",
    "18:59:36": "Xiaomi", "20:82:C0": "Xiaomi", "28:6C:07": "Xiaomi",
    "2C:4D:54": "Xiaomi", "34:80:B3": "Xiaomi", "38:A4:ED": "Xiaomi",
    "3C:BD:3E": "Xiaomi", "40:31:3C": "Xiaomi", "44:A1:60": "Xiaomi",
    "50:64:2B": "Xiaomi", "54:48:E6": "Xiaomi", "58:44:98": "Xiaomi",
    "5C:E8:EB": "Xiaomi", "64:09:80": "Xiaomi", "68:DF:DD": "Xiaomi",
    "6C:5A:B0": "Xiaomi", "74:51:BA": "Xiaomi", "78:11:DC": "Xiaomi",
    "7C:1D:D9": "Xiaomi", "8C:BE:BE": "Xiaomi", "90:C6:9B": "Xiaomi",
    "98:FA:E3": "Xiaomi", "9C:99:A0": "Xiaomi", "A4:50:46": "Xiaomi",
    "AC:C1:EE": "Xiaomi", "B0:E2:35": "Xiaomi", "B4:0B:44": "Xiaomi",
    "C4:0B:CB": "Xiaomi", "C8:47:8C": "Xiaomi", "CC:2D:E0": "Xiaomi",
    "D4:97:0B": "Xiaomi", "D8:EB:97": "Xiaomi", "DC:44:27": "Xiaomi",
    "F0:B4:29": "Xiaomi", "F4:8B:32": "Xiaomi", "F8:A4:5F": "Xiaomi",
    "FC:64:BA": "Xiaomi",
    # OPPO / Realme / OnePlus (BBK Group)
    "00:1A:3F": "OPPO", "04:4F:4C": "OPPO", "0C:1D:AF": "OPPO",
    "10:BE:F5": "OPPO", "14:CC:20": "OPPO", "18:26:49": "OPPO",
    "1C:77:F6": "OPPO", "20:DF:B9": "OPPO", "24:4E:7B": "OPPO",
    "28:11:A5": "OPPO", "2C:5B:B8": "OPPO", "34:12:F9": "OPPO",
    "38:37:8B": "OPPO", "3C:49:37": "OPPO", "40:4E:36": "OPPO",
    "44:74:6C": "OPPO", "48:65:EE": "OPPO", "50:1E:2D": "OPPO",
    "54:35:30": "OPPO", "58:2D:34": "OPPO", "5C:4C:A9": "OPPO",
    "60:7E:CD": "OPPO", "64:0D:86": "OPPO", "68:3E:34": "OPPO",
    "6C:5C:3D": "Realme", "70:1C:E7": "Realme", "74:74:46": "OnePlus",
    "84:DB:2F": "OPPO",  "88:53:2E": "OPPO",  "8C:0D:76": "OPPO",
    "90:0A:1A": "OPPO",  "94:65:2D": "OPPO",  "9C:28:EF": "OPPO",
    "A0:36:BC": "OPPO",  "A4:50:46": "OPPO",  "A8:9C:ED": "OPPO",
    "AC:9B:0A": "OPPO",  "B0:E5:ED": "OPPO",  "B4:9D:0B": "OPPO",
    "B8:AD:3E": "OPPO",  "C0:EE:FB": "OPPO",  "C4:0B:CB": "OPPO",
    "C8:33:4B": "OPPO",  "CC:08:FB": "OPPO",  "DC:85:DE": "OPPO",
    "E8:BB:A8": "OPPO",  "EC:DF:3A": "OPPO",  "F4:60:E2": "OPPO",
    # Huawei
    "00:18:82": "Huawei", "00:1E:10": "Huawei", "00:25:9E": "Huawei",
    "04:02:1F": "Huawei", "04:75:03": "Huawei", "08:19:A6": "Huawei",
    "0C:37:DC": "Huawei", "10:C6:1F": "Huawei", "14:B9:68": "Huawei",
    "18:C5:8A": "Huawei", "1C:1D:67": "Huawei", "20:08:ED": "Huawei",
    "24:09:95": "Huawei", "28:31:52": "Huawei", "2C:AB:00": "Huawei",
    "30:D1:7E": "Huawei", "34:6B:D3": "Huawei", "38:37:8B": "Huawei",
    "3C:47:11": "Huawei", "40:4D:7F": "Huawei", "44:6A:2E": "Huawei",
    "48:DB:50": "Huawei", "4C:49:E3": "Huawei", "50:9F:27": "Huawei",
    "54:51:1B": "Huawei", "58:2A:F7": "Huawei", "5C:C3:07": "Huawei",
    "60:DE:44": "Huawei", "64:3E:8C": "Huawei", "68:A0:F6": "Huawei",
    "6C:8D:C1": "Huawei", "70:72:3C": "Huawei", "74:9D:8F": "Huawei",
    "78:1D:BA": "Huawei", "7C:7D:3D": "Huawei", "80:71:7A": "Huawei",
    "84:DB:AC": "Huawei", "88:E3:AB": "Huawei", "8C:34:FD": "Huawei",
    "90:67:1C": "Huawei", "94:DB:DA": "Huawei", "98:52:3D": "Huawei",
    "9C:28:EF": "Huawei", "A0:08:6F": "Huawei", "A4:C6:4F": "Huawei",
    # TP-Link
    "00:1D:0F": "TP-Link", "14:CC:20": "TP-Link", "18:A6:F7": "TP-Link",
    "1C:3B:F3": "TP-Link", "20:DC:E6": "TP-Link", "24:69:68": "TP-Link",
    "2C:3B:4F": "TP-Link", "30:B5:C2": "TP-Link", "34:60:F9": "TP-Link",
    "38:94:ED": "TP-Link", "3C:84:6A": "TP-Link", "40:8D:5C": "TP-Link",
    "44:94:FC": "TP-Link", "50:C7:BF": "TP-Link", "54:AF:97": "TP-Link",
    "58:00:E3": "TP-Link", "5C:63:BF": "TP-Link", "60:E3:27": "TP-Link",
    "64:70:02": "TP-Link", "6C:5A:B0": "TP-Link", "70:4F:57": "TP-Link",
    "74:EA:3A": "TP-Link", "78:A1:06": "TP-Link", "7C:8B:CA": "TP-Link",
    "80:8F:1D": "TP-Link", "84:16:F9": "TP-Link", "88:1D:FC": "TP-Link",
    "8C:21:0A": "TP-Link", "90:F6:52": "TP-Link", "94:D9:B3": "TP-Link",
    "98:DA:C4": "TP-Link", "9C:A6:15": "TP-Link", "A0:F3:C1": "TP-Link",
    "A4:2B:B0": "TP-Link", "A8:40:41": "TP-Link", "AC:84:C6": "TP-Link",
    "B0:95:8E": "TP-Link", "B4:B0:24": "TP-Link", "BC:46:99": "TP-Link",
    # Intel (WiFi cards)
    "00:02:B3": "Intel",   "00:03:47": "Intel",   "00:04:23": "Intel",
    "00:07:E9": "Intel",   "00:0C:F1": "Intel",   "00:0E:35": "Intel",
    "00:11:11": "Intel",   "00:12:F0": "Intel",   "00:13:02": "Intel",
    "00:13:20": "Intel",   "00:13:CE": "Intel",   "00:13:E8": "Intel",
    "00:15:17": "Intel",   "00:16:76": "Intel",   "00:16:EA": "Intel",
    "00:16:EB": "Intel",   "00:18:DE": "Intel",   "00:19:D1": "Intel",
    "00:19:D2": "Intel",   "00:1B:21": "Intel",   "00:1B:77": "Intel",
    "00:1C:BF": "Intel",   "00:1D:E0": "Intel",   "00:1E:64": "Intel",
    "00:1E:65": "Intel",   "00:1F:3B": "Intel",   "00:1F:3C": "Intel",
    "00:21:5C": "Intel",   "00:21:5D": "Intel",   "00:22:FA": "Intel",
    "00:23:14": "Intel",   "00:24:D7": "Intel",   "00:27:10": "Intel",
    # MikroTik
    "00:0C:42": "MikroTik", "2C:C8:1B": "MikroTik", "48:8F:5A": "MikroTik",
    "4C:5E:0C": "MikroTik", "6C:3B:6B": "MikroTik", "74:4D:28": "MikroTik",
    "78:9A:18": "MikroTik", "B8:69:F4": "MikroTik", "CC:2D:E0": "MikroTik",
    "D4:CA:6D": "MikroTik", "DC:2C:6E": "MikroTik", "E4:8D:8C": "MikroTik",
    # Realtek (common in cheap devices)
    "00:E0:4C": "Realtek",  "00:50:FC": "Realtek",
    # Broadcom
    "00:10:18": "Broadcom", "00:90:4C": "Broadcom",
    # Raspberry Pi
    "B8:27:EB": "Raspberry Pi", "DC:A6:32": "Raspberry Pi", "E4:5F:01": "Raspberry Pi",
}


def _lookup_vendor(mac: str) -> str:
    """Lookup vendor dari 3 oktet pertama MAC address."""
    oui = mac[:8].upper()
    return OUI_DB.get(oui, "Unknown")


def _vendor_category(vendor: str) -> str:
    """Kategori vendor untuk summary."""
    apple_v   = {"Apple"}
    android_v = {"Samsung", "Xiaomi", "OPPO", "Realme", "OnePlus", "Huawei"}
    network_v = {"TP-Link", "MikroTik"}
    pc_v      = {"Intel", "Realtek", "Broadcom"}
    other_v   = {"Raspberry Pi"}

    if vendor in apple_v:     return "Apple"
    if vendor in android_v:   return "Android"
    if vendor in network_v:   return "Network Device"
    if vendor in pc_v:        return "PC/Laptop"
    if vendor in other_v:     return "Other"
    return "Unknown"


def run(api):
    section("ARP Scanner + Identifikasi Vendor")

    try:
        arp_data, leases = run_with_spinner(
            "Scanning jaringan...", _fetch, api
        )

        # Gabungkan ARP + DHCP
        dhcp_map = {}  # ip -> lease dict
        for l in leases:
            ip = l.get("address", "")
            if ip:
                dhcp_map[ip] = l

        entries = []
        for a in arp_data:
            ip      = a.get("address", "")
            mac     = a.get("mac-address", "")
            iface   = a.get("interface", "")
            if not ip or not mac:
                continue
            vendor   = _lookup_vendor(mac)
            hostname = dhcp_map.get(ip, {}).get("host-name", "─")
            status   = dhcp_map.get(ip, {}).get("status", "arp-only")
            entries.append((ip, mac, vendor, hostname, status, iface))

        # Sort by IP
        entries.sort(key=lambda x: tuple(int(p) for p in x[0].split(".") if p.isdigit()))

        if not entries:
            warn("Tidak ada entri ARP di tabel router")
            return

        print(f"\n  {'IP Address':<18} {'MAC Address':<20} {'Vendor':<18} {'Hostname':<20} {'Status'}")
        print(clr("  " + "─" * 86, C.DIM))

        vendor_summary = {}
        for ip, mac, vendor, hostname, status, iface in entries:
            # Warna vendor
            if vendor == "Apple":       vc = C.WHITE
            elif vendor in ("Samsung", "Xiaomi", "OPPO", "Realme", "OnePlus"): vc = C.GREEN
            elif vendor == "MikroTik":  vc = C.CYAN
            elif vendor == "Unknown":   vc = C.DIM
            else:                       vc = C.YELLOW

            st_c = C.GREEN if status == "bound" else C.DIM
            cat  = _vendor_category(vendor)
            vendor_summary[cat] = vendor_summary.get(cat, 0) + 1

            print(f"  {clr(ip, C.CYAN):<27} {mac:<20} {clr(vendor, vc):<27} "
                  f"{hostname:<20} {clr(status, st_c)}")

        print()
        ok(f"Total: {len(entries)} perangkat terdeteksi di ARP table")

        # Summary vendor
        print(f"\n  {clr('═══ Ringkasan Vendor ═══', C.BOLD + C.YELLOW)}")
        for cat, count in sorted(vendor_summary.items(), key=lambda x: -x[1]):
            bar = "█" * count
            print(f"  {cat:<18}: {clr(bar, C.CYAN)} {count}")

    except Exception as exc:
        from ..ui import err
        err(f"Gagal scan ARP: {exc}")


def _fetch(api):
    return (
        api.cmd("/ip/arp/print"),
        api.cmd("/ip/dhcp-server/lease/print"),
    )
