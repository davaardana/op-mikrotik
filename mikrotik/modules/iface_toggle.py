"""
Menu [19] Interface Toggle (Enable/Disable)
Tampilkan status interface dan toggle enable/disable.
"""

from ..ui import clr, C, section, ok, warn, err, info, run_with_spinner

# Interface WAN yang kritis — tampilkan peringatan khusus
_WAN_IFACES = {"ether1"}


def _list_interfaces(api):
    """Ambil dan tampilkan semua interface beserta statusnya."""
    interfaces = run_with_spinner(
        lambda: api.cmd("/interface/print"),
        "Mengambil daftar interface...",
    )
    if interfaces is None:
        interfaces = []

    section("Daftar Interface")
    if not interfaces:
        info("Tidak ada interface ditemukan.")
        return interfaces

    header = f"{'No':<4} {'Nama':<24} {'Type':<14} {'Running':<10} {'Status'}"
    print(C.CYAN + header + C.RESET)
    print("-" * len(header))
    for i, iface in enumerate(interfaces, 1):
        name     = iface.get("name", "-")
        itype    = iface.get("type", "-")
        running  = iface.get("running", "false")
        disabled = iface.get("disabled", "false")

        run_str  = C.GREEN + "yes" + C.RESET if running == "true" else C.RED + "no" + C.RESET
        dis_str  = C.RED + "DISABLED" + C.RESET if disabled == "true" else C.GREEN + "enabled" + C.RESET

        wan_tag  = f" {C.YELLOW}[WAN]{C.RESET}" if name.lower() in _WAN_IFACES else ""
        print(f"{i:<4} {name:<24} {itype:<14} {run_str:<10} {dis_str}{wan_tag}")
    return interfaces


def _toggle(api, interfaces):
    """Toggle enable/disable interface yang dipilih."""
    if not interfaces:
        warn("Tidak ada interface tersedia.")
        return

    try:
        no = int(input(f"\n{C.YELLOW}Nomor interface yang akan di-toggle (0=batal): {C.RESET}").strip())
    except ValueError:
        warn("Input tidak valid.")
        return

    if no == 0:
        info("Dibatalkan.")
        return
    if no < 1 or no > len(interfaces):
        warn("Nomor di luar jangkauan.")
        return

    iface    = interfaces[no - 1]
    name     = iface.get("name", "-")
    disabled = iface.get("disabled", "false") == "true"

    # Tampilkan status sebelum toggle
    print(f"\nInterface : {C.CYAN}{name}{C.RESET}")
    print(f"Status    : {'DISABLED' if disabled else C.GREEN + 'enabled' + C.RESET}")
    print(f"Running   : {iface.get('running', 'false')}")

    if disabled:
        # Akan diaktifkan
        action_path = "/interface/enable"
        action_word = "mengaktifkan"
        new_status  = C.GREEN + "enabled" + C.RESET
        prompt_msg  = f"Aktifkan interface {C.CYAN}'{name}'{C.RESET}? [y/N] "
    else:
        # Akan dinonaktifkan — perlu konfirmasi
        action_path = "/interface/disable"
        action_word = "menonaktifkan"
        new_status  = C.RED + "DISABLED" + C.RESET

        # Peringatan khusus untuk WAN
        if name.lower() in _WAN_IFACES:
            print(
                f"\n{C.RED}⚠  PERINGATAN KRITIS: '{name}' adalah interface WAN!{C.RESET}\n"
                f"   Menonaktifkan interface ini AKAN MEMUTUS koneksi ke router.\n"
                f"   Kamu mungkin tidak bisa terhubung kembali secara remote!"
            )
        prompt_msg = f"Nonaktifkan interface {C.RED}'{name}'{C.RESET}? [y/N] "

    confirm = input(prompt_msg).strip().lower()
    if confirm != "y":
        info("Dibatalkan.")
        return

    try:
        run_with_spinner(
            lambda: api.cmd(action_path, **{".id": iface[".id"]}),
            f"Sedang {action_word} '{name}'...",
        )
        # Tampilkan status sesudah toggle
        print(f"\nStatus sesudah: {new_status}")
        ok(f"Interface '{name}' berhasil {'diaktifkan' if disabled else 'dinonaktifkan'}.")
    except Exception as e:
        err(f"Gagal toggle interface: {e}")


def run(api):
    """Entry point Menu [19] Interface Toggle."""
    while True:
        clr()
        section("Interface Toggle (Enable / Disable)")
        interfaces = _list_interfaces(api)

        if interfaces:
            print(f"\n{C.YELLOW}Masukkan nomor interface untuk toggle, atau 0 untuk kembali.{C.RESET}")
            _toggle(api, interfaces)
            input(f"\n{C.CYAN}[Enter] lanjutkan...{C.RESET}")
        else:
            input(f"\n{C.CYAN}[Enter] kembali...{C.RESET}")
            break
