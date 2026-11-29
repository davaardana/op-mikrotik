"""
Menu [26] Config Diff Viewer
Bandingkan config lokal (.rsc) dengan snapshot config dari router.
Karena RouterOS v6 /export via API sering timeout, kita gunakan
pendekatan section-by-section print untuk merekonstruksi config.
"""

import os
import difflib
from ..ui import clr, C, section, ok, warn, err, info, run_with_spinner


LOCAL_RSC = os.path.normpath(
    os.path.join(os.path.dirname(__file__), '..', '..', 'mikrotik_config.rsc')
)


def _fetch_router_config(api):
    """
    Ambil snapshot config dari router section-by-section.
    Lebih reliable dari /export via API untuk RouterOS v6.
    """
    lines = []

    sections = [
        ("/ip/address/print",             "/ip address"),
        ("/ip/firewall/filter/print",     "/ip firewall filter"),
        ("/ip/firewall/nat/print",        "/ip firewall nat"),
        ("/ip/firewall/mangle/print",     "/ip firewall mangle"),
        ("/ip/dns/print",                 "/ip dns"),
        ("/ip/dhcp-server/print",         "/ip dhcp-server"),
        ("/ip/dhcp-server/network/print", "/ip dhcp-server network"),
        ("/ip/route/print",               "/ip route"),
        ("/interface/print",              "/interface"),
        ("/system/identity/print",        "/system identity"),
    ]

    for path, header in sections:
        try:
            rows = api.cmd(path)
            if rows:
                lines.append(f"\n# {header}")
                for row in rows:
                    # Format key=value pairs, skip internal .id
                    kv = "  add " + " ".join(
                        f"{k}={v}" for k, v in row.items()
                        if not k.startswith('.') and v not in ('', 'false', '0')
                    )
                    lines.append(kv)
        except Exception:
            pass  # skip section yang gagal

    return "\n".join(lines)


def _read_local_config():
    """Baca file config lokal."""
    if not os.path.exists(LOCAL_RSC):
        return None
    with open(LOCAL_RSC, 'r', encoding='utf-8', errors='replace') as f:
        return f.read()


def _print_diff(diff_lines):
    """Tampilkan unified diff dengan warna."""
    for line in diff_lines:
        if line.startswith('+++') or line.startswith('---'):
            print(clr(line.rstrip(), C.YELLOW))
        elif line.startswith('@@'):
            print(clr(line.rstrip(), C.CYAN))
        elif line.startswith('+'):
            print(clr(line.rstrip(), C.GREEN))
        elif line.startswith('-'):
            print(clr(line.rstrip(), C.RED))
        else:
            print(clr(line.rstrip(), C.DIM))


def run(api):
    section("Config Diff Viewer [26]")

    # Baca config lokal
    local_raw = _read_local_config()
    if local_raw is None:
        err(f"File config lokal tidak ditemukan: {LOCAL_RSC}")
        warn("Pastikan file mikrotik_config.rsc ada di root project.")
        return

    info(f"File lokal  : {LOCAL_RSC}")

    # Ambil config dari router
    router_raw = None

    def _fetch():
        nonlocal router_raw
        router_raw = _fetch_router_config(api)

    run_with_spinner("Mengambil snapshot config dari router...", _fetch)

    if not router_raw or not router_raw.strip():
        err("Gagal mengambil config dari router.")
        return

    # Pecah jadi baris
    local_lines  = local_raw.splitlines(keepends=True)
    router_lines = router_raw.splitlines(keepends=True)

    diff = list(difflib.unified_diff(
        local_lines, router_lines,
        fromfile="config_lokal.rsc",
        tofile="router_live.rsc",
        lineterm=""
    ))

    if not diff:
        ok("Tidak ada perbedaan — config lokal sama dengan router.")
        return

    info(f"Ditemukan {len([l for l in diff if l.startswith('+') or l.startswith('-')])} baris berbeda:\n")
    _print_diff(diff)

    print()
    save = input("  Simpan diff ke file? [y/N]: ").strip().lower()
    if save == 'y':
        diff_path = os.path.join(os.path.dirname(LOCAL_RSC), "config_diff.txt")
        with open(diff_path, 'w', encoding='utf-8') as f:
            f.writelines(diff)
        ok(f"Diff disimpan ke: {diff_path}")
