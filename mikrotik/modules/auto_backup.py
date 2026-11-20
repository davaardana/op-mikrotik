"""
Menu [27] Scheduled Backup Otomatis
Setup jadwal backup yang berjalan dari DALAM MikroTik via /system/scheduler.
"""

from ..ui import clr, C, section, ok, warn, err, info, run_with_spinner


INTERVAL_MAP = {
    'daily':   '1d',
    'weekly':  '7d',
    'monthly': '30d',
}

# Script RouterOS yang akan dijalankan oleh scheduler
# :pick [/system clock get date] mengambil tanggal dari clock RouterOS
BACKUP_SCRIPT = (
    ':local date [:pick [/system clock get date] 0 10]; '
    '/system backup save name=("auto-backup-" . $date)'
)


# ─────────────────────────── helpers ────────────────────────────

def _list_backup_schedulers(api):
    """Ambil semua entry scheduler yang namanya mengandung 'backup'."""
    try:
        result = api.cmd('/system/scheduler/print')
        if not isinstance(result, list):
            result = []
        # filter hanya yang backup-related
        backup = [
            r for r in result
            if isinstance(r, dict) and 'backup' in r.get('name', '').lower()
        ]
        return backup
    except Exception as ex:
        err(f"Gagal mengambil scheduler: {ex}")
        return []


def _list_all_schedulers(api):
    """Ambil semua entry scheduler."""
    try:
        result = api.cmd('/system/scheduler/print')
        return result if isinstance(result, list) else []
    except Exception as ex:
        err(f"Gagal mengambil scheduler: {ex}")
        return []


def _print_scheduler_table(entries):
    if not entries:
        warn("Tidak ada jadwal backup ditemukan.")
        return

    print()
    header = f"  {'#':<4} {'Nama':<30} {'Interval':<12} {'Start':<12} {'Status':<10} {'Last Run'}"
    print(clr(header, C.CYAN))
    print(clr("  " + "─" * 85, C.DIM if hasattr(C, 'DIM') else C.WHITE))

    for i, e in enumerate(entries, 1):
        name     = e.get('name', '-')[:29]
        interval = e.get('interval', '-')
        start_t  = e.get('start-time', '-')
        disabled = e.get('disabled', 'false')
        last_run = e.get('run-count', '0') + 'x'

        if disabled in ('true', 'yes'):
            status_str = clr('disabled', C.RED)
        else:
            status_str = clr('enabled', C.GREEN)

        row = (f"  {str(i):<4} {name:<30} {interval:<12} "
               f"{start_t:<12} ")
        print(row + status_str + f"  {clr(last_run, C.DIM if hasattr(C, 'DIM') else C.WHITE)}")

    print(clr("  " + "─" * 85, C.DIM if hasattr(C, 'DIM') else C.WHITE))
    print()


# ─────────────────────────── sub-menu actions ────────────────────────────

def _view_schedules(api):
    section("Jadwal Backup yang Ada")
    entries = _list_backup_schedulers(api)

    if not entries:
        # Tampilkan semua scheduler, mungkin ada yang belum terdeteksi
        all_entries = _list_all_schedulers(api)
        backup_entries = [
            e for e in all_entries
            if isinstance(e, dict) and 'backup' in e.get('name', '').lower()
        ]
        if not backup_entries:
            warn("Belum ada jadwal backup yang dikonfigurasi.")
        else:
            _print_scheduler_table(backup_entries)
    else:
        _print_scheduler_table(entries)

    input(clr("\nTekan Enter untuk kembali...", C.DIM if hasattr(C, 'DIM') else C.WHITE))


def _setup_schedule(api):
    section("Setup Jadwal Backup Baru")

    # Nama jadwal
    default_name = "auto-backup"
    raw_name = input(f"Nama jadwal {clr(f'[{default_name}]', C.CYAN)}: ").strip()
    name = raw_name if raw_name else default_name

    # Interval
    print()
    info("Pilih interval backup:")
    print(f"  {clr('1', C.CYAN)}. Daily  (setiap hari)   → interval: 1d")
    print(f"  {clr('2', C.CYAN)}. Weekly (setiap 7 hari) → interval: 7d")
    print(f"  {clr('3', C.CYAN)}. Monthly(setiap 30 hari)→ interval: 30d")
    interval_choice = input("Pilih [1/2/3, default=1]: ").strip()
    interval_key = {'1': 'daily', '2': 'weekly', '3': 'monthly'}.get(interval_choice, 'daily')
    interval_val = INTERVAL_MAP[interval_key]

    # Waktu mulai (jam:menit)
    print()
    default_time = "02:00:00"
    raw_time = input(f"Waktu backup (HH:MM) {clr(f'[{default_time[:5]}]', C.CYAN)}: ").strip()
    if raw_time:
        # Normalisasi format HH:MM → HH:MM:SS
        parts = raw_time.split(':')
        if len(parts) == 2:
            start_time = f"{parts[0].zfill(2)}:{parts[1].zfill(2)}:00"
        else:
            start_time = raw_time
    else:
        start_time = default_time

    print()
    info(f"Ringkasan:")
    print(f"  Nama     : {clr(name, C.YELLOW)}")
    print(f"  Interval : {clr(interval_val, C.YELLOW)} ({interval_key})")
    print(f"  Jam      : {clr(start_time, C.YELLOW)}")
    print(f"  Script   : {clr(BACKUP_SCRIPT, C.DIM if hasattr(C, 'DIM') else C.WHITE)}")
    print()

    konfirmasi = input(clr("Konfirmasi setup jadwal? [y/N]: ", C.YELLOW)).strip().lower()
    if konfirmasi not in ('y', 'yes'):
        warn("Dibatalkan.")
        return

    def _do_add():
        api.cmd(
            '/system/scheduler/add',
            name=name,
            interval=interval_val,
            **{'start-time': start_time},
            **{'on-event': BACKUP_SCRIPT},
            comment="auto-backup via MikroTik Manager",
        )

    try:
        run_with_spinner(_do_add, f"Menambahkan jadwal '{name}'...")
        ok(f"Jadwal backup '{name}' berhasil dibuat! ✅")
        info(f"Router akan otomatis backup setiap {interval_key} jam {start_time}.")
    except Exception as ex:
        err(f"Gagal menambahkan jadwal: {ex}")

    print()
    input(clr("Tekan Enter untuk kembali...", C.DIM if hasattr(C, 'DIM') else C.WHITE))


