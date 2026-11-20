"""modules/system_info.py — Modul 1: Informasi Sistem MikroTik"""
# BUG FIX: 'err' sebelumnya diimport secara lazy di dalam except → pindah ke atas
from ..ui import clr, C, section, ok, err, run_with_spinner


def run(api):
    section("Informasi Sistem MikroTik")
    try:
        res    = run_with_spinner("Mengambil data sistem...", api.cmd, "/system/resource/print")
        addrs  = api.cmd("/ip/address/print")
        routes = api.cmd("/ip/route/print")

        if res:
            r         = res[0]
            mem_free  = int(r.get("free-memory",  0))
            mem_total = int(r.get("total-memory", 1))
            mem_pct   = (1 - mem_free / mem_total) * 100
            mem_color = C.GREEN if mem_pct < 70 else C.YELLOW if mem_pct < 90 else C.RED

            cpu_load  = int(r.get("cpu-load", 0))
            cpu_color = C.GREEN if cpu_load < 50 else C.YELLOW if cpu_load < 85 else C.RED

            print(f"\n  {'RouterOS Version':<22}: {clr(r.get('version','?'), C.GREEN)}")
            print(f"  {'Board Name':<22}: {clr(r.get('board-name','?'), C.PURPLE)}")
            print(f"  {'Architecture':<22}: {clr(r.get('architecture-name','?'), C.PURPLE)}")
            print(f"  {'Uptime':<22}: {clr(r.get('uptime','?'), C.GREEN)}")
            print(f"  {'CPU Load':<22}: {clr(str(cpu_load) + '%', cpu_color)}")
            print(f"  {'Memory Used':<22}: {clr(f'{mem_pct:.1f}%', mem_color)}")
            free_hdd = int(r.get("free-hdd-space", 0))
            print(f"  {'Free Storage':<22}: {clr(f'{free_hdd // 1024} KB', C.BLUE)}")

        if addrs:
            print(f"\n  {clr('IP Addresses:', C.BOLD)}")
            for a in addrs:
                dyn = clr(" [DHCP]", C.DIM) if a.get("dynamic") == "true" else ""
                print(f"    {clr(a.get('interface','?'), C.CYAN):<30} "
                      f"{clr(a.get('address','?'), C.WHITE)}{dyn}")

        # BUG FIX: variable 'r' di-shadow oleh loop — gunakan alias berbeda
        gw_routes = [ro for ro in routes if ro.get("dst-address") == "0.0.0.0/0"]
        if gw_routes:
            gw   = gw_routes[0].get("gateway", "?")
            dist = gw_routes[0].get("distance", "?")
            ok(f"Default gateway: {clr(gw, C.GREEN)}  (distance={dist})")

    except Exception as exc:
        err(f"Gagal ambil info sistem: {exc}")
