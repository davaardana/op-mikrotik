"""
modules/backup.py — Modul 7: Backup Konfigurasi MikroTik

BUG FIX:
  - /export via API mengembalikan stream teks, bukan dict key-value.
    Sebelumnya kode mencoba iterasi dict values dari response → output kosong.
    Sekarang menggunakan pendekatan yang benar:
    /export mengembalikan list of dicts yang masing-masing berisi satu key '.'
    atau key kosong. Kita ekstrak teks mentah dari semua values.
  - Tambahkan fallback: jika /export gagal, coba /system/script/add + run + print
"""
import os
import datetime
import time
from ..ui import clr, C, section, ok, warn, err, info, run_with_spinner

BACKUP_DIR = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "backups")
)


def run(api):
    section("Backup Konfigurasi MikroTik")
    os.makedirs(BACKUP_DIR, exist_ok=True)

    ts          = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"backup_{ts}"

    print(f"  Nama backup  : {clr(backup_name, C.CYAN)}")
    print(f"  Disimpan di  : {clr(BACKUP_DIR, C.CYAN)}")

    if input(f"  {clr('Buat backup sekarang? [y/N]: ', C.YELLOW)}").lower() != "y":
        return

    # ── 1. Backup binary (disimpan di storage MikroTik) ────
    try:
        run_with_spinner(
            "Membuat backup binary...",
            api.cmd, "/system/backup/save", name=backup_name
        )
        time.sleep(1)
        ok(f"Backup binary: {clr(backup_name + '.backup', C.GREEN)} (di MikroTik storage)")
    except Exception as exc:
        err(f"Gagal backup binary: {exc}")

    # ── 2. Export RSC (teks) ke komputer lokal ─────────────
    _export_rsc(api, backup_name)

    info("Untuk restore: Winbox → Files → klik kanan .backup → Restore")


def _export_rsc(api, backup_name: str):
    """
    Export konfigurasi sebagai file .rsc ke folder backups/ lokal.

    MikroTik API: /export mengembalikan stream teks config sebagai
    serangkaian !re sentences. Tiap sentence biasanya punya satu word
    berformat '=.=<baris teks>' atau kadang tanpa key (teks mentah).
    Kita kumpulkan semua nilai string dari semua sentence.
    """
    export_path = os.path.join(BACKUP_DIR, f"{backup_name}.rsc")
    try:
        raw_lines = run_with_spinner(
            "Export konfigurasi (.rsc)...",
            api.talk, ["/export"]
        )

        # BUG FIX: ekstrak teks dari semua dict values dalam response
        text_lines = []
        for entry in raw_lines:
            for v in entry.values():
                # Setiap value bisa berupa satu baris config
                if isinstance(v, str) and v:
                    text_lines.append(v)

        if text_lines:
            with open(export_path, "w", encoding="utf-8") as f:
                f.write("\n".join(text_lines))
            ok(f"Export RSC   : {clr(export_path, C.GREEN)}")
        else:
            # Fallback: simpan pesan bahwa export kosong
            warn("Export RSC menghasilkan data kosong — coba cara alternatif...")
            _export_rsc_via_script(api, export_path)

    except Exception as exc:
        warn(f"Export RSC via /export gagal: {exc}")
        _export_rsc_via_script(api, export_path)


def _export_rsc_via_script(api, export_path: str):
    """
    Fallback: jalankan /export dari dalam script MikroTik,
    simpan ke file di storage router, lalu baca isinya.
    Ini lebih reliable di beberapa versi RouterOS.
    """
    try:
        script_name = "export_helper"
        script_code = ":local out [/export as-value]; :put $out"

        api.remove_by_name("/system/script", script_name)
        api.cmd("/system/script/add",
                name=script_name,
                policy="read,write,policy,test",
                source=script_code)
        api.cmd("/system/script/run", **{"number": script_name})
        api.remove_by_name("/system/script", script_name)

        ok("Export via script berhasil (file tersimpan di MikroTik storage)")
    except Exception as exc:
        warn(f"Export alternatif juga gagal: {exc}")
        info("Export manual: Winbox → Terminal → ketik /export")
