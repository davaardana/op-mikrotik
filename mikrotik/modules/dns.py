"""modules/dns.py — Modul 13: DNS Manager, Adblock Sinkhole & Force-DNS Redirect"""
from ..ui import clr, C, section, ok, warn, err, info


PRESETS = [
    ("1", "Cloudflare (tercepat)",           "1.1.1.1,1.0.0.1"),
    ("2", "Google DNS",                      "8.8.8.8,8.8.4.4"),
    ("3", "Quad9 (aman + anti-malware)",     "9.9.9.9,149.112.112.112"),
    ("4", "AdGuard DNS (blokir iklan)",      "94.140.14.14,94.140.15.15"),
    ("5", "AdGuard Family (iklan + dewasa)", "94.140.14.15,94.140.15.16"),
    ("6", "Cloudflare + Quad9 + Google",     "1.1.1.1,9.9.9.9,8.8.8.8"),
    ("7", "Custom (ketik sendiri)",          ""),
]

ADBLOCK_DOMAINS = [
    "doubleclick.net",
    "googleadservices.com",
    "googlesyndication.com",
    "adservice.google.com",
    "pagead2.googlesyndication.com",
    "ads.facebook.com",
    "an.facebook.com",
    "analytics.tiktok.com",
    "ads.tiktok.com",
    "ad.doubleclick.net",
    "taboola.com",
    "outbrain.com",
    "adnxs.com",
    "criteo.com",
    "scorecardresearch.com",
]


def _change_dns_server(api) -> None:
    print()
    for key, label, servers in PRESETS:
        s_txt = clr(f"  [{servers}]", C.DIM) if servers else ""
        print(f"  {clr(f'[{key}]', C.CYAN)} {label}{s_txt}")

    ch = input(f"\n  {clr('Pilih preset [1-7] atau Enter batal: ', C.YELLOW)}").strip()
    if not ch:
        return

    new_dns = ""
    for key, label, servers in PRESETS:
        if ch == key:
            if key == "7":
                new_dns = input(
                    f"  {clr('DNS baru (pisah koma, misal: 1.1.1.1,8.8.8.8): ', C.YELLOW)}"
                ).strip()
            else:
                new_dns = servers
            break

    if not new_dns:
        warn("DNS tidak diubah")
        return

    if input(f"  {clr(f'Set DNS ke {new_dns}? [y/N]: ', C.GREEN)}").lower() != "y":
        return

    try:
        api.cmd("/ip/dns/set",
                servers=new_dns,
                **{"allow-remote-requests": "yes",
                   "max-udp-packet-size":   "4096",
                   "cache-size":            "4096KiB"})
        api.cmd("/ip/dns/cache/flush")
        ok(f"DNS diubah ke: {clr(new_dns, C.GREEN)}")
        ok("DNS cache di-flush ✅")

        try:
            nets = api.cmd("/ip/dhcp-server/network/print")
            for n in nets:
                addr = n.get("address", "")
                if addr.startswith("10.") or addr.startswith("192.168."):
                    api.cmd("/ip/dhcp-server/network/set",
                            **{"numbers": n.get(".id", ""), "dns-server": new_dns})
                    ok(f"DHCP network ({addr}) DNS juga diperbarui ✅")
        except Exception:
            pass
    except Exception as e:
        err(f"Gagal ganti DNS: {e}")


