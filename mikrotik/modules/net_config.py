"""
modules/net_config.py — Modul 30: Pengaturan Jaringan Lokal (Mac & Windows)
Ubah IP Address, Subnet Mask, Gateway, dan DNS di adapter Mac/Windows:
  - Lihat status adapter saat ini (DHCP / Static, IP, Gateway, DNS)
  - Ganti dari Static → DHCP (Otomatis)
  - Ganti dari DHCP → Static IP (Manual: IP, Subnet, Gateway, DNS)
  - Ganti DNS saja (1.1.1.1, 8.8.8.8, dll) atau reset ke otomatis
"""

import os
import platform
import re
import subprocess
from typing import Dict, List, Optional, Tuple

from ..ui import clr, C, section, ok, warn, err, info


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_os() -> str:
    """Return 'mac', 'windows', atau nama OS lain."""
    sys_name = platform.system().lower()
    if sys_name == "darwin":
        return "mac"
    if sys_name == "windows":
        return "windows"
    return sys_name


def _valid_ipv4(ip: str) -> bool:
    """Validasi format IPv4 sederhana."""
    parts = ip.strip().split(".")
    if len(parts) != 4:
        return False
    for p in parts:
        if not p.isdigit():
            return False
        n = int(p)
        if n < 0 or n > 255:
            return False
    return True


def _run_cmd(cmd: List[str], timeout: int = 15) -> Tuple[int, str, str]:
    """Jalankan perintah sistem dan kembalikan (returncode, stdout, stderr)."""
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )
        return res.returncode, res.stdout.strip(), res.stderr.strip()
    except FileNotFoundError:
        return 127, "", f"Perintah tidak ditemukan: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 124, "", "Perintah timeout"
    except Exception as exc:
        return 1, "", str(exc)


# ── macOS Backend (networksetup) ──────────────────────────────────────────────

def _mac_list_services() -> List[Dict[str, str]]:
    """Ambil daftar network service macOS beserta info IP/Gateway/DNS."""
    rc, out, err_msg = _run_cmd(["networksetup", "-listallnetworkservices"])
    if rc != 0:
        raise RuntimeError(f"Gagal baca adapter macOS: {err_msg or out}")

    services = []
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith("An asterisk"):
            continue
        disabled = line.startswith("*")
        name = line.lstrip("*").strip()
        if disabled:
            continue

        info_map = _mac_get_service_info(name)
        services.append(info_map)
    return services


def _mac_get_service_info(service: str) -> Dict[str, str]:
    """Ambil detail IP, Subnet, Router/Gateway, Mode, dan DNS satu service macOS."""
    data = {
        "name": service,
        "mode": "Unknown",
        "ip": "-",
        "subnet": "-",
        "gateway": "-",
        "dns": "Otomatis (DHCP)",
    }
    rc, out, _ = _run_cmd(["networksetup", "-getinfo", service])
    if rc == 0:
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("DHCP Configuration"):
                data["mode"] = "DHCP"
            elif line.startswith("Manual Configuration"):
                data["mode"] = "Static"
            elif line.startswith("IP address:"):
                data["ip"] = line.split(":", 1)[1].strip() or "-"
            elif line.startswith("Subnet mask:"):
                data["subnet"] = line.split(":", 1)[1].strip() or "-"
            elif line.startswith("Router:"):
                val = line.split(":", 1)[1].strip()
                data["gateway"] = val if val and val != "(null)" else "-"

    rc_dns, out_dns, _ = _run_cmd(["networksetup", "-getdnsservers", service])
    if rc_dns == 0:
        if "aren't any DNS Servers" in out_dns or not out_dns:
            data["dns"] = "Otomatis (DHCP)"
        else:
            ips = [x.strip() for x in out_dns.splitlines() if x.strip()]
            data["dns"] = ", ".join(ips) if ips else "Otomatis (DHCP)"
    return data


def _mac_set_dhcp(service: str, reset_dns: bool = True) -> None:
    rc, out, err_msg = _run_cmd(["networksetup", "-setdhcp", service])
    if rc != 0:
        raise RuntimeError(err_msg or out or "Gagal mengubah ke DHCP")
    if reset_dns:
        rc2, out2, err2 = _run_cmd(["networksetup", "-setdnsservers", service, "Empty"])
        if rc2 != 0:
            warn(f"DHCP aktif, tapi reset DNS gagal: {err2 or out2}")


