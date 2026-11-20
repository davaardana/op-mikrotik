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


def run(api):
    while True:
        queues = _list_queues(api)

        print()
        print(clr("  MENU QUEUE EDITOR:", C.BOLD + C.WHITE))
        print(f"  {clr('1', C.CYAN)} Edit max-limit queue")
        print(f"  {clr('2', C.CYAN)} Enable/Disable queue")
        print(f"  {clr('3', C.CYAN)} Tambah queue baru")
        print(f"  {clr('4', C.CYAN)} Hapus queue")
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
        else:
            warn("Pilihan tidak valid.")
