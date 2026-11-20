"""modules/devices.py — Modul 2: Daftar Perangkat Terhubung + Export CSV"""
import os
import csv
import datetime
from typing import List, Dict
from ..ui import clr, C, section, ok, warn, run_with_spinner

BACKUP_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "backups")


def run(api):
    section("Perangkat Terhubung (DHCP Leases)")
    try:
        leases = run_with_spinner(
            "Mengambil daftar perangkat...", api.cmd, "/ip/dhcp-server/lease/print"
        )

        if not leases:
            warn("Tidak ada perangkat di DHCP lease")
            return

        print(f"\n  {'No':<4} {'IP Address':<18} {'MAC Address':<20} "
              f"{'Hostname':<24} {'Status':<12} {'Expires'}")
        print(clr("  " + "─" * 86, C.DIM))

        for i, d in enumerate(leases, 1):
            ip       = d.get("address", "?")
            mac      = d.get("mac-address", "?")
            hostname = d.get("host-name", d.get("comment", "Unknown"))[:22]
            status   = d.get("status", "?")
            expires  = d.get("expires-after", "─")
            blocked  = d.get("blocked", "false") == "true"

            st_c     = C.GREEN if status == "bound" else C.YELLOW
            blk_tag  = clr(" 🚫", C.RED) if blocked else ""
            print(f"  {str(i):<4} {clr(ip, C.CYAN):<27} {mac:<20} "
                  f"{hostname:<24} {clr(status, st_c):<21} "
                  f"{clr(expires, C.DIM)}{blk_tag}")

        ok(f"Total: {len(leases)} perangkat")

        if input(f"\n  {clr('Export ke CSV? [y/N]: ', C.DIM)}").strip().lower() == "y":
            _export_csv(leases)

    except Exception as e:
        from ..ui import err
        err(f"Gagal ambil data DHCP: {e}")


def _export_csv(leases: List[Dict]):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    fname = os.path.join(
        BACKUP_DIR,
        f"devices_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    )
    with open(fname, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["No", "IP", "MAC", "Hostname", "Status", "Expires", "Blocked"])
        for i, d in enumerate(leases, 1):
            w.writerow([
                i,
                d.get("address", "?"),
                d.get("mac-address", "?"),
                d.get("host-name", d.get("comment", "Unknown")),
                d.get("status", "?"),
                d.get("expires-after", "─"),
                d.get("blocked", "false"),
            ])
    ok(f"Disimpan: {clr(fname, C.GREEN)}")
