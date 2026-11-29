"""
bulk_block.py — Bulk Device Action (Block/Unblock Banyak Device Sekaligus)
Blokir atau buka blokir beberapa device DHCP secara batch.
"""
from __future__ import annotations
from typing import List, Dict, Any, Tuple

from ..ui import clr, C, ok, err, warn, info, hdr, dim, bold, section


# ─── Helpers ────────────────────────────────────────────────────────────────

def _get_leases(api) -> List[Dict[str, Any]]:
    """Ambil semua DHCP lease."""
    try:
        leases = api.talk(["/ip/dhcp-server/lease/print"])
        return [l for l in leases if l.get("mac-address")]
    except Exception as ex:
        err(f"Gagal mengambil DHCP leases: {ex}")
        return []


def _get_blocked_macs(api) -> set:
    """Ambil MAC yang sudah ada di address-list 'blocked'."""
    try:
        entries = api.talk([
            "/ip/firewall/address-list/print",
            "?list=blocked",
        ])
        return {e.get("address", "").upper() for e in entries if e.get("address")}
    except Exception:
        return set()


def _display_leases(leases: List[Dict[str, Any]], blocked_macs: set) -> None:
    """Tampilkan tabel leases dengan status blokir."""
    hdr(f"📋 Daftar DHCP Leases ({len(leases)} device)")

    col_w = [5, 20, 18, 22, 10]
    headers = ["No", "Hostname", "IP Address", "MAC Address", "Status"]
    sep = "  ".join(h.ljust(w) for h, w in zip(headers, col_w))
    print(clr("CYAN", sep))
    print(clr("CYAN", "─" * (sum(col_w) + 2 * len(col_w))))

    for i, lease in enumerate(leases, 1):
        host    = lease.get("host-name", lease.get("comment", "(no name)"))
        ip      = lease.get("address", "-")
        mac     = lease.get("mac-address", "-")
        blocked = mac.upper() in blocked_macs

        status_disp = clr("RED", "🚫 blocked") if blocked else clr("GREEN", "✓ online")

        row = [
            str(i).ljust(col_w[0]),
            str(host)[:col_w[1]].ljust(col_w[1]),
            str(ip)[:col_w[2]].ljust(col_w[2]),
            str(mac)[:col_w[3]].ljust(col_w[3]),
            status_disp,
        ]
        line = "  ".join(row)
        print(dim(line) if blocked else line)


def _parse_selection(raw: str, max_num: int) -> Tuple[List[int], List[str]]:
    """
    Parse input range/list seperti "1 2 3" atau "1-5" atau "1,2,5" atau campuran.
    Kembalikan (valid_indices, error_messages).
    """
    valid: List[int] = []
    errors: List[str] = []

    # Normalize separators
    raw = raw.replace(",", " ").replace(";", " ")
    parts = raw.split()

    for part in parts:
        if "-" in part and not part.startswith("-"):
            # Range: "2-7"
            try:
                start_s, end_s = part.split("-", 1)
                start = int(start_s)
                end   = int(end_s)
                if start > end:
                    errors.append(f"Range '{part}' tidak valid (start > end).")
                else:
                    for n in range(start, end + 1):
                        if 1 <= n <= max_num and n not in valid:
                            valid.append(n)
                        elif n > max_num:
                            errors.append(f"Nomor {n} melebihi jumlah device ({max_num}).")
            except ValueError:
                errors.append(f"'{part}' bukan range yang valid.")
        else:
            try:
                n = int(part)
                if 1 <= n <= max_num:
                    if n not in valid:
                        valid.append(n)
                else:
                    errors.append(f"Nomor {n} di luar rentang (1-{max_num}).")
            except ValueError:
                errors.append(f"'{part}' bukan angka.")

    valid.sort()
    return valid, errors


def _block_device(api, mac: str, host: str, ip: str = "") -> bool:
    """Tambahkan MAC ke address-list 'blocked' dan putus koneksi aktifnya."""
    try:
        api.talk([
            "/ip/firewall/address-list/add",
            "=list=blocked",
            "=address=" + mac,
            "=comment=blocked-" + host,
        ])
        if ip and ip != "-":
            from .block import kill_active_connections
            killed = kill_active_connections(api, ip)
            if killed > 0:
                info(f"  ⚡ {killed} sesi aktif milik {ip} diputus.")
        return True
    except Exception as ex:
        err(f"  Gagal blokir {host} ({mac}): {ex}")
        return False