def _mac_set_static(
    service: str, ip: str, subnet: str, gateway: str, dns_list: List[str]
) -> None:
    rc, out, err_msg = _run_cmd(
        ["networksetup", "-setmanual", service, ip, subnet, gateway]
    )
    if rc != 0:
        raise RuntimeError(err_msg or out or "Gagal mengatur Static IP")
    if dns_list:
        rc2, out2, err2 = _run_cmd(["networksetup", "-setdnsservers", service] + dns_list)
        if rc2 != 0:
            warn(f"Static IP aktif, tapi set DNS gagal: {err2 or out2}")


def _mac_set_dns(service: str, dns_list: List[str]) -> None:
    args = dns_list if dns_list else ["Empty"]
    rc, out, err_msg = _run_cmd(["networksetup", "-setdnsservers", service] + args)
    if rc != 0:
        raise RuntimeError(err_msg or out or "Gagal mengubah DNS")


# ── Windows Backend (netsh) ───────────────────────────────────────────────────

def _win_parse_netsh_config(raw: str) -> List[Dict[str, str]]:
    """Parse output 'netsh interface ipv4 show config' menjadi list adapter."""
    adapters = []
    current = None  # type: Optional[Dict[str, str]]
    in_dns_block = False

    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped:
            in_dns_block = False
            continue

        # Header adapter baru: Configuration for interface "Wi-Fi"
        m = re.match(r'^Configuration for interface\s+"(.+)"', stripped, re.IGNORECASE)
        if m:
            if current:
                adapters.append(current)
            current = {
                "name": m.group(1),
                "mode": "Unknown",
                "ip": "-",
                "subnet": "-",
                "gateway": "-",
                "dns": "-",
            }
            in_dns_block = False
            continue

        if current is None:
            continue

        lower = stripped.lower()
        if lower.startswith("dhcp enabled:"):
            in_dns_block = False
            val = stripped.split(":", 1)[1].strip().lower()
            current["mode"] = "DHCP" if val in ("yes", "ya") else "Static"
        elif lower.startswith("ip address:"):
            in_dns_block = False
            current["ip"] = stripped.split(":", 1)[1].strip() or "-"
        elif lower.startswith("subnet prefix:"):
            in_dns_block = False
            # Contoh: "10.10.10.0/24 (mask 255.255.255.0)"
            m_mask = re.search(r'mask\s+([0-9.]+)', stripped, re.IGNORECASE)
            current["subnet"] = m_mask.group(1) if m_mask else stripped.split(":", 1)[1].strip()
        elif lower.startswith("default gateway:"):
            in_dns_block = False
            current["gateway"] = stripped.split(":", 1)[1].strip() or "-"
        elif "dns servers" in lower and ":" in stripped:
            in_dns_block = True
            val = stripped.split(":", 1)[1].strip()
            if val and val.lower() != "none":
                current["dns"] = val
            else:
                current["dns"] = "Otomatis / Kosong"
        elif in_dns_block and _valid_ipv4(stripped):
            if current["dns"] in ("-", "Otomatis / Kosong"):
                current["dns"] = stripped
            else:
                current["dns"] = current["dns"] + ", " + stripped
        else:
            in_dns_block = False

    if current:
        adapters.append(current)
    return adapters


def _win_list_services() -> List[Dict[str, str]]:
    rc, out, err_msg = _run_cmd(["netsh", "interface", "ipv4", "show", "config"])
    if rc != 0:
        raise RuntimeError(f"Gagal membaca konfigurasi netsh: {err_msg or out}")
    return _win_parse_netsh_config(out)


def _win_check_elevation(msg: str) -> str:
    low = msg.lower()
    if "elevation" in low or "administrator" in low or "denied" in low:
        return (
            f"{msg}\n"
            "  💡 Di Windows, tutup terminal lalu buka Command Prompt / PowerShell "
            "dengan klik kanan → 'Run as Administrator'."
        )
    return msg


