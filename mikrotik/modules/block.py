"""modules/block.py — Modul 4: Blokir / Buka Blokir Perangkat + Instant Session Killer"""
from ..ui import clr, C, section, ok, warn, err, info
from ..vendor import lookup_with_fallback


def kill_active_connections(api, ip: str) -> int:
    """Putuskan semua koneksi aktif di conntrack milik IP tertentu secara instan."""
    if not ip or ip == "?":
        return 0
    killed = 0
    try:
        conns = api.cmd("/ip/firewall/connection/print")
        ids_to_kill = []
        for c in conns:
            src = c.get("src-address", "").split(":")[0]
            dst = c.get("dst-address", "").split(":")[0]
            if src == ip or dst == ip:
                cid = c.get(".id")
                if cid:
                    ids_to_kill.append(cid)
        for cid in ids_to_kill:
            try:
                api.cmd("/ip/firewall/connection/remove", numbers=cid)
                killed += 1
            except Exception:
                pass
    except Exception:
        pass
    return killed


def run(api):
    section("Blokir / Buka Blokir Perangkat [4]")
    try:
        leases = api.cmd("/ip/dhcp-server/lease/print")
        if not leases:
            warn("Tidak ada perangkat di DHCP lease")
            return

        print()
        print(f"  {clr('╭─ DAFTAR PERANGKAT (INSTANT BLOCK + SESSION KILLER) ────────────────────────╮', C.CYAN)}")
        print(f"  {clr('│', C.CYAN)} {'No':<3} {'IP':<16} {'MAC':<18} {'Vendor':<12} {'Hostname':<16} {'Status':<10} {clr('│', C.CYAN)}")
        print(f"  {clr('├' + '─' * 80 + '┤', C.CYAN)}")

        for i, d in enumerate(leases, 1):
            ip       = d.get("address", "?")
            mac      = d.get("mac-address", "?")
            vendor   = lookup_with_fallback(mac)[:11] if mac != "?" else "Unknown"
            hostname = (d.get("host-name") or "Unknown")[:15]
            blocked  = d.get("blocked", "false") == "true"
            b_txt    = clr("🚫 BLOKIR", C.RED) if blocked else clr("● AKTIF  ", C.GREEN)
            print(
                f"  {clr('│', C.CYAN)} {clr(str(i).rjust(2), C.CYAN)}  "
                f"{ip:<16} {mac:<18} {vendor:<12} {hostname:<16} {b_txt} {clr('│', C.CYAN)}"
            )
        print(f"  {clr('╰' + '─' * 80 + '╯', C.CYAN)}")

        print()
        choice = input(f"  {clr('Nomor perangkat (Enter = batal): ', C.YELLOW)}").strip()
        if not choice:
            return

        try:
            idx = int(choice) - 1
            assert 0 <= idx < len(leases)
        except (ValueError, AssertionError):
            err("Nomor tidak valid")
            return

        device   = leases[idx]
        ip       = device.get("address", "")
        mac      = device.get("mac-address", "")
        hostname = device.get("host-name") or ip or mac
        blocked  = device.get("blocked", "false") == "true"
        did      = device.get(".id", "")

        if blocked:
            if input(
                f"  {clr(f'Buka blokir {hostname} ({mac})? [y/N]: ', C.YELLOW)}"
            ).lower() == "y":
                api.cmd("/ip/dhcp-server/lease/set",
                        **{"numbers": did, "blocked": "no"})
                ok(f"{hostname} berhasil dibuka blokirnya ✅")
        else:
            if input(
                f"  {clr(f'Blokir {hostname} ({ip}) + putuskan sesi aktif? [y/N]: ', C.RED)}"
            ).lower() == "y":
                api.cmd("/ip/dhcp-server/lease/set",
                        **{"numbers": did, "blocked": "yes"})
                killed = kill_active_connections(api, ip)
                warn(f"{hostname} diblokir 🚫")
                if killed > 0:
                    ok(f"⚡ {killed} koneksi aktif milik {ip} langsung diputus seketika!")
                else:
                    info("Tidak ada sesi koneksi aktif tersisa.")

    except Exception as e:
        err(f"Gagal: {e}")