def _unblock_device(api, mac: str, host: str) -> bool:
    """Hapus MAC dari address-list 'blocked'."""
    try:
        entries = api.talk([
            "/ip/firewall/address-list/print",
            "?list=blocked",
            "?address=" + mac,
        ])
        if not entries:
            warn(f"  {host} ({mac}) tidak ada di daftar blocked.")
            return False
        for entry in entries:
            entry_id = entry.get(".id", "")
            if entry_id:
                api.talk(["/ip/firewall/address-list/remove", "=.id=" + entry_id])
        return True
    except Exception as ex:
        err(f"  Gagal unblokir {host} ({mac}): {ex}")
        return False


def _ensure_firewall_rule(api) -> None:
    """
    Pastikan ada firewall rule yang men-drop traffic dari address-list 'blocked'.
    Tambahkan jika belum ada.
    """
    try:
        rules = api.talk([
            "/ip/firewall/filter/print",
            "?src-address-list=blocked",
        ])
        if not rules:
            api.talk([
                "/ip/firewall/filter/add",
                "=chain=forward",
                "=src-address-list=blocked",
                "=action=drop",
                "=comment=auto-block-bulk",
                "=place-before=0",
            ])
            info("Firewall rule 'drop blocked list' ditambahkan otomatis.")
    except Exception:
        pass  # Non-fatal — rule mungkin sudah ada atau nama berbeda


