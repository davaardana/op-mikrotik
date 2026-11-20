"""modules/password.py — Modul 15: Ganti Password Router"""
from ..ui import clr, C, section, ok, warn, err, info


def run(api):
    section("Ganti Password Router")

    warn("WAJIB ganti password dari default (kosong) demi keamanan!")
    info("Password baru langsung diterapkan ke akun admin MikroTik.")
    print()

    # Lihat user yang ada
    try:
        users = api.cmd("/user/print")
        print(f"  {clr('User yang ada:', C.BOLD)}")
        for u in users:
            uname = u.get("name", "?")
            group = u.get("group", "?")
            last  = u.get("last-logged-in", "belum pernah login")
            print(f"  {clr(uname, C.CYAN):<20} group={group:<15} last-login={clr(last, C.DIM)}")
        print()
    except Exception:
        pass

    username = input(
        f"  {clr('Username yang ingin diganti passwordnya [admin]: ', C.YELLOW)}"
    ).strip() or "admin"

    # Gunakan getpass agar password tidak terlihat di terminal
    try:
        import getpass
        old_pwd = getpass.getpass(f"  Password lama (Enter jika kosong): ")
        new_pwd = getpass.getpass(f"  Password baru: ")
        confirm = getpass.getpass(f"  Konfirmasi password baru: ")
    except Exception:
        old_pwd = input(f"  Password lama (Enter jika kosong): ").strip()
        new_pwd = input(f"  Password baru: ").strip()
        confirm = input(f"  Konfirmasi: ").strip()

    if new_pwd != confirm:
        err("Password baru tidak cocok! Tidak ada perubahan.")
        return

    if len(new_pwd) < 6:
        warn("Password terlalu pendek (minimal 6 karakter)")
        if input(f"  {clr('Tetap lanjutkan? [y/N]: ', C.RED)}").lower() != "y":
            return

    try:
        users = api.cmd("/user/print")
        uid = None
        for u in users:
            if u.get("name", "") == username:
                uid = u.get(".id", "")
                break

        if uid is None:
            err(f"User '{username}' tidak ditemukan di router")
            return

        api.cmd("/user/set", **{"numbers": uid, "password": new_pwd})
        ok(f"Password {clr(username, C.CYAN)} berhasil diubah! ✅")

        # Update session tersimpan
        try:
            from ..session import SessionManager
            SessionManager.save(api.host, username, new_pwd)
            ok("Sesi tersimpan diperbarui")
        except Exception:
            pass

        warn("Gunakan password baru ini untuk login Winbox/SSH berikutnya")

    except Exception as e:
        err(f"Gagal ganti password: {e}")
