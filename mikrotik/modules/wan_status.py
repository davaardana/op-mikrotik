"""
modules/wan_status.py — Modul 12: Status WAN & ISP Detail

BUG FIX:
  - _fetch_all() mengembalikan 6 nilai tapi tuple di-unpack sebagai 'dhcp_clients'
    lalu di-unpack lagi ke 6 variabel — itu benar, tapi nama variabel pertama
    'dhcp_clients' menyesatkan → diganti langsung unpack di tempat
  - 'addrs' dan 'routes' di-fetch tapi tidak digunakan di run() → dihapus dari fetch
    untuk efisiensi; traceroute sudah cukup untuk info routing
  - 'info' tidak ada di import list padahal dipakai di _traceroute() → ditambahkan
"""
from ..ui import clr, C, section, ok, warn, err, info, run_with_spinner


def run(api):
    section("Status WAN & ISP Detail")
    try:
        # BUG FIX: fetch hanya data yang benar-benar dipakai
        dhcp_cl, ifaces, arp_table, dns_cfg = run_with_spinner(
            "Mengambil info WAN...", _fetch_wan_data, api
        )

        # ── DHCP Client (WAN) ───────────────────────────────
        print(f"\n  {clr('═══ DHCP CLIENT (WAN) ═══', C.BOLD + C.YELLOW)}")
        if not dhcp_cl:
            warn("Tidak ada DHCP client aktif (mungkin WAN pakai IP statis)")
        for dc in dhcp_cl:
            iface   = dc.get("interface", "?")
            status  = dc.get("status", "?")
            ip      = dc.get("address", "")
            expires = dc.get("expires-after", "?")
            gw      = dc.get("gateway", "?")
            dns1    = dc.get("primary-dns", "")
            dns2    = dc.get("secondary-dns", "")
            st_c    = C.GREEN if status == "bound" else C.RED

            print(f"  {'Interface':<22}: {clr(iface, C.CYAN)}")
            print(f"  {'Status':<22}: {clr(status, st_c)}")
            print(f"  {'IP WAN (dari modem)':<22}: {clr(ip or '─', C.WHITE)}")
            print(f"  {'Gateway (modem)':<22}: {clr(gw, C.GREEN)}")
            dns_txt = dns1 + ("  " + dns2 if dns2 else "")
            print(f"  {'DNS dari ISP':<22}: {clr(dns_txt or '─', C.DIM)}")
            print(f"  {'Lease expires':<22}: {clr(expires, C.DIM)}")

        # ── Interface Stats ─────────────────────────────────
        print(f"\n  {clr('═══ INTERFACE STATS ═══', C.BOLD + C.YELLOW)}")

        def fmt_bytes(b):
            if b >= 1_073_741_824: return f"{b / 1_073_741_824:.2f} GB"
            if b >= 1_048_576:     return f"{b / 1_048_576:.2f} MB"
            if b >= 1_024:         return f"{b / 1_024:.1f} KB"
            return f"{b} B"

        for iface in ifaces:
            name    = iface.get("name", "?")
            running = iface.get("running", "false") == "true"
            rx_b    = int(iface.get("rx-byte", 0))
            tx_b    = int(iface.get("tx-byte", 0))
            rx_err  = int(iface.get("rx-error", 0))
            tx_err  = int(iface.get("tx-error", 0))
            st      = clr("● UP  ", C.GREEN) if running else clr("● DOWN", C.RED)
            err_txt = clr(f"  err rx:{rx_err}/tx:{tx_err}", C.RED) \
                      if rx_err + tx_err > 0 else ""
            print(f"  {st} {clr(name, C.CYAN):<22} "
                  f"↓{fmt_bytes(rx_b):<12} ↑{fmt_bytes(tx_b):<12}{err_txt}")

        # ── ARP tabel WAN ───────────────────────────────────
        wan_arp = [a for a in arp_table
                   if a.get("interface", "") == "ether1"
                   and a.get("complete", "") == "true"]
        if wan_arp:
            print(f"\n  {clr('═══ ARP TABEL WAN (ether1) ═══', C.BOLD + C.YELLOW)}")
            for a in wan_arp:
                print(f"  {clr(a.get('address','?'), C.CYAN):<20} "
                      f"{a.get('mac-address','?'):<22} "
                      f"{clr(a.get('interface','?'), C.DIM)}")

        # ── DNS config ──────────────────────────────────────
        if dns_cfg:
            d = dns_cfg[0]
            print(f"\n  {clr('═══ DNS CONFIG ═══', C.BOLD + C.YELLOW)}")
            print(f"  {'Servers':<22}: {clr(d.get('servers','?'), C.GREEN)}")
            print(f"  {'Cache used':<22}: {clr(d.get('cache-used','?'), C.DIM)}")
            print(f"  {'Allow remote req':<22}: "
                  f"{clr(d.get('allow-remote-requests','?'), C.DIM)}")

        # ── Deep WAN Liveness Check ──────────────────────────
        print(f"\n  {clr('═══ DEEP WAN LIVENESS CHECK ═══', C.BOLD + C.YELLOW)}")
        gw_ip = dhcp_cl[0].get("gateway", "192.168.1.1") if dhcp_cl else "192.168.1.1"
        for label, target in [("Modem Gateway", gw_ip), ("Internet (1.1.1.1)", "1.1.1.1")]:
            try:
                p = api.talk(["/ping", f"=address={target}", "=count=2", "=interval=0.2"])
                last = p[-1] if p else {}
                loss = last.get("packet-loss", "100")
                rtt  = last.get("avg-rtt", "-")
                if str(loss) == "0":
                    print(f"  {clr('● TEMBUS', C.GREEN)}  {label:<20} ({target}) — {clr(rtt, C.CYAN)}")
                else:
                    print(f"  {clr('● PUTUS ', C.RED)}  {label:<20} ({target}) — loss {loss}%")
            except Exception as ex:
                print(f"  {clr('● ERROR ', C.RED)}  {label:<20} ({target}) — {ex}")

        # ── Traceroute ──────────────────────────────────────
        if input(
            f"\n  {clr('Traceroute ke 1.1.1.1 dari MikroTik? [y/N]: ', C.DIM)}"
        ).strip().lower() == "y":
            _traceroute(api)

    except Exception as exc:
        err(f"Gagal ambil WAN status: {exc}")


def _fetch_wan_data(api):
    """Ambil semua data WAN yang dibutuhkan dalam satu batch."""
    return (
        api.cmd("/ip/dhcp-client/print"),
        api.cmd("/interface/print"),
        api.cmd("/ip/arp/print"),
        api.cmd("/ip/dns/print"),
    )


def _traceroute(api):
    # BUG FIX: 'info' sebelumnya tidak ada di import — sekarang sudah diimport
    info("Traceroute (maks 10 hop)...")
    try:
        hops = api.talk([
            "/tool/traceroute",
            "=address=1.1.1.1",
            "=count=1",
            "=max-hops=10",
        ])
        print(f"\n  {'Hop':<6} {'IP':<22} {'RTT'}")
        print(clr("  " + "─" * 36, C.DIM))
        seen = set()
        for h in hops:
            hop_n = h.get("hop", "?")
            hop_a = h.get("address", "?")
            rtt   = h.get("rtt1", h.get("time", "?"))
            key   = (hop_n, hop_a)
            if key not in seen:
                seen.add(key)
                c = C.YELLOW if "192.168" in str(hop_a) else C.WHITE
                print(f"  {hop_n:<6} {clr(hop_a, c):<31} {rtt}")
    except Exception as exc:
        warn(f"Traceroute gagal: {exc}")