def _win_set_dhcp(iface: str, reset_dns: bool = True) -> None:
    rc, out, err_msg = _run_cmd(
        ["netsh", "interface", "ipv4", "set", "address", f'name={iface}', "source=dhcp"]
    )
    if rc != 0:
        raise RuntimeError(_win_check_elevation(err_msg or out or "Gagal mengubah ke DHCP"))
    if reset_dns:
        rc2, out2, err2 = _run_cmd(
            ["netsh", "interface", "ipv4", "set", "dnsservers", f'name={iface}', "source=dhcp"]
        )
        if rc2 != 0:
            warn(f"DHCP aktif, tapi reset DNS gagal: {err2 or out2}")


def _win_set_static(
    iface: str, ip: str, subnet: str, gateway: str, dns_list: List[str]
) -> None:
    cmd = [
        "netsh", "interface", "ipv4", "set", "address",
        f'name={iface}', "source=static",
        f"address={ip}", f"mask={subnet}",
    ]
    if gateway and gateway != "-":
        cmd.append(f"gateway={gateway}")
    rc, out, err_msg = _run_cmd(cmd)
    if rc != 0:
        raise RuntimeError(_win_check_elevation(err_msg or out or "Gagal mengatur Static IP"))

    if dns_list:
        _win_set_dns(iface, dns_list)


def _win_set_dns(iface: str, dns_list: List[str]) -> None:
    if not dns_list:
        rc, out, err_msg = _run_cmd(
            ["netsh", "interface", "ipv4", "set", "dnsservers", f'name={iface}', "source=dhcp"]
        )
        if rc != 0:
            raise RuntimeError(_win_check_elevation(err_msg or out or "Gagal reset DNS"))
        return

    rc, out, err_msg = _run_cmd([
        "netsh", "interface", "ipv4", "set", "dnsservers",
        f'name={iface}', "source=static", f"address={dns_list[0]}", "register=primary",
    ])
    if rc != 0:
        raise RuntimeError(_win_check_elevation(err_msg or out or "Gagal mengatur DNS utama"))

    for idx, extra_dns in enumerate(dns_list[1:], start=2):
        rc2, out2, err2 = _run_cmd([
            "netsh", "interface", "ipv4", "add", "dnsservers",
            f'name={iface}', f"address={extra_dns}", f"index={idx}",
        ])
        if rc2 != 0:
            warn(f"DNS tambahan {extra_dns} gagal ditambahkan: {err2 or out2}")


# ── Dispatcher Lintas OS ──────────────────────────────────────────────────────

def list_adapters() -> List[Dict[str, str]]:
    os_name = _get_os()
    if os_name == "mac":
        return _mac_list_services()
    if os_name == "windows":
        return _win_list_services()
    raise RuntimeError(f"OS '{os_name}' belum didukung (khusus macOS & Windows).")


def apply_dhcp(adapter_name: str, reset_dns: bool = True) -> None:
    os_name = _get_os()
    if os_name == "mac":
        _mac_set_dhcp(adapter_name, reset_dns)
    elif os_name == "windows":
        _win_set_dhcp(adapter_name, reset_dns)
    else:
        raise RuntimeError(f"OS '{os_name}' belum didukung.")


def apply_static(
    adapter_name: str, ip: str, subnet: str, gateway: str, dns_list: List[str]
) -> None:
    os_name = _get_os()
    if os_name == "mac":
        _mac_set_static(adapter_name, ip, subnet, gateway, dns_list)
    elif os_name == "windows":
        _win_set_static(adapter_name, ip, subnet, gateway, dns_list)
    else:
        raise RuntimeError(f"OS '{os_name}' belum didukung.")


def apply_dns(adapter_name: str, dns_list: List[str]) -> None:
    os_name = _get_os()
    if os_name == "mac":
        _mac_set_dns(adapter_name, dns_list)
    elif os_name == "windows":
        _win_set_dns(adapter_name, dns_list)
    else:
        raise RuntimeError(f"OS '{os_name}' belum didukung.")


# ── UI Interaktif ─────────────────────────────────────────────────────────────