def _delete_schedule(api):
    section("Hapus Jadwal Backup")
    entries = _list_backup_schedulers(api)

    if not entries:
        warn("Tidak ada jadwal backup untuk dihapus.")
        input(clr("\nTekan Enter untuk kembali...", C.DIM if hasattr(C, 'DIM') else C.WHITE))
        return

    _print_scheduler_table(entries)

    raw = input("Nomor jadwal yang ingin dihapus (0=batal): ").strip()
    if raw == '0' or not raw:
        warn("Dibatalkan.")
        return

    try:
        idx = int(raw) - 1
        if idx < 0 or idx >= len(entries):
            err("Nomor tidak valid.")
            return
    except ValueError:
        err("Input tidak valid.")
        return

    target = entries[idx]
    name = target.get('name', '?')
    target_id = target.get('.id', '')

    konfirmasi = input(
        clr(f"Hapus jadwal '{name}'? [y/N]: ", C.RED)
    ).strip().lower()
    if konfirmasi not in ('y', 'yes'):
        warn("Dibatalkan.")
        return

    try:
        if target_id:
            api.cmd('/system/scheduler/remove', **{'.id': target_id})
        else:
            api.remove_by_name('/system/scheduler', name)
        ok(f"Jadwal '{name}' berhasil dihapus.")
    except Exception as ex:
        err(f"Gagal menghapus: {ex}")

    print()
    input(clr("Tekan Enter untuk kembali...", C.DIM if hasattr(C, 'DIM') else C.WHITE))


def _run_manual_backup(api):
    section("Backup Manual Sekarang")

    default_name = "manual-backup"
    raw_name = input(f"Nama file backup {clr(f'[{default_name}]', C.CYAN)}: ").strip()
    bname = raw_name if raw_name else default_name

    # Script backup manual langsung (tidak perlu tanggal dinamis untuk one-shot)
    manual_script = f"/system backup save name={bname}"

    konfirmasi = input(
        clr(f"Jalankan backup sekarang ke '{bname}'? [y/N]: ", C.YELLOW)
    ).strip().lower()
    if konfirmasi not in ('y', 'yes'):
        warn("Dibatalkan.")
        return

    def _do_backup():
        api.talk(['/system/backup/save', f'=name={bname}'])

    try:
        run_with_spinner(_do_backup, f"Menyimpan backup '{bname}'...")
        ok(f"Backup '{bname}.backup' berhasil disimpan ke storage router! ✅")
        info("Gunakan menu Files di WinBox/WebFig untuk mengunduh file backup.")
    except Exception as ex:
        err(f"Backup gagal: {ex}")

    print()
    input(clr("Tekan Enter untuk kembali...", C.DIM if hasattr(C, 'DIM') else C.WHITE))


# ─────────────────────────── main entry ────────────────────────────

def run(api):
    while True:
        section("Scheduled Backup Otomatis [27]")
        print(f"  {clr('1', C.CYAN)}. Lihat jadwal backup yang ada")
        print(f"  {clr('2', C.CYAN)}. Setup jadwal backup baru")
        print(f"  {clr('3', C.CYAN)}. Hapus jadwal backup")
        print(f"  {clr('4', C.CYAN)}. Jalankan backup manual sekarang")
        print(f"  {clr('0', C.RED)}. Kembali")
        print()

        choice = input("Pilih menu: ").strip()

        if choice == '1':
            _view_schedules(api)
        elif choice == '2':
            _setup_schedule(api)
        elif choice == '3':
            _delete_schedule(api)
        elif choice == '4':
            _run_manual_backup(api)
        elif choice == '0':
            break
        else:
            warn("Pilihan tidak valid.")
