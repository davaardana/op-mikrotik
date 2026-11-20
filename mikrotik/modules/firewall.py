"""modules/firewall.py — Modul 11: Lihat Firewall Filter Rules"""
from ..ui import clr, C, section, warn, err, run_with_spinner


def run(api):
    section("Firewall Filter Rules")
    try:
        rules = run_with_spinner(
            "Mengambil firewall rules...",
            api.cmd, "/ip/firewall/filter/print"
        )

        if not rules:
            warn("Tidak ada firewall rules")
            return

        print(f"\n  {'No':<4} {'Chain':<12} {'Protocol':<10} {'Action':<10} {'Comment'}")
        print(clr("  " + "─" * 72, C.DIM))

        for i, r in enumerate(rules, 1):
            chain    = r.get("chain", "?")
            action   = r.get("action", "?")
            proto    = r.get("protocol", "─")
            comment  = r.get("comment", "")
            disabled = r.get("disabled", "false") == "true"

            ac  = C.GREEN if action == "accept" else C.RED if action == "drop" else C.YELLOW
            row = (f"  {str(i):<4} {chain:<12} {proto:<10} "
                   f"{clr(action, ac):<19} {comment}")
            if disabled:
                row = clr(row + "  [DISABLED]", C.DIM)
            print(row)

    except Exception as e:
        err(f"Gagal ambil firewall: {e}")