def _print_adapters(adapters: List[Dict[str, str]]) -> None:
    print()
    print(f"  {'No':<4} {'Adapter / Interface':<24} {'Mode':<8} {'IP Address':<16} {'Gateway':<16} {'DNS'}")
    print("  " + "─" * 88)
    for i, a in enumerate(adapters, 1):
        mode = a["mode"]
        mode_col = clr(mode.ljust(8), C.GREEN if mode == "DHCP" else C.YELLOW)
        ip_col = clr(a["ip"].ljust(16), C.CYAN if a["ip"] != "-" else C.DIM)
        print(
            f"  {clr(str(i).rjust(2), C.CYAN)}   "
            f"{a['name'][:23]:<24} {mode_col} {ip_col} {a['gateway']:<16} {a['dns']}"
        )
    print()


def _pick_adapter(adapters: List[Dict[str, str]]) -> Optional[Dict[str, str]]:
    if not adapters:
        warn("Tidak ada network adapter yang ditemukan.")
        return None
    raw = input(f"  {clr(f'Pilih nomor adapter [1-{len(adapters)}] (Enter batal): ', C.YELLOW)}").strip()
    if not raw:
        return None
    if not raw.isdigit():
        warn("Masukkan angka nomor adapter.")
        return None
    idx = int(raw) - 1
    if not (0 <= idx < len(adapters)):
        warn("Nomor adapter di luar jangkauan.")
        return None
    return adapters[idx]


def _prompt_ipv4(label: str, default: str = "", allow_empty: bool = False) -> Optional[str]:
    hint = f" [{clr(default, C.CYAN)}]" if default else ""
    while True:
        val = input(f"  {label}{hint}: ").strip()
        if not val:
            if default:
                return default
            if allow_empty:
                return ""
            warn("Nilai tidak boleh kosong.")
            continue
        if _valid_ipv4(val):
            return val
        warn(f"Format IP '{val}' tidak valid (contoh: 10.10.10.50).")


def _prompt_dns_list(default: str = "1.1.1.1,8.8.8.8") -> List[str]:
    raw = input(
        f"  DNS Server (pisah koma, Enter={clr(default, C.CYAN)}, ketik 'auto' untuk DHCP): "
    ).strip()
    if not raw:
        raw = default
    if raw.lower() in ("auto", "dhcp", "empty", "kosong"):
        return []
    dns_list = []
    for part in raw.split(","):
        ip = part.strip()
        if _valid_ipv4(ip):
            dns_list.append(ip)
        elif ip:
            warn(f"DNS '{ip}' tidak valid, dilewati.")
    return dns_list


