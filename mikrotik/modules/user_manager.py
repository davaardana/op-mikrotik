"""
Menu [18] User & Access Manager
Kelola user dan akses di MikroTik.
"""

from ..ui import clr, C, section, ok, warn, err, info, run_with_spinner


def _list_users(api):
    """Tampilkan semua user."""
    users = run_with_spinner(
        lambda: api.cmd("/user/print"),
        "Mengambil daftar user...",
    )
    if users is None:
        users = []

    section("Daftar User")
    if not users:
        info("Tidak ada user ditemukan.")
        return users

    header = f"{'No':<4} {'Nama':<20} {'Group':<12} {'Last Login':<24} {'Status'}"
    print(C.CYAN + header + C.RESET)
    print("-" * len(header))
    for i, u in enumerate(users, 1):
        name       = u.get("name", "-")
        group      = u.get("group", "-")
        last_login = u.get("last-logged-in", "belum pernah")
        disabled   = u.get("disabled", "false")
        status = C.RED + "disabled" + C.RESET if disabled == "true" else C.GREEN + "active" + C.RESET
        print(f"{i:<4} {name:<20} {group:<12} {last_login:<24} {status}")
    return users


def _list_active(api):
    """Tampilkan user yang sedang aktif login."""
    active = run_with_spinner(
        lambda: api.cmd("/user/active/print"),
        "Mengambil user aktif...",
    )
    if active is None:
        active = []

    section("User Aktif Saat Ini")
    if not active:
        info("Tidak ada user yang sedang login.")
        return

    header = f"{'No':<4} {'Nama':<20} {'Via':<12} {'IP':<18} {'Sejak'}"
    print(C.CYAN + header + C.RESET)
    print("-" * len(header))
    for i, a in enumerate(active, 1):
        name  = a.get("name", "-")
        via   = a.get("via", "-")
        ip    = a.get("address", "-")
        when  = a.get("when", "-")
        print(f"{i:<4} {name:<20} {via:<12} {ip:<18} {when}")


def _add_user(api):
    """Tambah user baru."""
    section("Tambah User Baru")
    name     = input(f"{C.YELLOW}Nama user: {C.RESET}").strip()
    password = input(f"{C.YELLOW}Password: {C.RESET}").strip()
    print(f"{C.YELLOW}Group (full/read/write) [read]: {C.RESET}", end="")
    group    = input().strip() or "read"

    if group not in ("full", "read", "write"):
        warn(f"Group '{group}' tidak valid. Gunakan: full, read, write.")
        return
    if not name:
        warn("Nama user wajib diisi.")
        return

    confirm = input(
        f"\nTambah user {C.CYAN}'{name}'{C.RESET} dengan group {C.CYAN}'{group}'{C.RESET}? [y/N] "
    ).strip().lower()
    if confirm != "y":
        info("Dibatalkan.")
        return

    try:
        run_with_spinner(
            lambda: api.cmd("/user/add", name=name, password=password, group=group),
            "Menambah user...",
        )
        ok(f"User '{name}' berhasil ditambahkan dengan group '{group}'.")
    except Exception as e:
        err(f"Gagal menambah user: {e}")


def _delete_user(api, users):
    """Hapus user dengan proteksi admin terakhir dan user aktif."""
    if not users:
        warn("Tidak ada user yang bisa dihapus.")
        return

    # Ambil daftar user aktif untuk proteksi
    active_sessions = run_with_spinner(
        lambda: api.cmd("/user/active/print"),
        "Memeriksa sesi aktif...",
    ) or []
    active_names = {a.get("name") for a in active_sessions}

    # Hitung admin (group=full) yang aktif/tidak disabled
    full_users = [
        u for u in users
        if u.get("group") == "full" and u.get("disabled", "false") != "true"
    ]

    try:
        no = int(input(f"\n{C.YELLOW}Nomor user yang akan dihapus (0=batal): {C.RESET}").strip())
    except ValueError:
        warn("Input tidak valid.")
        return

    if no == 0:
        info("Dibatalkan.")
        return
    if no < 1 or no > len(users):
        warn("Nomor di luar jangkauan.")
        return

    u    = users[no - 1]
    name = u.get("name", "-")

    # Proteksi: user yang sedang login
    if name in active_names:
        warn(f"User '{name}' sedang aktif login. Tidak bisa dihapus.")
        return

    # Proteksi: admin terakhir
    if u.get("group") == "full" and len(full_users) <= 1:
        warn(
            f"{C.RED}PERINGATAN:{C.RESET} '{name}' adalah satu-satunya admin (group=full). "
            "Tidak bisa dihapus untuk mencegah lockout!"
        )
        return

    confirm = input(
        f"Hapus user {C.RED}'{name}'{C.RESET} secara permanen? [y/N] "
    ).strip().lower()
    if confirm != "y":
        info("Dibatalkan.")
        return

    try:
        run_with_spinner(
            lambda: api.cmd("/user/remove", **{".id": u[".id"]}),
            "Menghapus user...",
        )
        ok(f"User '{name}' berhasil dihapus.")
    except Exception as e:
        err(f"Gagal menghapus user: {e}")


def run(api):
    """Entry point Menu [18] User & Access Manager."""
    while True:
        clr()
        section("User & Access Manager")
        print(f"  {C.CYAN}1{C.RESET}. Lihat semua user")
        print(f"  {C.CYAN}2{C.RESET}. Lihat user yang sedang aktif login")
        print(f"  {C.CYAN}3{C.RESET}. Tambah user baru")
        print(f"  {C.CYAN}4{C.RESET}. Hapus user")
        print(f"  {C.CYAN}0{C.RESET}. Kembali ke menu utama")
        choice = input(f"\n{C.YELLOW}Pilih: {C.RESET}").strip()

        if choice == "1":
            clr()
            _list_users(api)
            input(f"\n{C.CYAN}[Enter] kembali...{C.RESET}")
        elif choice == "2":
            clr()
            _list_active(api)
            input(f"\n{C.CYAN}[Enter] kembali...{C.RESET}")
        elif choice == "3":
            clr()
            _add_user(api)
            input(f"\n{C.CYAN}[Enter] kembali...{C.RESET}")
        elif choice == "4":
            clr()
            users = _list_users(api)
            _delete_user(api, users)
            input(f"\n{C.CYAN}[Enter] kembali...{C.RESET}")
        elif choice == "0":
            break
        else:
            warn("Pilihan tidak valid.")
