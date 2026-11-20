"""modules/dns.py — Modul 13: Ganti DNS Router"""
from ..ui import clr, C, section, ok, warn, err, info


PRESETS = [
    ("1", "Cloudflare (tercepat)",   "1.1.1.1,1.0.0.1"),
    ("2", "Google DNS",              "8.8.8.8,8.8.4.4"),
    ("3", "Quad9 (aman + filter)",   "9.9.9.9,149.112.112.112"),
    ("4", "OpenDNS",                 "208.67.222.222,208.67.220.220"),
    ("5", "Cloudflare + Quad9 mix",  "1.1.1.1,9.9.9.9,8.8.8.8"),
    ("6", "Custom (ketik sendiri)",  ""),
]


def run(api):
    section("Ganti DNS Router")

    # Tampilkan DNS sekarang
    try:
        cur = api.cmd("/ip/dns/print")
        if cur:
            info(f"DNS sekarang : {clr(cur[0].get('servers','?'), C.CYAN)}")
    except Exception:
        pass

    print()
    for key, label, servers in PRESETS:
        s_txt = clr(f"  [{servers}]", C.DIM) if servers else ""
        print(f"  {clr(f'[{key}]', C.CYAN)} {label}{s_txt}")

    ch = input(f"\n  {clr('Pilih preset [1-6] atau Enter batal: ', C.YELLOW)}").strip()
    if not ch:
        return

    new_dns = ""
    for key, label, servers in PRESETS:
        if ch == key:
            if key == "6":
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

        # Update DHCP server network juga
        try:
            nets = api.cmd("/ip/dhcp-server/network/print")
            for n in nets:
                if n.get("address","").startswith("192.168.88"):
                    api.cmd("/ip/dhcp-server/network/set",
                            **{"numbers": n.get(".id",""), "dns-server": new_dns})
                    ok("DHCP server network DNS juga diperbarui ✅")
        except Exception:
            pass

    except Exception as e:
        err(f"Gagal ganti DNS: {e}")
