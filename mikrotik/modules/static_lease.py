"""modules/static_lease.py — Modul 5: Kelola Static DHCP Lease (IP tetap)"""
import re
from ..ui import clr, C, section, ok, warn, err


def run(api):
    section("Kelola Static DHCP Lease")

    SUB = [
        ("1", "Lihat semua static lease"),
        ("2", "Tambah static lease (IP tetap untuk perangkat)"),
        ("3", "Hapus static lease"),
        ("0", "Kembali"),
    ]

    while True:
        print()
        for key, label in SUB:
            print(f"  {clr(f'[{key}]', C.CYAN)} {label}")
        ch = input(f"\n  {clr('Pilih: ', C.YELLOW)}").strip()

        if ch == "0":
            break

        elif ch == "1":
            _list_static(api)

        elif ch == "2":
            _add_static(api)

        elif ch == "3":
            _remove_static(api)


def _list_static(api):
    leases = api.cmd("/ip/dhcp-server/lease/print")
    static = [l for l in leases if l.get("dynamic", "true") == "false"]
    if not static:
        warn("Tidak ada static lease")
        return
    print(f"\n  {'No':<4} {'IP':<18} {'MAC':<20} {'Comment'}")
    print(clr("  " + "─" * 60, C.DIM))
    for i, l in enumerate(static, 1):
        print(f"  {i:<4} {clr(l.get('address','?'), C.CYAN):<27} "
              f"{l.get('mac-address','?'):<20} {l.get('comment','')}")


def _add_static(api):
    mac  = input(f"  {clr('MAC Address (XX:XX:XX:XX:XX:XX): ', C.YELLOW)}").strip()
    if not re.match(r"([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", mac):
        err("Format MAC tidak valid (contoh: AA:BB:CC:DD:EE:FF)")
        return
    ip   = input(f"  {clr('IP Address yg diinginkan (192.168.88.x): ', C.YELLOW)}").strip()
    name = input(f"  {clr('Nama / Komentar perangkat: ', C.YELLOW)}").strip()
    try:
        api.cmd("/ip/dhcp-server/lease/add",
                **{"address": ip, "mac-address": mac,
                   "server": "dhcp-server-lan", "comment": name})
        ok(f"Static lease ditambahkan: {clr(ip, C.GREEN)} → {mac} ({name})")
    except Exception as e:
        err(f"Gagal tambah lease: {e}")


def _remove_static(api):
    leases = api.cmd("/ip/dhcp-server/lease/print")
    static = [l for l in leases if l.get("dynamic", "true") == "false"]
    if not static:
        warn("Tidak ada static lease")
        return
    for i, l in enumerate(static, 1):
        print(f"  [{i}] {l.get('address','?')} — "
              f"{l.get('mac-address','?')} — {l.get('comment','')}")
    ch = input(f"  {clr('Nomor yang ingin dihapus (Enter = batal): ', C.RED)}").strip()
    if not ch:
        return
    try:
        idx = int(ch) - 1
        assert 0 <= idx < len(static)
        did = static[idx].get(".id", "")
        api.cmd("/ip/dhcp-server/lease/remove", **{"numbers": did})
        ok("Static lease dihapus ✅")
    except (ValueError, AssertionError):
        err("Nomor tidak valid")
    except Exception as e:
        err(f"Gagal hapus: {e}")
