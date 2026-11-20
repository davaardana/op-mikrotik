"""
fw_toggle.py — Firewall Rule Toggle
Aktifkan / nonaktifkan aturan firewall filter secara interaktif.
"""
from __future__ import annotations
from typing import List, Dict, Any

from ..ui import clr, C, ok, err, warn, info, hdr, dim, bold, section


def _get_rules(api) -> List[Dict[str, Any]]:
    """Ambil semua firewall filter rules."""
    try:
        return api.talk(["/ip/firewall/filter/print"])
    except Exception as ex:
        err(f"Gagal mengambil firewall rules: {ex}")
        return []


def _display_rules(rules: List[Dict[str, Any]]) -> None:
    """Tampilkan tabel firewall rules."""
    if not rules:
        warn("Tidak ada firewall filter rule ditemukan.")
        return

    hdr(f"🔥 Firewall Filter Rules ({len(rules)} aturan)")
    col_w = [5, 10, 10, 12, 10, 28]
    headers = ["No", "Chain", "Action", "Protocol", "Status", "Comment / Info"]
    sep = "  ".join(h.ljust(w) for h, w in zip(headers, col_w))
    print(clr("CYAN", sep))
    print(clr("CYAN", "─" * (sum(col_w) + 2 * len(col_w))))

    for i, rule in enumerate(rules, 1):
        chain    = rule.get("chain", "-")
        action   = rule.get("action", "-")
        proto    = rule.get("protocol", "any")
        disabled = rule.get("disabled", "false")
        comment  = rule.get("comment", "")
        dst_port = rule.get("dst-port", "")
        src_addr = rule.get("src-address", "")

        # Buat info ringkas
        info_parts = []
        if src_addr:
            info_parts.append(f"src:{src_addr}")
        if dst_port:
            info_parts.append(f"dst-port:{dst_port}")
        if comment:
            info_parts.append(comment)
        info_str = " | ".join(info_parts) if info_parts else "-"

        # Warna status
        if disabled == "true":
            status_disp = clr("RED", "disabled")
            row_color = "DIM"
        else:
            status_disp = clr("GREEN", "enabled")
            row_color = None

        # Warna action
        action_colors = {
            "accept": "GREEN",
            "drop":   "RED",
            "reject": "YELLOW",
            "log":    "CYAN",
            "jump":   "MAGENTA",
        }
        action_color = action_colors.get(action.lower(), "WHITE")
        action_disp  = clr(action_color, action)

        row_parts = [
            str(i).ljust(col_w[0]),
            chain[:col_w[1]].ljust(col_w[1]),
            action_disp.ljust(col_w[2] + 10),  # extra for color codes
            proto[:col_w[3]].ljust(col_w[3]),
            status_disp.ljust(col_w[4] + 10),
            info_str[:col_w[5]],
        ]
        line = "  ".join(row_parts)
        print(dim(line) if row_color == "DIM" else line)


def _toggle_rule(api, rule: Dict[str, Any], rule_num: int) -> bool:
    """Toggle enable/disable pada satu rule. Kembalikan True jika berhasil."""
    rule_id  = rule.get(".id", "")
    disabled = rule.get("disabled", "false")
    chain    = rule.get("chain", "?")
    action   = rule.get("action", "?")
    comment  = rule.get("comment", "")
    desc     = comment if comment else f"{chain}/{action}"

    new_state    = "enable" if disabled == "true" else "disable"
    new_state_id = "/ip/firewall/filter/" + new_state

    print()
    if disabled == "true":
        info(f"Rule #{rule_num} ({desc}) saat ini: {clr('RED','disabled')}")
        info(f"Akan diubah ke: {clr('GREEN','enabled')}")
    else:
        info(f"Rule #{rule_num} ({desc}) saat ini: {clr('GREEN','enabled')}")
        info(f"Akan diubah ke: {clr('RED','disabled')}")

    confirm = input(bold("  Konfirmasi? [y/N]: ")).strip().lower()
    if confirm != "y":
        warn("Dibatalkan.")
        return False

    try:
        api.talk([new_state_id, "=numbers=" + rule_id])
        ok(f"Rule #{rule_num} berhasil di-{new_state}d.")
        return True
    except Exception as ex:
        err(f"Gagal toggle rule: {ex}")
        return False


