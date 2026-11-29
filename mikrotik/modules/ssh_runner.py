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


# Shortcut: ketik angka saja → langsung jalankan command ini
COMMON_COMMANDS = [
    ("/ip address print",              "Lihat semua IP address di router"),
    ("/ip dhcp-server lease print",    "Lihat daftar perangkat yang konek (IP & MAC)"),
    ("/interface print",               "Lihat semua interface (ether1, wlan1, bridge, dll)"),
    ("/interface wireless print",      "Lihat info WiFi (SSID, channel, power)"),
    ("/system resource print",         "Lihat CPU, RAM, uptime router"),
    ("/system identity print",         "Lihat nama router"),
    ("/ip dhcp-server network print",  "Lihat setting jaringan DHCP (gateway, DNS)"),
    ("/ip firewall nat print",         "Lihat aturan NAT (port forward, masquerade)"),
    ("/ip firewall filter print",      "Lihat aturan firewall"),
    ("/ip route print",                "Lihat routing table (jalur internet)"),
    ("/queue simple print",            "Lihat pengaturan bandwidth / QoS"),
    ("/ip arp print",                  "Lihat perangkat aktif di jaringan (ARP table)"),
    ("/log print",                     "Lihat log / catatan kejadian di router"),
    ("/ping 8.8.8.8 count=4",         "Test koneksi internet (ping Google)"),
    ("/ip neighbor print",             "Lihat perangkat MikroTik tetangga"),
    ("/system clock print",            "Lihat jam & tanggal router"),
]

# Shortcut untuk aksi yang sering dilakukan
SHORTCUTS = {
    "ganti ip":    "/ip address set [0] address=__IP__/24",
    "ganti dns":   "/ip dns set servers=1.1.1.1,8.8.8.8",
    "restart wifi":"/interface wireless disable wlan1\n/interface wireless enable wlan1",
    "reboot":      "/system reboot",
    "lihat ip":    "/ip address print",
    "lihat hp":    "/ip dhcp-server lease print",
    "lihat wifi":  "/interface wireless registration-table print",
}


def _print_help():
    print()
    print(clr("╔══════════════════════════════════════════════════════╗", C.CYAN))
    print(clr("║         RouterOS Command Runner — BANTUAN            ║", C.CYAN))
    print(clr("╚══════════════════════════════════════════════════════╝", C.CYAN))
    print()
    print(clr("  💡 CARA PAKAI:", C.YELLOW))
    print("     • Ketik angka  → langsung jalankan perintah lihat")
    print("     • Ketik perintah ubah (lihat bawah) → ubah setting router")
    print("     • Ketik 'exit' → keluar")
    print("     • Ketik 'history' → lihat riwayat perintah")
    print()
    print(clr("  📋 PERINTAH LIHAT — ketik nomornya:", C.YELLOW))
    print(f"  {'No':<4} {'Keterangan'}")
    print("  " + "─" * 50)
    for i, (cmd, desc) in enumerate(COMMON_COMMANDS, 1):
        print(f"  {clr(str(i).rjust(2), C.CYAN)}   {desc}")
    print()
    print(clr("  ✏️  PERINTAH UBAH — ketik persis seperti ini:", C.YELLOW))
    print("  " + "─" * 60)
    print(f"  {clr('ganti dns 1.1.1.1', C.GREEN)}")
    print(f"    └─ Ganti DNS router (bisa 1.1.1.1 / 8.8.8.8 / 9.9.9.9)")
    print()
    print(f"  {clr('ganti dns 1.1.1.1,8.8.8.8', C.GREEN)}")
    print(f"    └─ Ganti DNS router dengan 2 server sekaligus")
    print()
    print(f"  {clr('ganti ip 10.10.10.1', C.GREEN)}")
    print(f"    └─ Ganti IP router (hati-hati: koneksi akan terputus!)")
    print()
    print(f"  {clr('ganti wifi NAMA_BARU', C.GREEN)}")
    print(f"    └─ Ganti nama WiFi (SSID)")
    print()
    print(f"  {clr('ganti nama NAMA_ROUTER', C.GREEN)}")
    print(f"    └─ Ganti nama identitas router")
    print()
    print(clr("  ⚠️  PERHATIAN:", C.RED))
    print("     'ganti ip' akan memutus koneksi — sambung ulang setelah itu.")
    print()
    print(clr("  ⚠️  PERHATIAN:", C.RED))
    print("     Perintah yang mengubah IP atau reboot akan memutus koneksi.")
    print("     Pastikan tahu apa yang dilakukan sebelum menekan Enter.")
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