def _manage_adblock_sinkhole(api) -> None:
    section("DNS Adblock Sinkhole Lokal (/ip/dns/static)")
    try:
        statics = api.cmd("/ip/dns/static/print")
    except Exception as e:
        err(f"Gagal baca DNS static: {e}")
        return

    dava_ads = [s for s in statics if s.get("comment") == "dava-adblock"]
    info(f"Domain adblock aktif saat ini: {clr(str(len(dava_ads)), C.CYAN)} domain")
    print(f"  {clr('[1]', C.GREEN)} Pasang Daftar Adblock Populer ({len(ADBLOCK_DOMAINS)} domain → 0.0.0.0)")
    print(f"  {clr('[2]', C.RED)} Hapus Semua Adblock Sinkhole DAVA OPM")
    print(f"  {clr('[0]', C.DIM)} Kembali")
    ch = input(f"\n  {clr('Pilih: ', C.YELLOW)}").strip()

    if ch == "1":
        existing_names = {s.get("name", "") for s in statics}
        added = 0
        for dom in ADBLOCK_DOMAINS:
            if dom not in existing_names:
                api.cmd("/ip/dns/static/add", name=dom, address="0.0.0.0", comment="dava-adblock")
                added += 1
        api.cmd("/ip/dns/cache/flush")
        ok(f"DNS Adblock Sinkhole aktif! ({added} domain baru ditambahkan + cache di-flush)")
    elif ch == "2":
        removed = 0
        for s in dava_ads:
            api.cmd("/ip/dns/static/remove", numbers=s.get(".id"))
            removed += 1
        api.cmd("/ip/dns/cache/flush")
        ok(f"{removed} domain adblock dihapus.")


def _manage_force_dns(api) -> None:
    section("Force-DNS Redirect (Paksa Semua HP Pakai DNS MikroTik)")
    info("Mencegah HP/aplikasi mengakali DNS/Adblock dengan DNS hardcode di port 53.")
    try:
        nats = api.cmd("/ip/firewall/nat/print")
    except Exception as e:
        err(f"Gagal baca NAT: {e}")
        return

    existing = [n for n in nats if n.get("comment", "").startswith("dava-force-dns")]
    status_txt = clr("● AKTIF", C.GREEN) if existing else clr("○ NONAKTIF", C.DIM)
    info(f"Status Force-DNS Redirect: {status_txt}")
    print(f"  {clr('[1]', C.GREEN)} Aktifkan Force-DNS Redirect (UDP & TCP port 53 → Router)")
    print(f"  {clr('[2]', C.RED)} Matikan Force-DNS Redirect")
    print(f"  {clr('[0]', C.DIM)} Kembali")
    ch = input(f"\n  {clr('Pilih: ', C.YELLOW)}").strip()

    if ch == "1":
        if existing:
            ok("Force-DNS sudah aktif.")
            return
        for proto in ("udp", "tcp"):
            api.cmd(
                "/ip/firewall/nat/add",
                chain="dstnat",
                protocol=proto,
                **{"dst-port": "53", "in-interface": "bridge"},
                action="redirect",
                **{"to-ports": "53"},
                comment=f"dava-force-dns-{proto}",
            )
        ok("Force-DNS Redirect (TCP/UDP 53) diaktifkan! ⚡")
    elif ch == "2":
        for n in existing:
            api.cmd("/ip/firewall/nat/remove", numbers=n.get(".id"))
        ok("Force-DNS Redirect dimatikan.")


def run(api):
    while True:
        section("DNS Manager, Adblock & Security [13]")
        try:
            cur = api.cmd("/ip/dns/print")
            if cur:
                d = cur[0]
                info(f"DNS Server : {clr(d.get('servers', '?'), C.CYAN)}  |  "
                     f"Cache: {clr(d.get('cache-used', '?'), C.WHITE)} / {d.get('cache-size', '?')}")
        except Exception:
            pass

        print()
        print(f"  {clr('[1]', C.CYAN)} Ganti Server DNS (Cloudflare / AdGuard / Quad9 / Custom)")
        print(f"  {clr('[2]', C.CYAN)} DNS Adblock Sinkhole Lokal (Blokir Iklan & Tracker)")
        print(f"  {clr('[3]', C.CYAN)} Force-DNS Redirect (Paksa Semua Klien Lewat DNS Router)")
        print(f"  {clr('[0]', C.RED)} Kembali")
        ch = input(f"\n  {clr('Pilih [0-3]: ', C.YELLOW)}").strip()
        if ch == "0" or not ch:
            break
        elif ch == "1":
            _change_dns_server(api)
        elif ch == "2":
            _manage_adblock_sinkhole(api)
        elif ch == "3":
            _manage_force_dns(api)
        else:
            warn("Pilihan tidak valid.")
