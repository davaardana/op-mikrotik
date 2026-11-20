"""
modules/deploy.py — Modul 6: Deploy Script .rsc ke MikroTik
Fitur utama:
  - Pecah file .rsc per bagian (# BAGIAN X:)
  - Deploy per bagian satu-per-satu
  - Jika satu bagian gagal: tanya retry / skip / abort
  - Tampilkan ringkasan hasil di akhir

BUG FIX:
  - filter API syntax `?name=X` dipindah ke manual filter via find_by_name()
    karena `**{"?name": sname}` menghasilkan `=?name=sname` yang salah format
  - variabel 'ok_' di list comprehension konflik dengan fungsi ok() → diganti 'is_ok'
"""
import os
import re
import time
from typing import List, Tuple

from ..ui import clr, C, section, ok, warn, err, info
from ..api import MAX_RETRY

# Path ke file .rsc relatif dari lokasi file ini (mikrotik/modules/deploy.py)
RSC_PATH = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "mikrotik_config.rsc")
)


def run(api):
    section("Deploy Konfigurasi ke MikroTik")

    if not os.path.exists(RSC_PATH):
        err(f"File tidak ditemukan: {RSC_PATH}")
        info("Pastikan mikrotik_config.rsc ada di folder op-mikrotik/")
        return

    with open(RSC_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    # ── Pecah per BAGIAN ────────────────────────────────────
    # Setiap bagian dimulai dengan blok "# ═══...\n# BAGIAN N: Judul"
    parts    = re.split(r"(?=# ={3,}\n# BAGIAN \d+:)", content)
    sections = []
    for s in parts:
        m = re.search(r"# BAGIAN (\d+): (.+)", s)
        if m:
            sections.append({
                "num":   int(m.group(1)),
                "title": m.group(2).strip(),
                "code":  s.strip(),
            })

    # Fallback jika pola tidak ditemukan (file tanpa penanda bagian)
    if not sections:
        sections = [{"num": 1, "title": "Full Config", "code": content.strip()}]

    print(f"  File   : {clr(RSC_PATH, C.CYAN)}")
    print(f"  Ukuran : {clr(str(len(content)) + ' bytes', C.WHITE)}")
    print(f"  Bagian : {clr(str(len(sections)) + ' bagian terdeteksi', C.GREEN)}")
    print()

    warn("PERHATIAN: Ini akan menimpa konfigurasi yang ada!")
    if input(f"  {clr('Lanjutkan deploy? [y/N]: ', C.RED)}").lower() != "y":
        info("Deploy dibatalkan")
        return

    hasil = []  # type: List[Tuple]  # (num, title, is_ok, error_msg)

    for sec in sections:
        num   = sec["num"]
        title = sec["title"]
        code  = sec["code"]
        sname = f"deploy_bag_{num}"

        # Hapus script lama jika ada — gunakan find_by_name agar filter benar
        # BUG FIX: dulu memakai **{"?name": sname} yang hasilkan =?name=sname (salah)
        try:
            api.remove_by_name("/system/script", sname)
        except Exception:
            pass

        # Upload & jalankan dengan retry interaktif
        is_ok      = False
        last_error = ""

        for attempt in range(1, MAX_RETRY + 1):
            try:
                api.cmd("/system/script/add",
                        name=sname,
                        policy="read,write,policy,test",
                        source=code)
                api.cmd("/system/script/run", **{"number": sname})

                # Bersihkan script setelah berhasil
                try:
                    api.remove_by_name("/system/script", sname)
                except Exception:
                    pass

                ok(f"Bagian {num}: {title}")
                is_ok = True
                break

            except Exception as exc:
                last_error = str(exc)
                err(f"Bagian {num} gagal (percobaan {attempt}/{MAX_RETRY}): {exc}")

                if attempt < MAX_RETRY:
                    act = input(
                        f"  {clr('[r]etry  [s]kip bagian ini  [a]bort semua → ', C.YELLOW)}"
                    ).strip().lower()
                    if act == "a":
                        warn("Deploy dibatalkan oleh user")
                        _print_summary(hasil)
                        return
                    elif act == "s":
                        warn(f"Bagian {num} dilewati")
                        break
                    # else 'r' → loop lanjut retry
                else:
                    err(f"Bagian {num} GAGAL setelah {MAX_RETRY}x percobaan")

        hasil.append((num, title, is_ok, last_error))
        time.sleep(0.3)

    _print_summary(hasil)


def _print_summary(hasil: List[Tuple]):
    print()
    print(clr("  ── Ringkasan Deploy ──────────────────────────────", C.BOLD))
    # BUG FIX: 'ok_' dulu digunakan sebagai lambda-var yang menutupi fungsi ok()
    berhasil = sum(1 for _, _, is_ok, _ in hasil if is_ok)
    gagal    = len(hasil) - berhasil

    for num, title, is_ok, errmsg in hasil:
        status = clr("✓ OK    ", C.GREEN) if is_ok else clr("✗ GAGAL ", C.RED)
        print(f"  Bagian {num:<3} {status}  {title}")
        if not is_ok and errmsg:
            print(f"           {clr(errmsg[:70], C.DIM)}")

    print()
    ok(f"Berhasil: {berhasil}/{len(hasil)} bagian")
    if gagal:
        warn(f"Gagal   : {gagal} bagian — periksa /log print di MikroTik")
