"""modules/ping.py — Modul 8: Ping Test dari MikroTik ke Internet"""
from ..ui import clr, C, section, info


def run(api):
    section("Ping Test dari MikroTik ke Internet")

    targets = [
        ("Cloudflare DNS", "1.1.1.1"),
        ("Google DNS",     "8.8.8.8"),
        ("Gateway Modem",  "192.168.1.1"),
        ("Quad9 DNS",      "9.9.9.9"),
    ]

    custom = input(f"  {clr('Tambah IP target ping (Enter = skip): ', C.YELLOW)}").strip()
    if custom:
        targets.append((custom, custom))

    print()
    print(f"  {'Target':<20} {'IP':<18} {'Avg RTT':<14} {'Min RTT':<12} {'Loss'}")
    print(clr("  " + "─" * 68, C.DIM))

    for name, ip in targets:
        try:
            result = api.talk([
                "/ping",
                f"=address={ip}",
                "=count=5",
                "=interval=0.3",
            ])
            if result:
                last    = result[-1]
                avg_rtt = last.get("avg-rtt", "?")
                min_rtt = last.get("min-rtt", "?")
                loss    = last.get("packet-loss", "?")

                rtt_num = float(str(avg_rtt).replace("ms","").strip()) \
                          if "ms" in str(avg_rtt) else 999
                rtt_c   = C.GREEN if rtt_num < 20 else C.YELLOW if rtt_num < 60 else C.RED
                loss_c  = C.GREEN if str(loss) == "0" else C.RED

                print(f"  {name:<20} {clr(ip, C.CYAN):<27} "
                      f"{clr(str(avg_rtt), rtt_c):<23} "
                      f"{clr(str(min_rtt), C.DIM):<21} "
                      f"{clr(str(loss) + '%', loss_c)}")
            else:
                print(f"  {name:<20} {ip:<18} {clr('No response', C.RED)}")

        except Exception as e:
            print(f"  {name:<20} {ip:<18} {clr(f'Error: {e}', C.RED)}")