def run(api=None):
    os_name = _get_os()
    os_label = "macOS" if os_name == "mac" else "Windows" if os_name == "windows" else os_name
    section(f"Pengaturan Jaringan Lokal ({os_label}) [30]")
    info("Ubah IP, Subnet, Gateway, DNS, dan mode DHCP ↔ Static langsung di perangkat ini.")

    while True:
        try:
            adapters = list_adapters()
        except Exception as exc:
            err(f"Gagal membaca adapter jaringan: {exc}")
            return

        _print_adapters(adapters)

        print(clr("  Pilih aksi:", C.BOLD))
        print(f"  {clr('[1]', C.CYAN)} Ganti ke DHCP (IP & DNS Otomatis)")
        print(f"  {clr('[2]', C.CYAN)} Ganti ke Static IP (Manual: IP, Subnet, Gateway, DNS)")
        print(f"  {clr('[3]', C.CYAN)} Preset Cepat Static IP MikroTik (10.10.10.x)")
        print(f"  {clr('[4]', C.CYAN)} Ganti DNS saja (1.1.1.1 / 8.8.8.8 / Otomatis)")
        print(f"  {clr('[5]', C.CYAN)} Refresh daftar adapter")
        print(f"  {clr('[0]', C.RED)} Kembali ke menu utama")

        choice = input(f"\n  {clr('Pilih [0-5]: ', C.YELLOW)}").strip()
        if choice == "0" or not choice:
            break

        if choice == "5":
            continue

        if choice not in ("1", "2", "3", "4"):
            warn("Pilihan tidak valid.")
            continue

        adapter = _pick_adapter(adapters)
        if not adapter:
            continue
        name = adapter["name"]

        if choice == "1":
            reset_dns = input(
                f"  {clr('Reset DNS ke otomatis (DHCP) juga? [Y/n]: ', C.YELLOW)}"
            ).strip().lower() in ("", "y")
            if input(
                f"  {clr(f'Ubah \"{name}\" ke DHCP sekarang? [y/N]: ', C.GREEN)}"
            ).strip().lower() != "y":
                info("Dibatalkan.")
                continue
            try:
                apply_dhcp(name, reset_dns=reset_dns)
                ok(f"Adapter '{name}' berhasil diubah ke DHCP!")
            except Exception as exc:
                err(f"Gagal mengubah ke DHCP: {exc}")

        elif choice == "2":
            print()
            info(f"Mengatur Static IP untuk adapter: {clr(name, C.CYAN)}")
            ip = _prompt_ipv4("IP Address", default="")
            if not ip:
                continue
            subnet = _prompt_ipv4("Subnet Mask", default="255.255.255.0") or "255.255.255.0"
            gateway = _prompt_ipv4("Gateway / Router", default="10.10.10.1") or "10.10.10.1"
            dns_list = _prompt_dns_list(default="1.1.1.1,8.8.8.8")
            print()
            info(f"Ringkasan: IP={ip} | Mask={subnet} | GW={gateway} | DNS={', '.join(dns_list) or 'Auto'}")
            if input(f"  {clr('Terapkan konfigurasi Static ini? [y/N]: ', C.GREEN)}").strip().lower() != "y":
                info("Dibatalkan.")
                continue
            try:
                apply_static(name, ip, subnet, gateway, dns_list)
                ok(f"Adapter '{name}' berhasil diubah ke Static IP ({ip})!")
            except Exception as exc:
                err(f"Gagal mengatur Static IP: {exc}")

        elif choice == "3":
            print()
            info(f"Preset LAN MikroTik (10.10.10.x / Gateway 10.10.10.1) untuk: {clr(name, C.CYAN)}")
            host_num = input(
                f"  Masukkan angka belakang IP (misal 50 → 10.10.10.50): "
            ).strip()
            if not host_num.isdigit() or not (2 <= int(host_num) <= 254):
                warn("Masukkan angka antara 2 sampai 254 (1 dipakai router).")
                continue
            ip = f"10.10.10.{int(host_num)}"
            subnet = "255.255.255.0"
            gateway = "10.10.10.1"
            dns_list = ["1.1.1.1", "8.8.8.8"]
            info(f"Akan diatur: IP={ip} | Mask={subnet} | GW={gateway} | DNS=1.1.1.1, 8.8.8.8")
            if input(f"  {clr('Terapkan sekarang? [y/N]: ', C.GREEN)}").strip().lower() != "y":
                info("Dibatalkan.")
                continue
            try:
                apply_static(name, ip, subnet, gateway, dns_list)
                ok(f"Adapter '{name}' berhasil diubah ke {ip}!")
            except Exception as exc:
                err(f"Gagal menerapkan preset: {exc}")

        elif choice == "4":
            print()
            info(f"DNS saat ini pada '{name}': {clr(adapter['dns'], C.CYAN)}")
            print("  Preset: [1] Cloudflare (1.1.1.1, 1.0.0.1)  [2] Google (8.8.8.8, 8.8.4.4)")
            print("          [3] Mix (1.1.1.1, 8.8.8.8)         [4] Otomatis (DHCP)")
            print("          [5] Ketik manual")
            d_ch = input(f"  {clr('Pilih [1-5]: ', C.YELLOW)}").strip()
            if d_ch == "1":
                dns_list = ["1.1.1.1", "1.0.0.1"]
            elif d_ch == "2":
                dns_list = ["8.8.8.8", "8.8.4.4"]
            elif d_ch == "3":
                dns_list = ["1.1.1.1", "8.8.8.8"]
            elif d_ch == "4":
                dns_list = []
            elif d_ch == "5":
                dns_list = _prompt_dns_list(default="")
            else:
                warn("Pilihan tidak valid.")
                continue
            try:
                apply_dns(name, dns_list)
                label_dns = ", ".join(dns_list) if dns_list else "Otomatis (DHCP)"
                ok(f"DNS pada '{name}' berhasil diubah → {label_dns}")
            except Exception as exc:
                err(f"Gagal mengubah DNS: {exc}")
