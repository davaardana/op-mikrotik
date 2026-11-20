"""
Menu [28] RouterOS Command Runner (REPL)
Mini-REPL untuk menjalankan perintah RouterOS via API.
"""

from ..ui import clr, C, section, ok, warn, err, info

# Coba aktifkan readline untuk history UP/DOWN
_history = []
try:
    import readline

    def _setup_readline():
        readline.set_history_length(500)
        readline.parse_and_bind('tab: complete')

    _has_readline = True
except ImportError:
    _has_readline = False
    _history_index = 0


COMMON_COMMANDS = [
    "/ip address print",
    "/ip route print",
    "/ip firewall nat print",
    "/ip firewall filter print",
    "/ip dhcp-server lease print",
    "/interface print",
    "/interface wireless print",
    "/system resource print",
    "/system identity print",
    "/system clock print",
    "/system scheduler print",
    "/queue simple print",
    "/ip neighbor print",
    "/ip arp print",
    "/log print",
    "/ping 8.8.8.8 count=4",
]


def _print_help():
    print()
    info("=== Perintah Umum RouterOS ===")
    for i, cmd in enumerate(COMMON_COMMANDS, 1):
        print(f"  {clr(str(i).rjust(2), C.CYAN)}. {cmd}")
    print()
    info("Ketik 'exit' atau 'quit' untuk keluar.")
    info("Ketik 'history' untuk lihat riwayat perintah sesi ini.")
    print()


def _format_result(result):
    """Format hasil API: tabel jika key-value, raw jika tidak."""
    if not result:
        warn("(tidak ada output)")
        return

    # Filter hanya dict items (skip string metadata)
    items = [r for r in result if isinstance(r, dict)]
    strings = [r for r in result if isinstance(r, str)]

    # Tampilkan string mentah dulu (misal dari /export, /ping, dsb)
    for s in strings:
        print(s)

    if not items:
        return

    # Kumpulkan semua keys
    all_keys = []
    for item in items:
        for k in item.keys():
            if k not in all_keys and not k.startswith('.'):
                all_keys.append(k)

    if not all_keys:
        for item in items:
            print(str(item))
        return

    # Hitung lebar kolom
    col_widths = {k: len(k) for k in all_keys}
    for item in items:
        for k in all_keys:
            val = str(item.get(k, ''))
            col_widths[k] = max(col_widths[k], len(val))

    # Header
    header = '  '.join(clr(k.upper().ljust(col_widths[k]), C.CYAN) for k in all_keys)
    sep = '  '.join('-' * col_widths[k] for k in all_keys)
    print(clr(sep, C.DIM if hasattr(C, 'DIM') else C.WHITE))
    print(header)
    print(clr(sep, C.DIM if hasattr(C, 'DIM') else C.WHITE))

    for idx, item in enumerate(items):
        row_parts = []
        for k in all_keys:
            val = str(item.get(k, ''))
            # Warna khusus untuk status/flag fields
            if k in ('running', 'active', 'enabled', 'dynamic'):
                color = C.GREEN if val in ('true', 'yes') else C.RED
                cell = clr(val.ljust(col_widths[k]), color)
            elif k in ('disabled',):
                color = C.RED if val in ('true', 'yes') else C.GREEN
                cell = clr(val.ljust(col_widths[k]), color)
            elif k == '.id':
                cell = clr(val.ljust(col_widths[k]), C.YELLOW)
            else:
                cell = val.ljust(col_widths[k])
            row_parts.append(cell)
        print('  '.join(row_parts))

    print(clr(sep, C.DIM if hasattr(C, 'DIM') else C.WHITE))
    print(clr(f"  Total: {len(items)} item(s)", C.CYAN))


def _send_command(api, command):
    """Kirim perintah ke router via api.talk()."""
    # Pecah command jadi list (api.talk butuh list)
    parts = command.strip().split()
    if not parts:
        return None
    try:
        result = api.talk(parts)
        return result
    except Exception as ex:
        return [{'!trap': str(ex)}]


def run(api):
    section("RouterOS Command Runner [28]")
    info("REPL interaktif untuk RouterOS. Ketik 'help' untuk bantuan.")
    print()

    if _has_readline:
        _setup_readline()

    session_history = []

    while True:
        try:
            prompt = clr("RouterOS", C.GREEN) + clr("> ", C.WHITE)
            # input() dengan prompt ANSI tidak selalu bersih, gunakan sys.stdout
            import sys
            sys.stdout.write(prompt)
            sys.stdout.flush()
            cmd = input()
        except (EOFError, KeyboardInterrupt):
            print()
            info("Keluar dari RouterOS Runner.")
            break

        cmd = cmd.strip()
        if not cmd:
            continue

        # Simpan ke history sesi
        session_history.append(cmd)
        if _has_readline:
            # readline sudah otomatis menyimpan ke buffer-nya
            pass

        # Perintah builtin
        if cmd.lower() in ('exit', 'quit'):
            info("Keluar dari RouterOS Runner.")
            break

        if cmd.lower() == 'help':
            _print_help()
            continue

        if cmd.lower() == 'history':
            print()
            info("=== Riwayat Perintah Sesi Ini ===")
            for i, h in enumerate(session_history[:-1], 1):  # skip 'history' sendiri
                print(f"  {clr(str(i).rjust(3), C.CYAN)}. {h}")
            print()
            continue

        # Kirim ke router
        print(clr(f"→ Mengirim: {cmd}", C.DIM if hasattr(C, 'DIM') else C.WHITE))
        try:
            result = _send_command(api, cmd)
        except Exception as ex:
            err(f"Error: {ex}")
            continue

        print()
        if result is None:
            warn("(tidak ada response)")
        else:
            # Cek jika ada trap/error
            traps = [r for r in result if isinstance(r, dict) and '!trap' in r]
            if traps:
                for t in traps:
                    err(f"RouterOS Error: {t.get('!trap', t)}")
            else:
                _format_result(result)
        print()
