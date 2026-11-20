"""modules/block.py — Modul 4: Blokir / Buka Blokir Perangkat"""
from ..ui import clr, C, section, ok, warn, err


def run(api):
    section("Blokir / Buka Blokir Perangkat")
    try:
        leases = api.cmd("/ip/dhcp-server/lease/print")
        if not leases:
            warn("Tidak ada perangkat di DHCP lease")
            return

        print(f"\n  {'No':<4} {'IP':<18} {'MAC':<20} {'Hostname':<22} {'Status'}")
        print(clr("  " + "─" * 72, C.DIM))

        for i, d in enumerate(leases, 1):
            blocked = d.get("blocked", "false") == "true"
            b_txt   = clr("🚫 Diblokir", C.RED) if blocked else clr("✓  Aktif", C.GREEN)
            print(f"  {str(i):<4} {clr(d.get('address','?'), C.CYAN):<27} "
                  f"{d.get('mac-address','?'):<20} "
                  f"{d.get('host-name','Unknown'):<22} {b_txt}")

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
        mac      = device.get("mac-address", "")
        hostname = device.get("host-name", mac)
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
                f"  {clr(f'Blokir {hostname} ({mac})? [y/N]: ', C.RED)}"
            ).lower() == "y":
                api.cmd("/ip/dhcp-server/lease/set",
                        **{"numbers": did, "blocked": "yes"})
                warn(f"{hostname} diblokir 🚫")

    except Exception as e:
        err(f"Gagal: {e}")
