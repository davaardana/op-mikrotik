"""
Menu [16] Port Forward Manager
Kelola NAT dst-nat rules di MikroTik.
"""

from ..ui import clr, C, section, ok, warn, err, info, run_with_spinner


def _list_rules(api):
    """Tampilkan semua dst-nat rules."""
    rules = run_with_spinner(
        lambda: api.cmd("/ip/firewall/nat/print", **{"filter": "action=dst-nat"}),
        "Mengambil NAT rules...",
    )
    if rules is None:
        rules = []

    section("Port Forward Rules (dst-nat)")
    if not rules:
        info("Tidak ada port forward rule yang ditemukan.")
        return rules

    header = f"{'No':<4} {'Nama':<20} {'Proto':<8} {'Dst-Port':<12} {'To-Address':<18} {'To-Port':<10} {'Status'}"
    print(C.CYAN + header + C.RESET)
    print("-" * len(header))
    for i, r in enumerate(rules, 1):
        name     = r.get("comment", r.get("chain", "-"))
        proto    = r.get("protocol", "any")
        dst_port = r.get("dst-port", "-")
        to_addr  = r.get("to-addresses", "-")
        to_port  = r.get("to-ports", "-")
        disabled = r.get("disabled", "false")
        status   = C.RED + "disabled" + C.RESET if disabled == "true" else C.GREEN + "active" + C.RESET
        print(f"{i:<4} {name:<20} {proto:<8} {dst_port:<12} {to_addr:<18} {to_port:<10} {status}")
    return rules


def _add_rule(api):
    """Tambah port forward rule baru."""
    section("Tambah Port Forward")
    name     = input(f"{C.YELLOW}Nama/Komentar rule: {C.RESET}").strip()
    protocol = input(f"{C.YELLOW}Protocol (tcp/udp) [tcp]: {C.RESET}").strip() or "tcp"
    dst_port = input(f"{C.YELLOW}Dst-Port (port yang dituju dari luar): {C.RESET}").strip()
    to_addr  = input(f"{C.YELLOW}To-Address (IP internal tujuan): {C.RESET}").strip()
    to_port  = input(f"{C.YELLOW}To-Port (port internal tujuan): {C.RESET}").strip()

    if not all([name, dst_port, to_addr, to_port]):
        warn("Semua field wajib diisi. Rule tidak ditambahkan.")
        return

    confirm = input(
        f"\nTambah rule: {C.CYAN}{protocol}:{dst_port} → {to_addr}:{to_port}{C.RESET} ? [y/N] "
    ).strip().lower()
    if confirm != "y":
        info("Dibatalkan.")
        return

    try:
        run_with_spinner(
            lambda: api.cmd(
                "/ip/firewall/nat/add",
                chain="dstnat",
                action="dst-nat",
                protocol=protocol,
                **{"dst-port": dst_port, "to-addresses": to_addr, "to-ports": to_port, "comment": name},
            ),
            "Menambah rule...",
        )
        ok(f"Port forward '{name}' berhasil ditambahkan.")
    except Exception as e:
        err(f"Gagal menambah rule: {e}")


def _delete_rule(api, rules):
    """Hapus port forward rule by nomor."""
    if not rules:
        warn("Tidak ada rule yang bisa dihapus.")
        return

    section("Hapus Port Forward Rule")
    _list_rules(api)
    try:
        no = int(input(f"\n{C.YELLOW}Nomor rule yang akan dihapus (0=batal): {C.RESET}").strip())
    except ValueError:
        warn("Input tidak valid.")
        return

    if no == 0:
        info("Dibatalkan.")
        return
    if no < 1 or no > len(rules):
        warn("Nomor di luar jangkauan.")
        return

    rule = rules[no - 1]
    name = rule.get("comment", rule.get(".id", "-"))
    confirm = input(f"Hapus rule {C.RED}'{name}'{C.RESET} ? [y/N] ").strip().lower()
    if confirm != "y":
        info("Dibatalkan.")
        return

    try:
        run_with_spinner(
            lambda: api.cmd("/ip/firewall/nat/remove", **{".id": rule[".id"]}),
            "Menghapus rule...",
        )
        ok(f"Rule '{name}' berhasil dihapus.")
    except Exception as e:
        err(f"Gagal menghapus rule: {e}")


def run(api):
    """Entry point Menu [16] Port Forward Manager."""
    while True:
        clr()
        section("Port Forward Manager")
        print(f"  {C.CYAN}1{C.RESET}. Lihat semua port forward")
        print(f"  {C.CYAN}2{C.RESET}. Tambah port forward baru")
        print(f"  {C.CYAN}3{C.RESET}. Hapus port forward")
        print(f"  {C.CYAN}0{C.RESET}. Kembali ke menu utama")
        choice = input(f"\n{C.YELLOW}Pilih: {C.RESET}").strip()

        if choice == "1":
            clr()
            _list_rules(api)
            input(f"\n{C.CYAN}[Enter] kembali...{C.RESET}")
        elif choice == "2":
            clr()
            _add_rule(api)
            input(f"\n{C.CYAN}[Enter] kembali...{C.RESET}")
        elif choice == "3":
            clr()
            rules = _list_rules(api)
            _delete_rule(api, rules)
            input(f"\n{C.CYAN}[Enter] kembali...{C.RESET}")
        elif choice == "0":
            break
        else:
            warn("Pilihan tidak valid.")