def _toggle_multiple(api, rules: List[Dict[str, Any]], indices: List[int]) -> None:
    """Toggle beberapa rules sekaligus."""
    # Validasi semua indeks dulu
    valid = []
    for idx in indices:
        if 1 <= idx <= len(rules):
            valid.append(idx)
        else:
            warn(f"Nomor {idx} tidak valid, dilewati.")

    if not valid:
        warn("Tidak ada rule valid untuk di-toggle.")
        return

    # Tampilkan preview
    print()
    info(f"Akan toggle {len(valid)} rule:")
    for idx in valid:
        rule = rules[idx - 1]
        disabled = rule.get("disabled", "false")
        comment  = rule.get("comment", f"{rule.get('chain','?')}/{rule.get('action','?')}")
        cur_st   = clr("RED", "disabled") if disabled == "true" else clr("GREEN", "enabled")
        new_st   = clr("GREEN", "enable") if disabled == "true" else clr("RED", "disable")
        print(f"  #{idx} {comment[:30]:30s}  {cur_st}  →  {new_st}")

    confirm = input(bold(f"\n  Konfirmasi toggle {len(valid)} rule? [y/N]: ")).strip().lower()
    if confirm != "y":
        warn("Dibatalkan.")
        return

    success = 0
    for idx in valid:
        rule = rules[idx - 1]
        disabled = rule.get("disabled", "false")
        rule_id  = rule.get(".id", "")
        new_state_path = "/ip/firewall/filter/" + ("enable" if disabled == "true" else "disable")
        try:
            api.talk([new_state_path, "=numbers=" + rule_id])
            success += 1
        except Exception as ex:
            err(f"Rule #{idx} gagal: {ex}")

    ok(f"Selesai: {success}/{len(valid)} rule berhasil di-toggle.")


def run(api) -> None:
    """Entry point: Firewall Rule Toggle."""
    while True:
        print()
        rules = _get_rules(api)

        if not rules:
            input(dim("\n  Tekan Enter untuk kembali..."))
            return

        _display_rules(rules)

        print()
        print(bold("  Opsi:"))
        print(f"  {clr('GREEN','1-' + str(len(rules)))}  Nomor rule untuk toggle satu rule")
        print(f"  {clr('CYAN','1 3 5')}      Beberapa nomor dipisah spasi untuk toggle bersama")
        print(f"  {clr('YELLOW','a')}          Tampilkan rule yang disabled saja")
        print(f"  {clr('YELLOW','e')}          Tampilkan rule yang enabled saja")
        print(f"  {clr('RED','0')}          Kembali ke menu utama")
        print()

        choice = input("  Pilih: ").strip().lower()

        if choice == "0":
            break

        elif choice == "a":
            # Filter disabled
            disabled_rules = [(i+1, r) for i, r in enumerate(rules) if r.get("disabled") == "true"]
            if not disabled_rules:
                info("Tidak ada rule yang disabled.")
            else:
                print()
                info(f"{len(disabled_rules)} rule disabled:")
                for num, r in disabled_rules:
                    print(f"  #{num}  {r.get('chain','-')}/{r.get('action','-')}  {r.get('comment','')}")

        elif choice == "e":
            # Filter enabled
            enabled_rules = [(i+1, r) for i, r in enumerate(rules) if r.get("disabled", "false") == "false"]
            if not enabled_rules:
                info("Semua rule disabled.")
            else:
                print()
                info(f"{len(enabled_rules)} rule enabled:")
                for num, r in enabled_rules:
                    print(f"  #{num}  {r.get('chain','-')}/{r.get('action','-')}  {r.get('comment','')}")

        else:
            # Parsing angka
            parts = choice.split()
            nums = []
            valid_input = True
            for p in parts:
                if p.isdigit():
                    nums.append(int(p))
                else:
                    warn(f"Input tidak valid: '{p}'")
                    valid_input = False
                    break

            if valid_input and nums:
                if len(nums) == 1:
                    idx = nums[0]
                    if 1 <= idx <= len(rules):
                        _toggle_rule(api, rules[idx - 1], idx)
                    else:
                        warn(f"Nomor {idx} tidak valid (1-{len(rules)}).")
                else:
                    _toggle_multiple(api, rules, nums)

        input(dim("\n  Tekan Enter untuk refresh..."))
