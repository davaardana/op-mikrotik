"""
queue_editor.py — Menu [22] Queue / QoS Editor
Kelola Simple Queues: list, edit max-limit, enable/disable, tambah, hapus.
"""
from ..ui import clr, C, section, ok, warn, err, info, run_with_spinner


def _format_limit(val: str) -> str:
    """Format raw limit value jadi readable. Misal: 5000000 -> 5M."""
    if not val or val == "0":
        return "unlimited"
    val = str(val).upper()
    # Sudah dalam bentuk xM/xK
    if val.endswith("M") or val.endswith("K") or val.endswith("G"):
        return val
    # Angka polos (bps)
    try:
        bps = int(val)
        if bps >= 1_000_000:
            mbps = bps / 1_000_000
            return f"{mbps:.1f}M" if mbps != int(mbps) else f"{int(mbps)}M"
        elif bps >= 1_000:
            kbps = bps / 1_000
            return f"{kbps:.0f}K"
        return f"{bps}bps"
    except Exception:
        return val


def _list_queues(api):
    """Ambil dan tampilkan semua simple queues."""
    section("Daftar Simple Queues")
    try:
        queues = run_with_spinner("Mengambil data queue...", lambda: api.cmd("/queue/simple/print"))
    except Exception as e:
        err(f"Gagal mengambil queue: {e}")
        return []

    if not queues:
        warn("Tidak ada simple queue yang ditemukan.")
        return []

    header = f"{'No':>3}  {'Nama':<25} {'Target':<20} {'Download':>10} {'Upload':>10} {'Status':<10}"
    print()
    print(clr(header, C.BOLD + C.CYAN))
    print(clr("─" * 85, C.DIM))

    for idx, q in enumerate(queues, start=1):
        name = q.get("name", "?")
        target = q.get("target", "-")
        max_limit = q.get("max-limit", "0/0")
        # max-limit biasanya "download/upload"
        if "/" in str(max_limit):
            parts = max_limit.split("/")
            dl = _format_limit(parts[0])
            ul = _format_limit(parts[1]) if len(parts) > 1 else "?"
        else:
            dl = _format_limit(max_limit)
            ul = "-"

        disabled = q.get("disabled", "false")
        is_disabled = disabled in ("true", True, "yes")
        status_str = clr("disabled", C.RED) if is_disabled else clr("enabled", C.GREEN)
        color = C.DIM if is_disabled else C.WHITE

        row = f"{idx:>3}  {name:<25} {target:<20} {dl:>10} {ul:>10}  "
        print(clr(row, color) + status_str)

    print(clr("─" * 85, C.DIM))
    return queues


def _edit_limit(api, queues):
    """Edit max-limit queue tertentu."""
    if not queues:
        warn("Tidak ada queue untuk diedit.")
        return
    try:
        num = int(input(f"\n  Nomor queue yang ingin diedit (1-{len(queues)}): ").strip())
        if num < 1 or num > len(queues):
            err("Nomor tidak valid.")
            return
    except ValueError:
        err("Input tidak valid.")
        return

    q = queues[num - 1]
    name = q.get("name", "?")
    old_limit = q.get("max-limit", "0/0")
    info(f"Queue: {clr(name, C.BOLD + C.CYAN)} | Max-limit saat ini: {clr(old_limit, C.YELLOW)}")
    new_limit = input("  Masukkan max-limit baru (format: download/upload, misal 5M/2M): ").strip()
    if not new_limit:
        warn("Dibatalkan.")
        return

    try:
        run_with_spinner(f"Mengatur max-limit {name}...", lambda: api.cmd(
            "/queue/simple/set",
            **{"numbers": q.get(".id"), "max-limit": new_limit}
        ))
        ok(f"Max-limit {clr(name, C.CYAN)} berhasil diubah ke {clr(new_limit, C.GREEN)}")
    except Exception as e:
        err(f"Gagal mengubah max-limit: {e}")


