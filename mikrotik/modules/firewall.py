"""modules/firewall.py — Modul 11: Firewall, Fasttrack Audit & RAW Protection"""
from ..ui import clr, C, section, ok, warn, err, info, mini_bar, run_with_spinner


def _fmt_bytes(b: int) -> str:
    if b >= 1_073_741_824:
        return f"{b / 1_073_741_824:.2f} GB"
    if b >= 1_048_576:
        return f"{b / 1_048_576:.1f} MB"
    if b >= 1_024:
        return f"{b / 1_024:.1f} KB"
    return f"{b} B"


def _view_filter_and_audit(api) -> None:
    rules = run_with_spinner("Mengambil firewall filter & statistik...", api.cmd, "/ip/firewall/filter/print")
    if not rules:
        warn("Tidak ada firewall rules")
        return

    # Hitung Fasttrack vs Non-Fasttrack di forward chain
    ft_bytes = 0
    fwd_bytes = 0
    for r in rules:
        if r.get("chain") == "forward" and r.get("disabled", "false") != "true":
            b = int(r.get("bytes", 0) or 0)
            act = r.get("action", "")
            if act == "fasttrack-connection" or "fasttrack" in r.get("comment", "").lower():
                ft_bytes = max(ft_bytes, b)
            elif act == "accept":
                fwd_bytes += b

    total_fwd = ft_bytes + fwd_bytes
    ft_pct = int(round(ft_bytes * 100 / total_fwd)) if total_fwd > 0 else 0

    print()
    print(f"  {clr('╭─ FASTTRACK & PACKET FLOW AUDIT ────────────────────────────────────────╮', C.CYAN)}")
    print(f"  {clr('│', C.CYAN)}  Efisiensi Fasttrack : {mini_bar(ft_pct, 16)} {clr(f'{ft_pct}%', C.BOLD + C.WHITE)} "
          f"({clr(_fmt_bytes(ft_bytes), C.GREEN)} fasttrack vs {clr(_fmt_bytes(fwd_bytes), C.YELLOW)} normal)   {clr('│', C.CYAN)}")
    print(f"  {clr('╰' + '─' * 72 + '╯', C.CYAN)}")

    print(f"\n  {'No':<4} {'Chain':<10} {'Proto':<8} {'Action':<22} {'Traffic':>10}  {'Comment'}")
    print(clr("  " + "─" * 84, C.DIM))

    for i, r in enumerate(rules, 1):
        chain    = r.get("chain", "?")
        action   = r.get("action", "?")
        proto    = r.get("protocol", "─")
        comment  = r.get("comment", "")
        disabled = r.get("disabled", "false") == "true"
        byt      = _fmt_bytes(int(r.get("bytes", 0) or 0))

        ac = (
            C.CYAN if action == "fasttrack-connection"
            else C.GREEN if action == "accept"
            else C.RED if action == "drop"
            else C.YELLOW
        )
        row = (
            f"  {str(i):<4} {chain:<10} {proto:<8} "
            f"{clr(action.ljust(22), ac)} {byt:>10}  {comment}"
        )
        if disabled:
            row = clr(row + "  [DISABLED]", C.DIM)
        print(row)


def _manage_raw_protection(api) -> None:
    section("Firewall RAW Layer (Pre-Conntrack Protection)")
    info("Filter RAW memblokir paket sampah/bogon sebelum masuk RAM Conntrack (hemat CPU hAP lite).")

    try:
        raws = api.cmd("/ip/firewall/raw/print")
    except Exception as e:
        err(f"Gagal baca RAW firewall: {e}")
        return

    print()
    if not raws:
        warn("Belum ada rule di /ip/firewall/raw.")
    else:
        print(f"  {'No':<4} {'Chain':<12} {'Action':<12} {'Bytes':>10}  {'Comment'}")
        print(clr("  " + "─" * 68, C.DIM))
        for i, r in enumerate(raws, 1):
            byt = _fmt_bytes(int(r.get("bytes", 0) or 0))
            print(f"  {str(i):<4} {r.get('chain','?'):<12} {clr(r.get('action','?'), C.RED):<21} {byt:>10}  {r.get('comment','')}")

    print()
    print(f"  {clr('[1]', C.GREEN)} Pasang Proteksi RAW Ringan (Drop invalid TCP/Smurf/Port-0 dari WAN)")
    print(f"  {clr('[2]', C.RED)} Hapus Proteksi RAW yang dipasang DAVA OPM")
    print(f"  {clr('[0]', C.DIM)} Kembali")
    ch = input(f"\n  {clr('Pilih: ', C.YELLOW)}").strip()

    if ch == "1":
        rules_to_add = [
            {"chain": "prerouting", "in-interface": "ether1", "protocol": "tcp", "tcp-flags": "!fin,!syn,!rst,!ack", "action": "drop", "comment": "dava-opm-raw: drop null flags"},
            {"chain": "prerouting", "in-interface": "ether1", "protocol": "tcp", "tcp-flags": "fin,syn", "action": "drop", "comment": "dava-opm-raw: drop syn+fin"},
            {"chain": "prerouting", "in-interface": "ether1", "protocol": "tcp", "tcp-flags": "syn,rst", "action": "drop", "comment": "dava-opm-raw: drop syn+rst"},
            {"chain": "prerouting", "in-interface": "ether1", "src-address": "0.0.0.0/8", "action": "drop", "comment": "dava-opm-raw: drop bogon 0/8"},
        ]
        existing = {r.get("comment", "") for r in raws}
        added = 0
        for rule in rules_to_add:
            if rule["comment"] not in existing:
                api.cmd("/ip/firewall/raw/add", **rule)
                added += 1
        ok(f"Proteksi RAW aktif! ({added} rule baru ditambahkan)")
    elif ch == "2":
        removed = 0
        for r in raws:
            if r.get("comment", "").startswith("dava-opm-raw"):
                api.cmd("/ip/firewall/raw/remove", numbers=r.get(".id"))
                removed += 1
        ok(f"{removed} rule RAW DAVA OPM dihapus.")


def _add_filter_rule(api) -> None:
    section("Tambah Firewall Filter Rule")
    ip = input(f"  {clr('IP Address sumber yang ingin diblokir (Enter batal): ', C.YELLOW)}").strip()
    if not ip:
        return
    comment = input(f"  {clr('Keterangan / Comment [dava-opm-drop]: ', C.DIM)}").strip() or "dava-opm-drop"
    try:
        api.cmd("/ip/firewall/filter/add", chain="forward", **{"src-address": ip}, action="drop", comment=comment)
        ok(f"Rule drop untuk {ip} berhasil ditambahkan ✅")
    except Exception as e:
        err(f"Gagal menambah rule: {e}")


def run(api):
    while True:
        section("Firewall & Packet Flow Engine [11]")
        print(f"  {clr('[1]', C.CYAN)} Lihat Filter Rules & Fasttrack Efficiency Audit")
        print(f"  {clr('[2]', C.CYAN)} Firewall RAW Layer (Pre-Conntrack Anti-DDoS & Bogon)")
        print(f"  {clr('[3]', C.CYAN)} Tambah Filter Drop IP")
        print(f"  {clr('[0]', C.RED)} Kembali")
        ch = input(f"\n  {clr('Pilih [0-3]: ', C.YELLOW)}").strip()
        if ch == "0" or not ch:
            break
        elif ch == "1":
            _view_filter_and_audit(api)
        elif ch == "2":
            _manage_raw_protection(api)
        elif ch == "3":
            _add_filter_rule(api)
        else:
            warn("Pilihan tidak valid.")
