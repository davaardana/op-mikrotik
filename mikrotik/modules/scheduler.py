"""
Menu [17] Scheduler Manager
Kelola System Scheduler di MikroTik.
"""

from ..ui import clr, C, section, ok, warn, err, info, run_with_spinner


def _list_schedulers(api):
    """Tampilkan semua jadwal yang ada."""
    schedules = run_with_spinner(
        lambda: api.cmd("/system/scheduler/print"),
        "Mengambil daftar scheduler...",
    )
    if schedules is None:
        schedules = []

    section("System Scheduler")
    if not schedules:
        info("Tidak ada scheduler yang ditemukan.")
        return schedules

    header = f"{'No':<4} {'Nama':<24} {'Interval':<12} {'Start-Time':<14} {'Run-Count':<12} {'Status'}"
    print(C.CYAN + header + C.RESET)
    print("-" * len(header))
    for i, s in enumerate(schedules, 1):
        name       = s.get("name", "-")
        interval   = s.get("interval", "-")
        start_time = s.get("start-time", "-")
        run_count  = s.get("run-count", "0")
        disabled   = s.get("disabled", "false")
        status = C.RED + "disabled" + C.RESET if disabled == "true" else C.GREEN + "active" + C.RESET
        print(f"{i:<4} {name:<24} {interval:<12} {start_time:<14} {run_count:<12} {status}")
    return schedules


def _add_scheduler(api):
    """Tambah jadwal baru."""
    section("Tambah Scheduler Baru")
    name       = input(f"{C.YELLOW}Nama scheduler: {C.RESET}").strip()
    interval   = input(f"{C.YELLOW}Interval (misal: 1d, 1h, 00:30:00) [1d]: {C.RESET}").strip() or "1d"
    start_time = input(f"{C.YELLOW}Start-time (misal: 04:00:00) [04:00:00]: {C.RESET}").strip() or "04:00:00"
    print(f"{C.YELLOW}Perintah RouterOS (contoh: /system/reboot):{C.RESET}")
    command = input(f"{C.YELLOW}> {C.RESET}").strip()

    if not all([name, command]):
        warn("Nama dan perintah wajib diisi.")
        return

    confirm = input(
        f"\nTambah scheduler {C.CYAN}'{name}'{C.RESET} setiap {interval} mulai {start_time}? [y/N] "
    ).strip().lower()
    if confirm != "y":
        info("Dibatalkan.")
        return

    try:
        run_with_spinner(
            lambda: api.cmd(
                "/system/scheduler/add",
                name=name,
                interval=interval,
                **{"start-time": start_time, "on-event": command},
            ),
            "Menambah scheduler...",
        )
        ok(f"Scheduler '{name}' berhasil ditambahkan.")
    except Exception as e:
        err(f"Gagal menambah scheduler: {e}")


def _delete_scheduler(api, schedules):
    """Hapus scheduler by nomor."""
    if not schedules:
        warn("Tidak ada scheduler yang bisa dihapus.")
        return

    try:
        no = int(input(f"\n{C.YELLOW}Nomor scheduler yang akan dihapus (0=batal): {C.RESET}").strip())
    except ValueError:
        warn("Input tidak valid.")
        return

    if no == 0:
        info("Dibatalkan.")
        return
    if no < 1 or no > len(schedules):
        warn("Nomor di luar jangkauan.")
        return

    s = schedules[no - 1]
    name = s.get("name", "-")
    confirm = input(f"Hapus scheduler {C.RED}'{name}'{C.RESET}? [y/N] ").strip().lower()
    if confirm != "y":
        info("Dibatalkan.")
        return

    try:
        run_with_spinner(
            lambda: api.cmd("/system/scheduler/remove", **{".id": s[".id"]}),
            "Menghapus scheduler...",
        )
        ok(f"Scheduler '{name}' berhasil dihapus.")
    except Exception as e:
        err(f"Gagal menghapus scheduler: {e}")


def _toggle_scheduler(api, schedules):
    """Enable atau disable scheduler by nomor."""
    if not schedules:
        warn("Tidak ada scheduler.")
        return

    try:
        no = int(input(f"\n{C.YELLOW}Nomor scheduler yang akan di-toggle (0=batal): {C.RESET}").strip())
    except ValueError:
        warn("Input tidak valid.")
        return

    if no == 0:
        info("Dibatalkan.")
        return
    if no < 1 or no > len(schedules):
        warn("Nomor di luar jangkauan.")
        return

    s = schedules[no - 1]
    name = s.get("name", "-")
    currently_disabled = s.get("disabled", "false") == "true"

    if currently_disabled:
        action_path = "/system/scheduler/enable"
        action_word = "mengaktifkan"
        new_status  = C.GREEN + "active" + C.RESET
    else:
        action_path = "/system/scheduler/disable"
        action_word = "menonaktifkan"
        new_status  = C.RED + "disabled" + C.RESET

    confirm = input(
        f"{'Aktifkan' if currently_disabled else 'Nonaktifkan'} scheduler {C.CYAN}'{name}'{C.RESET}? [y/N] "
    ).strip().lower()
    if confirm != "y":
        info("Dibatalkan.")
        return

    try:
        run_with_spinner(
            lambda: api.cmd(action_path, **{".id": s[".id"]}),
            f"Sedang {action_word} scheduler...",
        )
        ok(f"Scheduler '{name}' sekarang: {new_status}")
    except Exception as e:
        err(f"Gagal toggle scheduler: {e}")


def run(api):
    """Entry point Menu [17] Scheduler Manager."""
    while True:
        clr()
        section("Scheduler Manager")
        print(f"  {C.CYAN}1{C.RESET}. Lihat semua scheduler")
        print(f"  {C.CYAN}2{C.RESET}. Tambah scheduler baru")
        print(f"  {C.CYAN}3{C.RESET}. Hapus scheduler")
        print(f"  {C.CYAN}4{C.RESET}. Enable / Disable scheduler")
        print(f"  {C.CYAN}0{C.RESET}. Kembali ke menu utama")
        choice = input(f"\n{C.YELLOW}Pilih: {C.RESET}").strip()

        if choice == "1":
            clr()
            _list_schedulers(api)
            input(f"\n{C.CYAN}[Enter] kembali...{C.RESET}")
        elif choice == "2":
            clr()
            _add_scheduler(api)
            input(f"\n{C.CYAN}[Enter] kembali...{C.RESET}")
        elif choice == "3":
            clr()
            schedules = _list_schedulers(api)
            _delete_scheduler(api, schedules)
            input(f"\n{C.CYAN}[Enter] kembali...{C.RESET}")
        elif choice == "4":
            clr()
            schedules = _list_schedulers(api)
            _toggle_scheduler(api, schedules)
            input(f"\n{C.CYAN}[Enter] kembali...{C.RESET}")
        elif choice == "0":
            break
        else:
            warn("Pilihan tidak valid.")