def _toggle_queue(api, queues):
    """Enable atau disable queue."""
    if not queues:
        warn("Tidak ada queue.")
        return
    try:
        num = int(input(f"\n  Nomor queue yang ingin di-toggle (1-{len(queues)}): ").strip())
        if num < 1 or num > len(queues):
            err("Nomor tidak valid.")
            return
    except ValueError:
        err("Input tidak valid.")
        return

    q = queues[num - 1]
    name = q.get("name", "?")
    is_disabled = q.get("disabled", "false") in ("true", True, "yes")
    action = "enable" if is_disabled else "disable"
    action_label = clr("enable", C.GREEN) if is_disabled else clr("disable", C.RED)

    konfirmasi = input(f"  {action_label} queue {clr(name, C.BOLD + C.CYAN)}? (y/N): ").strip().lower()
    if konfirmasi != "y":
        warn("Dibatalkan.")
        return

    try:
        path = f"/queue/simple/{action}"
        run_with_spinner(f"Memproses...", lambda: api.cmd(path, **{"numbers": q.get(".id")}))
        ok(f"Queue {clr(name, C.CYAN)} berhasil di-{action}d.")
    except Exception as e:
        err(f"Gagal toggle queue: {e}")


def _add_queue(api):
    """Tambah simple queue baru."""
    section("Tambah Queue Baru")
    name = input("  Nama queue: ").strip()
    if not name:
        warn("Dibatalkan.")
        return
    target = input("  Target IP/Subnet (misal: 192.168.1.10/32 atau 192.168.1.0/24): ").strip()
    if not target:
        warn("Dibatalkan.")
        return
    max_limit = input("  Max-limit (format: download/upload, misal 10M/5M): ").strip()
    if not max_limit:
        max_limit = "0/0"

    try:
        run_with_spinner("Menambah queue...", lambda: api.cmd(
            "/queue/simple/add",
            name=name,
            target=target,
            **{"max-limit": max_limit}
        ))
        ok(f"Queue {clr(name, C.GREEN)} berhasil ditambahkan.")
    except Exception as e:
        err(f"Gagal menambah queue: {e}")


def _delete_queue(api, queues):
    """Hapus queue berdasarkan nomor."""
    if not queues:
        warn("Tidak ada queue untuk dihapus.")
        return
    try:
        num = int(input(f"\n  Nomor queue yang ingin dihapus (1-{len(queues)}): ").strip())
        if num < 1 or num > len(queues):
            err("Nomor tidak valid.")
            return
    except ValueError:
        err("Input tidak valid.")
        return

    q = queues[num - 1]
    name = q.get("name", "?")
    konfirmasi = input(f"  Hapus queue {clr(name, C.BOLD + C.RED)}? Tindakan ini tidak bisa dibatalkan. (y/N): ").strip().lower()
    if konfirmasi != "y":
        warn("Dibatalkan.")
        return

    try:
        run_with_spinner(f"Menghapus queue {name}...", lambda: api.cmd(
            "/queue/simple/remove", **{"numbers": q.get(".id")}
        ))
        ok(f"Queue {clr(name, C.CYAN)} berhasil dihapus.")
    except Exception as e:
        err(f"Gagal menghapus queue: {e}")