def _cli_to_api_words(command):
    """
    Konversi perintah gaya CLI RouterOS (misal '/ip address print' atau
    '/ip dns set servers=1.1.1.1') menjadi list word API RouterOS.
    Jika sudah format API (misal '/ip/address/print =key=val'), tetap didukung.
    """
    import shlex
    try:
        parts = shlex.split(command.strip())
    except ValueError:
        parts = command.strip().split()
    if not parts:
        return []

    path_parts = []
    args = []
    in_args = False
    for p in parts:
        if not in_args and p.startswith("/"):
            path_parts.extend(x for x in p.split("/") if x)
        elif not in_args and "=" not in p and not p.startswith("?") and not _looks_like_ip(p):
            # Masih bagian dari path command, misal: 'address', 'print'
            path_parts.append(p)
        else:
            in_args = True
            if p.startswith("=") or p.startswith("?"):
                args.append(p)
            elif "=" in p:
                args.append(f"={p}")
            elif _looks_like_ip(p) and path_parts == ["ping"]:
                args.append(f"=address={p}")
            else:
                args.append(p)

    api_path = "/" + "/".join(path_parts) if path_parts else parts[0]
    return [api_path] + args


def _looks_like_ip(s):
    """Cek sederhana apakah string berbentuk IPv4."""
    segs = s.split(".")
    return len(segs) == 4 and all(seg.isdigit() and 0 <= int(seg) <= 255 for seg in segs)


def _send_command(api, command):
    """Kirim perintah ke router via api.talk()."""
    words = _cli_to_api_words(command)
    if not words:
        return None
    try:
        result = api.talk(words)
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

        if cmd.lower() in ('help', '?', 'bantuan'):
            _print_help()
            continue

        if cmd.lower() == 'history':
            print()
            info("=== Riwayat Perintah Sesi Ini ===")
            for i, h in enumerate(session_history[:-1], 1):
                print(f"  {clr(str(i).rjust(3), C.CYAN)}. {h}")
            print()
            continue

        # Shortcut: ketik angka → jalankan command dari daftar
        if cmd.isdigit():
            idx = int(cmd) - 1
            if 0 <= idx < len(COMMON_COMMANDS):
                real_cmd, desc = COMMON_COMMANDS[idx]
                print(clr(f"  ✦ Shortcut #{cmd}: {desc}", C.YELLOW))
                cmd = real_cmd
            else:
                warn(f"Nomor tidak valid. Pilih 1–{len(COMMON_COMMANDS)}, atau ketik 'help'.")
                continue

        # ── Perintah ubah dalam Bahasa Indonesia ──────────────────────
        lower = cmd.lower().strip()

        if lower.startswith("ganti dns"):
            val = cmd.strip()[len("ganti dns"):].strip()
            if not val:
                warn("Format: ganti dns 1.1.1.1  atau  ganti dns 1.1.1.1,8.8.8.8")
                continue
            try:
                api.cmd("/ip/dns/set", servers=val)
                api.cmd("/ip/dns/cache/flush")
                ok(f"DNS berhasil diubah → {clr(val, C.GREEN)} (cache di-flush)")
            except Exception as ex:
                err(f"Gagal ganti DNS: {ex}")
            print()
            continue

        elif lower.startswith("ganti ip"):
            val = cmd.strip()[len("ganti ip"):].strip()
            if not val:
                warn("Format: ganti ip 10.10.10.1")
                continue
            if "/" not in val:
                val = val + "/24"
            warn("⚠️  Koneksi akan terputus setelah IP berhasil diubah!")
            warn(f"   Sambung ulang ke IP baru: {val.split('/')[0]}")
            konfirm = input(f"  {clr(f'Yakin ubah IP LAN router ke {val}? [y/N]: ', C.YELLOW)}").strip().lower()
            if konfirm != "y":
                info("Dibatalkan.")
                print()
                continue
            try:
                addrs = api.cmd("/ip/address/print")
                target_id = None
                for a in addrs:
                    if a.get("interface") in ("bridge", "bridge-lan", "bridge1"):
                        target_id = a.get(".id")
                        break
                if not target_id:
                    for a in addrs:
                        if a.get("interface") != "ether1" and a.get("dynamic", "false") != "true":
                            target_id = a.get(".id")
                            break
                if not target_id:
                    err("Interface LAN/bridge tidak ditemukan.")
                else:
                    api.cmd("/ip/address/set", numbers=target_id, address=val)
                    ok(f"IP router berhasil diubah → {clr(val, C.GREEN)}")
            except Exception as ex:
                err(f"Gagal ganti IP (atau koneksi terputus karena IP berubah): {ex}")
            print()
            continue

        elif lower.startswith("ganti wifi"):
            val = cmd.strip()[len("ganti wifi"):].strip()
            if not val:
                warn("Format: ganti wifi NAMA_BARU")
                continue
            try:
                api.cmd("/interface/wireless/set", numbers="wlan1", ssid=val)
                ok(f"Nama WiFi berhasil diubah → {clr(val, C.GREEN)}")
            except Exception as ex:
                err(f"Gagal ganti nama WiFi: {ex}")
            print()
            continue

        elif lower.startswith("ganti nama"):
            val = cmd.strip()[len("ganti nama"):].strip()
            if not val:
                warn("Format: ganti nama NAMA_ROUTER")
                continue
            try:
                api.cmd("/system/identity/set", name=val)
                ok(f"Nama router berhasil diubah → {clr(val, C.GREEN)}")
            except Exception as ex:
                err(f"Gagal ganti nama router: {ex}")
            print()
            continue

        # Kirim ke router
        print(clr(f"  → Menjalankan: {cmd}", C.DIM))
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