def run(api) -> None:
    """Entry point: Bulk Device Action."""
    while True:
        print()
        leases = _get_leases(api)

        if not leases:
            warn("Tidak ada DHCP lease ditemukan.")
            input(dim("\n  Tekan Enter untuk kembali..."))
            return

        blocked_macs = _get_blocked_macs(api)
        _display_leases(leases, blocked_macs)

        blocked_count   = sum(1 for l in leases if l.get("mac-address", "").upper() in blocked_macs)
        unblocked_count = len(leases) - blocked_count

        print()
        print(bold("  ═══════════════════════════════════════"))
        print(bold("  Ringkasan:") +
              f"  {clr('GREEN', str(unblocked_count) + ' online')}  |  "
              f"{clr('RED', str(blocked_count) + ' blocked')}")
        print()
        print(bold("  Cara input:"))
        print(dim("  • Angka tunggal: 3"))
        print(dim("  • Beberapa angka: 1 2 5 (spasi/koma/titik koma)"))
        print(dim("  • Range: 2-7  atau  1-3 5 8"))
        print()
        print(f"  {clr('RED','b')}  Block device yang dipilih")
        print(f"  {clr('GREEN','u')}  Unblock device yang dipilih")
        print(f"  {clr('YELLOW','ba')} Block SEMUA device")
        print(f"  {clr('YELLOW','ua')} Unblock SEMUA device")
        print(f"  {clr('RED','0')}  Kembali ke menu utama")
        print()

        raw_choice = input("  Pilih aksi [b/u/ba/ua/0]: ").strip().lower()

        if raw_choice == "0":
            break

        # ── Block ALL ──────────────────────────────────────────────
        elif raw_choice == "ba":
            unblocked = [(i+1, l) for i, l in enumerate(leases)
                         if l.get("mac-address", "").upper() not in blocked_macs]
            if not unblocked:
                info("Semua device sudah dalam kondisi blocked.")
                input(dim("\n  Tekan Enter..."))
                continue

            print()
            warn(f"⚠️  Akan memblokir SEMUA {len(unblocked)} device yang belum diblokir!")
            print()
            for num, l in unblocked:
                host = l.get("host-name", l.get("comment", "(no name)"))
                mac  = l.get("mac-address", "-")
                print(f"  #{num}  {host:<20}  {mac}")

            confirm = input(bold(f"\n  Konfirmasi block {len(unblocked)} device? [y/N]: ")).strip().lower()
            if confirm != "y":
                warn("Dibatalkan.")
                input(dim("\n  Tekan Enter..."))
                continue

            _ensure_firewall_rule(api)
            success = 0
            for num, l in unblocked:
                host = l.get("host-name", l.get("comment", f"device-{num}"))
                mac  = l.get("mac-address", "")
                ip   = l.get("address", "")
                print(f"  Memproses {success+1}/{len(unblocked)}: {host}...", end=" ", flush=True)
                if _block_device(api, mac, host, ip):
                    print(clr("RED", "blocked"))
                    success += 1
                else:
                    print(clr("YELLOW", "gagal"))

            print()
            ok(f"Selesai: {success}/{len(unblocked)} device berhasil diblokir.")

        # ── Unblock ALL ────────────────────────────────────────────
        elif raw_choice == "ua":
            blocked = [(i+1, l) for i, l in enumerate(leases)
                       if l.get("mac-address", "").upper() in blocked_macs]
            if not blocked:
                info("Tidak ada device yang diblokir.")
                input(dim("\n  Tekan Enter..."))
                continue

            print()
            info(f"Akan membuka blokir {len(blocked)} device:")
            for num, l in blocked:
                host = l.get("host-name", l.get("comment", "(no name)"))
                mac  = l.get("mac-address", "-")
                print(f"  #{num}  {host:<20}  {mac}")

            confirm = input(bold(f"\n  Konfirmasi unblock {len(blocked)} device? [y/N]: ")).strip().lower()
            if confirm != "y":
                warn("Dibatalkan.")
                input(dim("\n  Tekan Enter..."))
                continue

            success = 0
            for num, l in blocked:
                host = l.get("host-name", l.get("comment", f"device-{num}"))
                mac  = l.get("mac-address", "")
                print(f"  Memproses {success+1}/{len(blocked)}: {host}...", end=" ", flush=True)
                if _unblock_device(api, mac, host):
                    print(clr("GREEN", "unblocked"))
                    success += 1
                else:
                    print(clr("YELLOW", "gagal"))

            print()
            ok(f"Selesai: {success}/{len(blocked)} device berhasil di-unblokir.")

        # ── Block / Unblock Selected ───────────────────────────────
        elif raw_choice in ("b", "u"):
            action_name = "Block" if raw_choice == "b" else "Unblock"
            print()
            raw_nums = input(f"  Masukkan nomor device untuk {action_name} (pisah spasi/koma): ").strip()
            if not raw_nums:
                warn("Tidak ada input.")
                input(dim("\n  Tekan Enter..."))
                continue

            indices, errors = _parse_selection(raw_nums, len(leases))
            for e in errors:
                warn(e)

            if not indices:
                warn("Tidak ada device yang valid dipilih.")
                input(dim("\n  Tekan Enter..."))
                continue

            # Preview
            print()
            info(f"{action_name} {len(indices)} device:")
            selected = []
            for idx in indices:
                l = leases[idx - 1]
                host = l.get("host-name", l.get("comment", f"device-{idx}"))
                mac  = l.get("mac-address", "-")
                is_blocked = mac.upper() in blocked_macs
                print(f"  #{idx}  {host:<20}  {mac}  {'[sudah blocked]' if is_blocked and raw_choice == 'b' else ''}")
                selected.append((idx, l))

            confirm = input(bold(f"\n  Konfirmasi {action_name} {len(indices)} device? [y/N]: ")).strip().lower()
            if confirm != "y":
                warn("Dibatalkan.")
                input(dim("\n  Tekan Enter..."))
                continue

            if raw_choice == "b":
                _ensure_firewall_rule(api)

            success = 0
            total   = len(selected)
            for pos, (idx, l) in enumerate(selected, 1):
                host = l.get("host-name", l.get("comment", f"device-{idx}"))
                mac  = l.get("mac-address", "")
                ip   = l.get("address", "")
                print(f"  Memproses {pos}/{total}: {host}...", end=" ", flush=True)

                if raw_choice == "b":
                    mac_up = mac.upper()
                    if mac_up in blocked_macs:
                        print(clr("YELLOW", "sudah blocked, dilewati"))
                        success += 1
                        continue
                    if _block_device(api, mac, host, ip):
                        print(clr("RED", "blocked ✓"))
                        success += 1
                    else:
                        print(clr("YELLOW", "gagal"))
                else:
                    if _unblock_device(api, mac, host):
                        print(clr("GREEN", "unblocked ✓"))
                        success += 1
                    else:
                        print(clr("YELLOW", "gagal"))

            print()
            ok(f"Selesai: {success}/{total} device berhasil di-{action_name.lower()}.")

        else:
            warn("Pilihan tidak dikenal. Gunakan b/u/ba/ua/0.")

        input(dim("\n  Tekan Enter untuk refresh..."))