def _install_antilag_qos(api):
    """Pasang Mangle + Queue Tree + PCQ Anti-Lag (Prioritas Gaming/DNS/ICMP)."""
    section("Anti-Lag QoS Wizard (Mangle + Queue Tree + PCQ)")
    info("Memisahkan prioritas ICMP/DNS/Gaming UDP (Priority 1) di atas Download Berat (Priority 8).")
    dl = input(f"  {clr('Total Download ISP kamu [20M]: ', C.YELLOW)}").strip() or "20M"
    ul = input(f"  {clr('Total Upload ISP kamu [15M]: ', C.YELLOW)}").strip() or "15M"

    if input(f"  {clr(f'Pasang QoS Anti-Lag ({dl}/{ul}) sekarang? [y/N]: ', C.GREEN)}").strip().lower() != "y":
        warn("Dibatalkan.")
        return

    try:
        # 1. Buat PCQ types jika belum ada
        existing_qt = {q.get("name") for q in api.cmd("/queue/type/print")}
        if "pcq-download-dava" not in existing_qt:
            api.cmd("/queue/type/add", name="pcq-download-dava", kind="pcq", **{"pcq-classifier": "dst-address"})
        if "pcq-upload-dava" not in existing_qt:
            api.cmd("/queue/type/add", name="pcq-upload-dava", kind="pcq", **{"pcq-classifier": "src-address"})

        # 2. Pasang Mangle marking untuk DNS/ICMP/UDP-Gaming vs General
        existing_mangle = {m.get("comment", "") for m in api.cmd("/ip/firewall/mangle/print")}
        mangles = [
            {"chain": "prerouting", "protocol": "icmp", "action": "mark-packet", "new-packet-mark": "dava-prio-high", "passthrough": "no", "comment": "dava-qos: icmp high"},
            {"chain": "prerouting", "protocol": "udp", "dst-port": "53", "action": "mark-packet", "new-packet-mark": "dava-prio-high", "passthrough": "no", "comment": "dava-qos: dns high"},
            {"chain": "prerouting", "protocol": "udp", "dst-port": "3478-3497,5000-5500,7000-9000,14000-14020,27000-27100", "action": "mark-packet", "new-packet-mark": "dava-prio-high", "passthrough": "no", "comment": "dava-qos: gaming/call high"},
            {"chain": "prerouting", "packet-mark": "no-mark", "action": "mark-packet", "new-packet-mark": "dava-prio-normal", "passthrough": "yes", "comment": "dava-qos: normal traffic"},
        ]
        for m in mangles:
            if m["comment"] not in existing_mangle:
                api.cmd("/ip/firewall/mangle/add", **m)

        # 3. Queue Tree Download & Upload
        existing_tree = {t.get("name") for t in api.cmd("/queue/tree/print")}
        trees = [
            {"name": "DAVA-DL-PARENT", "parent": "bridge", "max-limit": dl, "comment": "dava-qos"},
            {"name": "DAVA-DL-PRIO1-GAME", "parent": "DAVA-DL-PARENT", "packet-mark": "dava-prio-high", "priority": "1", "queue": "pcq-download-dava", "comment": "dava-qos"},
            {"name": "DAVA-DL-NORMAL", "parent": "DAVA-DL-PARENT", "packet-mark": "dava-prio-normal", "priority": "6", "queue": "pcq-download-dava", "comment": "dava-qos"},
            {"name": "DAVA-UL-PARENT", "parent": "ether1", "max-limit": ul, "comment": "dava-qos"},
            {"name": "DAVA-UL-PRIO1-GAME", "parent": "DAVA-UL-PARENT", "packet-mark": "dava-prio-high", "priority": "1", "queue": "pcq-upload-dava", "comment": "dava-qos"},
            {"name": "DAVA-UL-NORMAL", "parent": "DAVA-UL-PARENT", "packet-mark": "dava-prio-normal", "priority": "6", "queue": "pcq-upload-dava", "comment": "dava-qos"},
        ]
        for t in trees:
            if t["name"] not in existing_tree:
                api.cmd("/queue/tree/add", **t)

        ok("Anti-Lag QoS (Mangle + Queue Tree + PCQ) berhasil diaktifkan! ⚡")
    except Exception as e:
        err(f"Gagal memasang QoS Wizard: {e}")


def _remove_antilag_qos(api):
    """Hapus semua rule QoS Wizard buatan DAVA OPM."""
    try:
        removed = 0
        for t in api.cmd("/queue/tree/print"):
            if t.get("comment") == "dava-qos" or t.get("name", "").startswith("DAVA-"):
                api.cmd("/queue/tree/remove", numbers=t.get(".id"))
                removed += 1
        for m in api.cmd("/ip/firewall/mangle/print"):
            if m.get("comment", "").startswith("dava-qos"):
                api.cmd("/ip/firewall/mangle/remove", numbers=m.get(".id"))
                removed += 1
        ok(f"QoS Anti-Lag dibersihkan ({removed} item dihapus).")
    except Exception as e:
        err(f"Gagal menghapus QoS Wizard: {e}")


def run(api):
    while True:
        queues = _list_queues(api)

        print()
        print(clr("  MENU QUEUE & QOS ENGINE:", C.BOLD + C.WHITE))
        print(f"  {clr('1', C.CYAN)} Edit max-limit queue")
        print(f"  {clr('2', C.CYAN)} Enable/Disable queue")
        print(f"  {clr('3', C.CYAN)} Tambah queue baru")
        print(f"  {clr('4', C.CYAN)} Hapus queue")
        print(f"  {clr('5', C.GREEN)} ⚡ Anti-Lag QoS Wizard (Mangle + Queue Tree + PCQ)")
        print(f"  {clr('6', C.RED)} Hapus Anti-Lag QoS Wizard")
        print(f"  {clr('0', C.DIM)} Kembali")
        print()

        pilihan = input("  Pilihan: ").strip()

        if pilihan == "0":
            break
        elif pilihan == "1":
            _edit_limit(api, queues)
        elif pilihan == "2":
            _toggle_queue(api, queues)
        elif pilihan == "3":
            _add_queue(api)
        elif pilihan == "4":
            _delete_queue(api, queues)
        elif pilihan == "5":
            _install_antilag_qos(api)
        elif pilihan == "6":
            _remove_antilag_qos(api)
        else:
            warn("Pilihan tidak valid.")
