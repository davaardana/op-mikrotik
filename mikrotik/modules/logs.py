"""modules/logs.py — Modul 10: Log Viewer & Security Hardening Audit"""
from ..ui import clr, C, section, ok, warn, err, info, mini_bar, run_with_spinner


def _view_logs(api) -> None:
    n_str = input(f"  {clr('Tampilkan berapa baris terakhir? [50]: ', C.DIM)}").strip()
    n = int(n_str) if n_str.isdigit() else 50
    logs = run_with_spinner("Mengambil log...", api.cmd, "/log/print")
    if not logs:
        warn("Tidak ada log")
        return

    recent = logs[-n:] if len(logs) > n else logs
    print()
    for log in recent:
        ts_str  = log.get("time", "")
        topics  = log.get("topics", "")
        message = log.get("message", "")

        if any(x in topics for x in ("error", "critical")):
            tc = C.RED
        elif "warning" in topics:
            tc = C.YELLOW
        elif "info" in topics:
            tc = C.BLUE
        else:
            tc = C.DIM

        print(f"  {clr(ts_str, C.DIM):<20} {clr(topics, tc):<18} {message}")


def _security_audit(api) -> None:
    section("Security Hardening & Brute-Force Audit")

    def _fetch_sec():
        return (
            api.cmd("/log/print"),
            api.cmd("/ip/service/print"),
            api.cmd("/ip/firewall/filter/print"),
            api.cmd("/user/print"),
        )

    logs, svcs, fw, users = run_with_spinner("Menganalisis keamanan router...", _fetch_sec)

    # 1. Hitung login failure di log
    fail_logs = [
        l for l in logs
        if any(k in l.get("message", "").lower() for k in ("login failure", "failed", "invalid password"))
    ]

    # 2. Cek service berisiko (telnet, ftp, www terbuka)
    risky_svcs = [
        s.get("name") for s in svcs
        if s.get("name") in ("telnet", "ftp", "www") and s.get("disabled", "false") != "true"
    ]

    # 3. Cek rule drop invalid & drop WAN di firewall
    has_drop_invalid = any(r.get("action") == "drop" and r.get("connection-state") == "invalid" and r.get("disabled", "false") != "true" for r in fw)
    has_drop_wan = any(r.get("action") == "drop" and "wan" in r.get("comment", "").lower() and r.get("disabled", "false") != "true" for r in fw)

    # 4. Hitung skor (100 max)
    score = 100
    if "telnet" in risky_svcs:
        score -= 20
    if "ftp" in risky_svcs:
        score -= 10
    if "www" in risky_svcs:
        score -= 5
    if not has_drop_invalid:
        score -= 15
    if not has_drop_wan:
        score -= 20
    if len(fail_logs) > 10:
        score -= 10

    score = max(0, score)
    grade = "A (Sangat Aman)" if score >= 85 else "B (Cukup Aman)" if score >= 65 else "C (Perlu Perbaikan)"

    print()
    print(f"  {clr('╭─ HASIL SECURITY HARDENING AUDIT ────────────────────────────────────────╮', C.CYAN)}")
    print(f"  {clr('│', C.CYAN)}  Skor Keamanan   : {mini_bar(score, 16)} {clr(f'{score}/100 ({grade})', C.BOLD + C.WHITE):<38} {clr('│', C.CYAN)}")
    print(f"  {clr('│', C.CYAN)}  Percobaan Gagal : {clr(str(len(fail_logs)) + ' event di log', C.RED if len(fail_logs) > 5 else C.GREEN):<58} {clr('│', C.CYAN)}")
    print(f"  {clr('│', C.CYAN)}  Service Terbuka : {clr(', '.join(risky_svcs) if risky_svcs else 'Semua service berisiko nonaktif', C.YELLOW if risky_svcs else C.GREEN):<58} {clr('│', C.CYAN)}")
    print(f"  {clr('│', C.CYAN)}  Firewall WAN    : {clr('Aktif ✓' if has_drop_wan else 'Tidak terdeteksi ⚠', C.GREEN if has_drop_wan else C.RED):<58} {clr('│', C.CYAN)}")
    print(f"  {clr('│', C.CYAN)}  Total User Admin: {clr(str(len(users)) + ' akun', C.CYAN):<58} {clr('│', C.CYAN)}")
    print(f"  {clr('╰' + '─' * 73 + '╯', C.CYAN)}")

    if fail_logs:
        print(f"\n  {clr('5 Log Login Gagal Terakhir:', C.YELLOW)}")
        for l in fail_logs[-5:]:
            print(f"    • {clr(l.get('time',''), C.DIM)} {l.get('message','')}")

    if risky_svcs:
        print()
        svc_list_str = ", ".join(risky_svcs)
        if input(f"  {clr(f'Nonaktifkan service berisiko ({svc_list_str}) sekarang? [y/N]: ', C.YELLOW)}").strip().lower() == "y":
            for svc in risky_svcs:
                try:
                    api.cmd("/ip/service/disable", numbers=svc)
                    ok(f"Service '{svc}' dinonaktifkan ✅")
                except Exception as e:
                    err(f"Gagal nonaktifkan {svc}: {e}")


def run(api):
    while True:
        section("Log Router & Security Audit [10]")
        print(f"  {clr('[1]', C.CYAN)} Lihat Log Router Terbaru")
        print(f"  {clr('[2]', C.CYAN)} 🛡️  Security Hardening & Brute-Force Audit")
        print(f"  {clr('[0]', C.RED)} Kembali")
        ch = input(f"\n  {clr('Pilih [0-2]: ', C.YELLOW)}").strip()
        if ch == "0" or not ch:
            break
        elif ch == "1":
            _view_logs(api)
        elif ch == "2":
            _security_audit(api)
        else:
            warn("Pilihan tidak valid.")
