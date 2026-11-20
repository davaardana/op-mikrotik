"""
Menu [26] Config Diff Viewer
Bandingkan config lokal (.rsc) dengan export dari router.
"""

import os
import difflib
from ..ui import clr, C, section, ok, warn, err, info, run_with_spinner


LOCAL_RSC = os.path.normpath(
    os.path.join(os.path.dirname(__file__), '..', '..', 'mikrotik_config.rsc')
)


def _fetch_router_config(api):
    """Ambil export config dari router."""
    result = api.talk(['/export'])
    lines = []
    for item in result:
        if isinstance(item, str):
            lines.append(item)
        elif isinstance(item, dict):
            # beberapa versi API mengembalikan dict dengan key 'ret'
            lines.append(item.get('ret', str(item)))
    return '\n'.join(lines)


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
            # context lines — tampilkan redup
            print(clr(line.rstrip(), C.DIM if hasattr(C, 'DIM') else C.WHITE))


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

    run_with_spinner(_fetch, "Mengambil export config dari router...")

    if router_raw is None:
        err("Gagal mengambil config dari router.")
        return

    # Pecah jadi baris
    local_lines = local_raw.splitlines(keepends=True)
    router_lines = router_raw.splitlines(keepends=True)

    # Unified diff
    diff = list(difflib.unified_diff(
        local_lines,
        router_lines,
        fromfile='mikrotik_config.rsc (lokal)',
        tofile='router export (live)',
        lineterm='',
    ))

    print()
    if not diff:
        ok("Config router sudah sinkron dengan file lokal ✅")
    else:
        warn(f"Ditemukan {len(diff)} baris perbedaan:")
        print()
        _print_diff(diff)
        print()
        info("Legend: " +
             clr("+ router (live)", C.GREEN) + "  " +
             clr("- lokal (.rsc)", C.RED) + "  " +
             clr("@@ context @@", C.CYAN))

    print()
    input(clr("Tekan Enter untuk kembali...", C.DIM if hasattr(C, 'DIM') else C.WHITE))
