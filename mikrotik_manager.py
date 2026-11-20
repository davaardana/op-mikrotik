#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════╗
║          MikroTik Auto-Deploy & Manager v4.0                ║
║          by Antigravity | untuk jaringan ring.net.id         ║
╠══════════════════════════════════════════════════════════════╣
║  NEW v4.0:                                                   ║
║  • Auto-reconnect & retry jika koneksi terputus             ║
║  • Deploy per-bagian (.rsc) dengan retry bagian yang gagal  ║
║  • Session manager (simpan kredensial, reconnect otomatis)  ║
║  • Health watchdog: deteksi internet mati & notifikasi      ║
║  • Speed test langsung dari MikroTik (via /tool bandwidth)  ║
║  • Export report perangkat ke CSV                           ║
║  • Tambah/hapus static DHCP lease langsung dari menu        ║
╚══════════════════════════════════════════════════════════════╝

Topologi:
  Internet → GM220-S XPON (192.168.1.1)
           → MikroTik ether1 (192.168.1.x/WAN)
           → MikroTik bridge-lan (192.168.88.1/LAN)
           → Perangkat rumah (192.168.88.10–200)
"""

import socket
import hashlib
import struct
import time
import os
import sys
import csv
import json
import threading
import datetime
import subprocess
import binascii
import re
from typing import Optional, List, Dict, Tuple, Any

# ══════════════════════════════════════════════
#  KONFIGURASI DEFAULT
# ══════════════════════════════════════════════
DEFAULT_HOST    = "192.168.88.1"
DEFAULT_PORT    = 8728
DEFAULT_USER    = "admin"
DEFAULT_PASS    = ""
MAX_RETRY       = 3          # Maks percobaan ulang per perintah
RETRY_DELAY     = 2.0        # Detik antar retry
SESSION_FILE    = os.path.join(os.path.dirname(__file__), ".mt_session.json")
BACKUP_DIR      = os.path.join(os.path.dirname(__file__), "backups")


# ══════════════════════════════════════════════
#  WARNA TERMINAL (ANSI)
# ══════════════════════════════════════════════
class C:
    RESET  = "\033[0m"
    BOLD   = "\033[1m"
    DIM    = "\033[2m"
    RED    = "\033[91m"
    GREEN  = "\033[92m"
    YELLOW = "\033[93m"
    BLUE   = "\033[94m"
    PURPLE = "\033[95m"
    CYAN   = "\033[96m"
    WHITE  = "\033[97m"

def clr(text, color):   return f"{color}{text}{C.RESET}"
def ok(msg):            print(f"  {clr('✓', C.GREEN)}  {msg}")
def warn(msg):          print(f"  {clr('⚠', C.YELLOW)}  {msg}")
def err(msg):           print(f"  {clr('✗', C.RED)}  {msg}")
def info(msg):          print(f"  {clr('ℹ', C.BLUE)}  {msg}")
def retry_msg(n, mx):   print(f"  {clr(f'↻  Retry {n}/{mx}...', C.YELLOW)}")

def header(title: str):
    w = 62
    print()
    print(clr("╔" + "═" * w + "╗", C.CYAN))
    pad = (w - len(title)) // 2
    print(clr("║" + " " * pad + title + " " * (w - pad - len(title)) + "║", C.CYAN))
    print(clr("╚" + "═" * w + "╝", C.CYAN))

def section(title: str):
    print(f"\n{clr('▶', C.GREEN)} {clr(title, C.BOLD + C.WHITE)}")
    print(clr("─" * 60, C.DIM))

def spinner(msg: str, done_event: threading.Event):
    """Spinner animasi saat menunggu."""
    frames = ["⠋","⠙","⠹","⠸","⠼","⠴","⠦","⠧","⠇","⠏"]
    i = 0
    while not done_event.is_set():
        print(f"\r  {clr(frames[i % len(frames)], C.CYAN)}  {msg}   ", end="", flush=True)
        time.sleep(0.1)
        i += 1
    print(f"\r  {clr('✓', C.GREEN)}  {msg}   ")


# ══════════════════════════════════════════════
#  SESSION MANAGER (simpan & load kredensial)
# ══════════════════════════════════════════════
class SessionManager:
    """Simpan sesi terakhir agar tidak perlu input ulang setiap kali."""

    @staticmethod
    def save(host: str, user: str, password: str):
        try:
            data = {"host": host, "user": user, "pass": password,
                    "saved_at": datetime.datetime.now().isoformat()}
            with open(SESSION_FILE, "w") as f:
                json.dump(data, f)
        except Exception:
            pass  # Tidak fatal jika gagal

    @staticmethod
    def load() -> Optional[Dict]:
        try:
            if os.path.exists(SESSION_FILE):
                with open(SESSION_FILE) as f:
                    return json.load(f)
        except Exception:
            pass
        return None

    @staticmethod
    def clear():
        try:
            if os.path.exists(SESSION_FILE):
                os.remove(SESSION_FILE)
        except Exception:
            pass


# ══════════════════════════════════════════════
#  MIKROTIK API CLIENT (dengan auto-reconnect)
# ══════════════════════════════════════════════
class MikroTikAPI:
    """
    MikroTik API client dengan:
    - Login RouterOS v6 (MD5) dan v7 (plain)
    - Auto-reconnect jika koneksi terputus
    - Retry otomatis per perintah (MAX_RETRY kali)
    """

    def __init__(self, host: str, port: int = DEFAULT_PORT, timeout: int = 15):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.sock: Optional[socket.socket] = None
        self.connected = False
        self.ros_version = "unknown"
        self._username = ""
        self._password = ""

    # ── Koneksi & Login ──────────────────────────────────────

    def connect(self, username: str, password: str) -> bool:
        self._username = username
        self._password = password
        return self._do_connect()

    def _do_connect(self) -> bool:
        """Lakukan koneksi dan login (dipanggil juga oleh reconnect)."""
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(self.timeout)
            self.sock.connect((self.host, self.port))

            if self._login_v6(self._username, self._password):
                self.connected = True
                return True

            # Fallback ke v7
            self.sock.close()
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(self.timeout)
            self.sock.connect((self.host, self.port))
            if self._login_v7(self._username, self._password):
                self.connected = True
                return True

            return False

        except socket.timeout:
            err(f"Timeout saat koneksi ke {self.host}:{self.port}")
            return False
        except ConnectionRefusedError:
            err("Koneksi ditolak. Pastikan API service aktif di MikroTik.")
            info("Aktifkan via Winbox: IP → Services → api → centang Enable")
            return False
        except Exception as e:
            err(f"Gagal koneksi: {e}")
            return False

    def reconnect(self, max_attempts: int = MAX_RETRY) -> bool:
        """Coba sambung ulang jika koneksi terputus."""
        self.connected = False
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass

        for attempt in range(1, max_attempts + 1):
            warn(f"Reconnecting ke {self.host} (percobaan {attempt}/{max_attempts})...")
            time.sleep(RETRY_DELAY)
            if self._do_connect():
                ok("Reconnect berhasil!")
                return True

        err("Gagal reconnect setelah semua percobaan.")
        return False

    def disconnect(self):
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
        self.connected = False

    def _login_v6(self, username: str, password: str) -> bool:
        try:
            self._write_sentence(["/login"])
            response = self._read_sentence()
            challenge = None
            for word in response:
                if word.startswith("=ret="):
                    challenge = word[5:]
                    break
            if not challenge:
                return False
            md5 = hashlib.md5()
            md5.update(b"\x00")
            md5.update(password.encode("utf-8"))
            md5.update(binascii.unhexlify(challenge))
            hashed = "00" + md5.hexdigest()
            self._write_sentence(["/login", f"=name={username}", f"=response={hashed}"])
            response = self._read_sentence()
            if response and response[0] == "!done":
                self.ros_version = "v6"
                return True
            return False
        except Exception:
            return False

    def _login_v7(self, username: str, password: str) -> bool:
        try:
            self._write_sentence(["/login", f"=name={username}", f"=password={password}"])
            response = self._read_sentence()
            if response and response[0] == "!done":
                self.ros_version = "v7"
                return True
            return False
        except Exception:
            return False

    # ── Encode / Decode ──────────────────────────────────────

    def _encode_length(self, length: int) -> bytes:
        if length < 0x80:
            return struct.pack("!B", length)
        elif length < 0x4000:
            return struct.pack("!H", length | 0x8000)
        elif length < 0x200000:
            return struct.pack("!I", length | 0xC00000)[1:]
        elif length < 0x10000000:
            return struct.pack("!I", length | 0xE0000000)
        else:
            return b"\xF0" + struct.pack("!I", length)

    def _decode_length(self) -> int:
        b = self.sock.recv(1)
        if not b:
            raise ConnectionError("Koneksi terputus")
        b0 = b[0]
        if b0 & 0x80 == 0:
            return b0
        elif b0 & 0xC0 == 0x80:
            return ((b0 & 0x3F) << 8) | self.sock.recv(1)[0]
        elif b0 & 0xE0 == 0xC0:
            b1, b2 = self.sock.recv(2)
            return ((b0 & 0x1F) << 16) | (b1 << 8) | b2
        elif b0 & 0xF0 == 0xE0:
            b1, b2, b3 = self.sock.recv(3)
            return ((b0 & 0x0F) << 24) | (b1 << 16) | (b2 << 8) | b3
        else:
            return struct.unpack("!I", self.sock.recv(4))[0]

    def _write_sentence(self, words: List[str]):
        for word in words:
            encoded = word.encode("utf-8")
            self.sock.send(self._encode_length(len(encoded)) + encoded)
        self.sock.send(b"\x00")

    def _read_word(self) -> Optional[str]:
        length = self._decode_length()
        if length == 0:
            return None
        data = b""
        while len(data) < length:
            chunk = self.sock.recv(length - len(data))
            if not chunk:
                raise ConnectionError("Koneksi terputus saat membaca data")
            data += chunk
        return data.decode("utf-8", errors="replace")

    def _read_sentence(self) -> List[str]:
        sentence = []
        while True:
            word = self._read_word()
            if word is None:
                break
            sentence.append(word)
        return sentence

    # ── Eksekusi Perintah (dengan retry) ─────────────────────

    def talk(self, command: List[str], retry: int = MAX_RETRY) -> List[Dict[str, str]]:
        """
        Kirim perintah API. Jika koneksi terputus, otomatis
        reconnect dan coba lagi sebanyak `retry` kali.
        """
        last_exc = None
        for attempt in range(1, retry + 1):
            try:
                if not self.connected:
                    if not self.reconnect():
                        raise RuntimeError("Tidak bisa reconnect ke MikroTik")

                self._write_sentence(command)
                results = []
                current = {}

                while True:
                    sentence = self._read_sentence()
                    if not sentence:
                        continue
                    tag = sentence[0]

                    if tag == "!done":
                        if current:
                            results.append(current)
                        return results

                    elif tag == "!re":
                        if current:
                            results.append(current)
                        current = {}
                        for word in sentence[1:]:
                            if "=" in word[1:]:
                                key, _, val = word[1:].partition("=")
                                current[key] = val

                    elif tag == "!trap":
                        for word in sentence[1:]:
                            if word.startswith("=message="):
                                raise RuntimeError(f"MikroTik error: {word[9:]}")

                    elif tag == "!fatal":
                        self.connected = False
                        raise ConnectionError("Fatal error — koneksi diputus router")

            except (ConnectionError, OSError, BrokenPipeError) as e:
                last_exc = e
                self.connected = False
                if attempt < retry:
                    retry_msg(attempt, retry)
                    time.sleep(RETRY_DELAY)
                else:
                    raise RuntimeError(
                        f"Gagal setelah {retry} percobaan: {e}"
                    ) from e
            except RuntimeError:
                raise  # MikroTik error langsung lempar, jangan retry

        raise RuntimeError(f"talk() gagal: {last_exc}")

    def cmd(self, path: str, **kwargs) -> List[Dict]:
        sentence = [path]
        for k, v in kwargs.items():
            sentence.append(f"={k.replace('_', '-')}={v}")
        return self.talk(sentence)

    def cmd_once(self, path: str, **kwargs) -> List[Dict]:
        """Versi cmd tanpa retry (untuk perintah destructive)."""
        return self.talk([path] + [f"={k.replace('_','-')}={v}" for k, v in kwargs.items()], retry=1)

    def is_alive(self) -> bool:
        """Cek apakah koneksi masih hidup dengan ping ringan."""
        try:
            self.cmd("/system/resource/print")
            return True
        except Exception:
            return False


# ══════════════════════════════════════════════
#  MODUL 1: INFORMASI SISTEM
# ══════════════════════════════════════════════
def module_system_info(api: MikroTikAPI):
    section("Informasi Sistem MikroTik")
    try:
        done = threading.Event()
        t = threading.Thread(target=spinner, args=("Mengambil data sistem...", done))
        t.start()
        res   = api.cmd("/system/resource/print")
        addrs = api.cmd("/ip/address/print")
        routes = api.cmd("/ip/route/print")
        done.set(); t.join()

        if res:
            r = res[0]
            mem_free  = int(r.get("free-memory",  0))
            mem_total = int(r.get("total-memory", 1))
            mem_pct   = (1 - mem_free / mem_total) * 100
            mem_color = C.GREEN if mem_pct < 70 else C.YELLOW if mem_pct < 90 else C.RED

            cpu_load  = int(r.get("cpu-load", 0))
            cpu_color = C.GREEN if cpu_load < 50 else C.YELLOW if cpu_load < 85 else C.RED

            print(f"\n  {'RouterOS Version':<22}: {clr(r.get('version','?'), C.GREEN)}")
            print(f"  {'Board Name':<22}: {clr(r.get('board-name','?'), C.PURPLE)}")
            print(f"  {'Architecture':<22}: {clr(r.get('architecture-name','?'), C.PURPLE)}")
            print(f"  {'Uptime':<22}: {clr(r.get('uptime','?'), C.GREEN)}")
            print(f"  {'CPU Load':<22}: {clr(str(cpu_load) + '%', cpu_color)}")
            print(f"  {'Memory Used':<22}: {clr(f'{mem_pct:.1f}%', mem_color)}")
            free_hdd = int(r.get("free-hdd-space", 0))
            print(f"  {'Free Storage':<22}: {clr(f'{free_hdd // 1024} KB', C.BLUE)}")

        if addrs:
            print(f"\n  {clr('IP Addresses:', C.BOLD)}")
            for a in addrs:
                dyn = clr(" [DHCP]", C.DIM) if a.get("dynamic") == "true" else ""
                print(f"    {clr(a.get('interface','?'), C.CYAN):<30} "
                      f"{clr(a.get('address','?'), C.WHITE)}{dyn}")

        gw_routes = [r for r in routes if r.get("dst-address") == "0.0.0.0/0"]
        if gw_routes:
            gw = gw_routes[0].get("gateway", "?")
            dist = gw_routes[0].get("distance", "?")
            ok(f"Default gateway: {clr(gw, C.GREEN)}  (distance={dist})")

    except Exception as e:
        err(f"Gagal ambil info sistem: {e}")


# ══════════════════════════════════════════════
#  MODUL 2: DAFTAR PERANGKAT TERHUBUNG
# ══════════════════════════════════════════════
def module_device_list(api: MikroTikAPI):
    section("Perangkat Terhubung (DHCP Leases)")
    try:
        done = threading.Event()
        t = threading.Thread(target=spinner, args=("Mengambil daftar perangkat...", done))
        t.start()
        leases = api.cmd("/ip/dhcp-server/lease/print")
        done.set(); t.join()

        if not leases:
            warn("Tidak ada perangkat di DHCP lease")
            return

        print(f"\n  {'No':<4} {'IP Address':<18} {'MAC Address':<20} {'Hostname':<24} {'Status':<12} {'Expires'}")
        print(clr("  " + "─" * 86, C.DIM))

        for i, d in enumerate(leases, 1):
            ip       = d.get("address", "?")
            mac      = d.get("mac-address", "?")
            hostname = d.get("host-name", d.get("comment", "Unknown"))[:22]
            status   = d.get("status", "?")
            expires  = d.get("expires-after", "─")
            blocked  = d.get("blocked", "false") == "true"

            status_color = C.GREEN if status == "bound" else C.YELLOW
            block_tag = clr(" 🚫", C.RED) if blocked else ""
            print(f"  {str(i):<4} {clr(ip, C.CYAN):<27} {mac:<20} {hostname:<24} "
                  f"{clr(status, status_color):<21} {clr(expires, C.DIM)}{block_tag}")

        ok(f"Total: {len(leases)} perangkat")

        # Tawarkan export ke CSV
        exp = input(f"\n  {clr('Export ke CSV? [y/N]: ', C.DIM)}").strip()
        if exp.lower() == 'y':
            _export_devices_csv(leases)

    except Exception as e:
        err(f"Gagal ambil data DHCP: {e}")


def _export_devices_csv(leases: List[Dict]):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    fname = os.path.join(BACKUP_DIR,
        f"devices_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
    with open(fname, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["No", "IP", "MAC", "Hostname", "Status", "Expires", "Blocked"])
        for i, d in enumerate(leases, 1):
            w.writerow([
                i,
                d.get("address","?"),
                d.get("mac-address","?"),
                d.get("host-name", d.get("comment","Unknown")),
                d.get("status","?"),
                d.get("expires-after","─"),
                d.get("blocked","false"),
            ])
    ok(f"Disimpan: {clr(fname, C.GREEN)}")


# ══════════════════════════════════════════════
#  MODUL 3: MONITOR BANDWIDTH REAL-TIME
# ══════════════════════════════════════════════
def module_bandwidth_monitor(api: MikroTikAPI):
    section("Monitor Bandwidth Real-Time")
    info("Tekan Ctrl+C untuk berhenti")
    time.sleep(0.8)

    def get_traffic() -> Dict:
        try:
            ifaces = api.cmd("/interface/print")
            return {
                i.get("name", ""): {
                    "rx": int(i.get("rx-byte", 0)),
                    "tx": int(i.get("tx-byte", 0)),
                    "running": i.get("running", "false"),
                }
                for i in ifaces
            }
        except Exception:
            return {}

    def fmt_speed(bps: float) -> str:
        if bps >= 1_000_000:  return f"{bps/1_000_000:.2f} Mbps"
        if bps >= 1_000:      return f"{bps/1_000:.1f} Kbps"
        return f"{bps:.0f} bps"

    prev = get_traffic()
    stall_count = 0

    try:
        while True:
            time.sleep(2)
            curr = get_traffic()
            if not curr:
                stall_count += 1
                if stall_count >= 3:
                    warn("Koneksi tidak stabil, mencoba reconnect...")
                    if api.reconnect():
                        stall_count = 0
                    else:
                        err("Reconnect gagal, monitor dihentikan")
                        return
                continue
            stall_count = 0

            os.system("clear")
            header("MONITOR BANDWIDTH REAL-TIME")
            ts = datetime.datetime.now().strftime("%H:%M:%S")
            print(f"  {clr('Waktu: ' + ts, C.DIM)}  "
                  f"{clr('(refresh tiap 2 detik — Ctrl+C untuk berhenti)', C.DIM)}")
            print()
            print(f"  {'Interface':<18} {'↓ Download':>14} {'↑ Upload':>14}  {'Status'}")
            print(clr("  " + "─" * 58, C.DIM))

            for name, cur in curr.items():
                if name not in prev:
                    continue
                prv = prev[name]
                rx  = max(0, (cur["rx"] - prv["rx"]) * 8 / 2)
                tx  = max(0, (cur["tx"] - prv["tx"]) * 8 / 2)
                running = cur["running"] == "true"
                name_c  = C.YELLOW if "ether1" in name else C.CYAN
                st_txt  = clr("● UP", C.GREEN) if running else clr("● DOWN", C.RED)
                dl = fmt_speed(rx) if running else "─"
                ul = fmt_speed(tx) if running else "─"
                dl_c = C.GREEN if rx < 5e6 else C.YELLOW if rx < 15e6 else C.RED
                ul_c = C.GREEN if tx < 2e6 else C.YELLOW if tx < 4e6 else C.RED
                print(f"  {clr(name, name_c):<27} {clr(dl, dl_c):>23} "
                      f"{clr(ul, ul_c):>23}  {st_txt}")
            prev = curr

    except KeyboardInterrupt:
        print()
        info("Monitor dihentikan")


# ══════════════════════════════════════════════
#  MODUL 4: BLOKIR / BUKA PERANGKAT
# ══════════════════════════════════════════════
def module_block_device(api: MikroTikAPI):
    section("Blokir / Buka Blokir Perangkat")
    try:
        leases = api.cmd("/ip/dhcp-server/lease/print")
        if not leases:
            warn("Tidak ada perangkat di DHCP lease")
            return

        print(f"\n  {'No':<4} {'IP':<18} {'MAC':<20} {'Hostname':<22} {'Blocked?'}")
        print(clr("  " + "─" * 72, C.DIM))
        for i, d in enumerate(leases, 1):
            blocked = d.get("blocked", "false") == "true"
            b_txt   = clr("🚫 YA", C.RED) if blocked else clr("✓ Tidak", C.GREEN)
            print(f"  {str(i):<4} {clr(d.get('address','?'), C.CYAN):<27} "
                  f"{d.get('mac-address','?'):<20} "
                  f"{d.get('host-name','Unknown'):<22} {b_txt}")

        print()
        choice = input(f"  {clr('Nomor perangkat (Enter = batal): ', C.YELLOW)}").strip()
        if not choice:
            return

        try:
            idx = int(choice) - 1
            assert 0 <= idx < len(leases)
        except (ValueError, AssertionError):
            err("Nomor tidak valid")
            return

        device   = leases[idx]
        mac      = device.get("mac-address", "")
        hostname = device.get("host-name", mac)
        blocked  = device.get("blocked", "false") == "true"
        did      = device.get(".id", "")

        if blocked:
            if input(f"  {clr(f'Buka blokir {hostname}? [y/N]: ', C.YELLOW)}").lower() == "y":
                api.cmd("/ip/dhcp-server/lease/set", **{"numbers": did, "blocked": "no"})
                ok(f"{hostname} dibuka blokirnya ✅")
        else:
            if input(f"  {clr(f'Blokir {hostname}? [y/N]: ', C.RED)}").lower() == "y":
                api.cmd("/ip/dhcp-server/lease/set", **{"numbers": did, "blocked": "yes"})
                warn(f"{hostname} diblokir 🚫")

    except Exception as e:
        err(f"Gagal: {e}")


# ══════════════════════════════════════════════
#  MODUL 5: STATIC DHCP LEASE (tambah/hapus)
# ══════════════════════════════════════════════
def module_static_lease(api: MikroTikAPI):
    section("Kelola Static DHCP Lease")

    SUB = [
        ("1", "Lihat semua static lease"),
        ("2", "Tambah static lease (IP tetap untuk perangkat)"),
        ("3", "Hapus static lease"),
        ("0", "Kembali"),
    ]

    while True:
        print()
        for key, label in SUB:
            print(f"  {clr(f'[{key}]', C.CYAN)} {label}")
        ch = input(f"\n  {clr('Pilih: ', C.YELLOW)}").strip()

        if ch == "0":
            break

        elif ch == "1":
            leases = api.cmd("/ip/dhcp-server/lease/print")
            static = [l for l in leases if l.get("dynamic", "true") == "false"]
            if not static:
                warn("Tidak ada static lease")
                continue
            print(f"\n  {'No':<4} {'IP':<18} {'MAC':<20} {'Comment'}")
            print(clr("  " + "─" * 60, C.DIM))
            for i, l in enumerate(static, 1):
                print(f"  {i:<4} {clr(l.get('address','?'), C.CYAN):<27} "
                      f"{l.get('mac-address','?'):<20} {l.get('comment','')}")

        elif ch == "2":
            mac  = input(f"  {clr('MAC Address (XX:XX:XX:XX:XX:XX): ', C.YELLOW)}").strip()
            ip   = input(f"  {clr('IP Address yg diinginkan (192.168.88.x): ', C.YELLOW)}").strip()
            name = input(f"  {clr('Nama/Komentar perangkat: ', C.YELLOW)}").strip()
            if not re.match(r"([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", mac):
                err("Format MAC tidak valid")
                continue
            try:
                api.cmd("/ip/dhcp-server/lease/add",
                        **{"address": ip, "mac-address": mac,
                           "server": "dhcp-server-lan", "comment": name})
                ok(f"Static lease ditambahkan: {ip} → {mac} ({name})")
            except Exception as e:
                err(f"Gagal: {e}")

        elif ch == "3":
            leases = api.cmd("/ip/dhcp-server/lease/print")
            static = [l for l in leases if l.get("dynamic", "true") == "false"]
            if not static:
                warn("Tidak ada static lease")
                continue
            for i, l in enumerate(static, 1):
                print(f"  [{i}] {l.get('address','?')} — {l.get('mac-address','?')} — {l.get('comment','')}")
            ch2 = input(f"  {clr('Nomor yang ingin dihapus: ', C.RED)}").strip()
            try:
                idx = int(ch2) - 1
                assert 0 <= idx < len(static)
                did = static[idx].get(".id", "")
                api.cmd("/ip/dhcp-server/lease/remove", **{"numbers": did})
                ok("Static lease dihapus")
            except (ValueError, AssertionError):
                err("Nomor tidak valid")
            except Exception as e:
                err(f"Gagal hapus: {e}")


# ══════════════════════════════════════════════
#  MODUL 6: DEPLOY SCRIPT .RSC (per bagian + retry)
# ══════════════════════════════════════════════
def module_deploy_config(api: MikroTikAPI):
    section("Deploy Konfigurasi ke MikroTik")

    rsc_path = os.path.join(os.path.dirname(__file__), "mikrotik_config.rsc")
    if not os.path.exists(rsc_path):
        err(f"File tidak ditemukan: {rsc_path}")
        return

    with open(rsc_path, "r", encoding="utf-8") as f:
        content = f.read()

    # ── Pecah file per BAGIAN ───────────────────────────────
    # Setiap bagian dimulai dengan "# BAGIAN X:"
    sections_raw = re.split(r"(?=# ═+\n# BAGIAN \d+:)", content)
    sections = []
    for s in sections_raw:
        m = re.search(r"# BAGIAN (\d+): (.+)", s)
        if m:
            sections.append({
                "num":   int(m.group(1)),
                "title": m.group(2).strip(),
                "code":  s.strip(),
            })

    if not sections:
        # Tidak ada penanda bagian → deploy sekaligus
        sections = [{"num": 1, "title": "Full Config", "code": content.strip()}]

    print(f"  File   : {clr(rsc_path, C.CYAN)}")
    print(f"  Ukuran : {clr(str(len(content)) + ' bytes', C.WHITE)}")
    print(f"  Bagian : {clr(str(len(sections)) + ' bagian terdeteksi', C.GREEN)}")

    warn("PERHATIAN: Ini akan menimpa konfigurasi yang ada!")
    if input(f"  {clr('Lanjutkan deploy? [y/N]: ', C.RED)}").lower() != "y":
        info("Deploy dibatalkan")
        return

    os.makedirs(BACKUP_DIR, exist_ok=True)
    hasil = []  # (num, title, status, error_msg)

    for sec in sections:
        num   = sec["num"]
        title = sec["title"]
        code  = sec["code"]
        script_name = f"deploy_bag_{num}"

        # Bersihkan script lama
        try:
            existing = api.cmd("/system/script/print", **{"?name": script_name})
            if existing:
                api.cmd("/system/script/remove",
                        **{"numbers": existing[0].get(".id", "")})
        except Exception:
            pass

        # Upload & jalankan dengan retry
        success = False
        last_error = ""
        for attempt in range(1, MAX_RETRY + 1):
            try:
                api.cmd("/system/script/add",
                        name=script_name,
                        policy="read,write,policy,test",
                        source=code)
                api.cmd("/system/script/run", **{"number": script_name})
                # Bersihkan setelah berhasil
                try:
                    r = api.cmd("/system/script/print", **{"?name": script_name})
                    if r:
                        api.cmd("/system/script/remove",
                                **{"numbers": r[0].get(".id", "")})
                except Exception:
                    pass
                ok(f"Bagian {num}: {title}")
                success = True
                break

            except Exception as e:
                last_error = str(e)
                if attempt < MAX_RETRY:
                    warn(f"Bagian {num} gagal (percobaan {attempt}/{MAX_RETRY}): {e}")
                    # Tanya user: retry atau skip
                    act = input(
                        f"  {clr(f'[r]etry / [s]kip bagian {num} / [a]bort semua? ', C.YELLOW)}"
                    ).strip().lower()
                    if act == "a":
                        err("Deploy dibatalkan oleh user")
                        _print_deploy_summary(hasil)
                        return
                    elif act == "s":
                        break
                    # else: retry (loop lanjut)
                else:
                    err(f"Bagian {num} GAGAL setelah {MAX_RETRY}x: {e}")

        hasil.append((num, title, success, last_error))
        time.sleep(0.3)

    _print_deploy_summary(hasil)


def _print_deploy_summary(hasil: List[Tuple]):
    print()
    print(clr("  ── Ringkasan Deploy ──────────────────────────────", C.BOLD))
    berhasil = sum(1 for _, _, ok_, _ in hasil if ok_)
    gagal    = len(hasil) - berhasil

    for num, title, ok_, errmsg in hasil:
        status = clr("✓ OK", C.GREEN) if ok_ else clr("✗ GAGAL", C.RED)
        print(f"  Bagian {num:<3} {title:<35} {status}")
        if not ok_ and errmsg:
            print(f"           {clr(errmsg[:60], C.DIM)}")

    print()
    ok(f"Berhasil: {berhasil}/{len(hasil)} bagian")
    if gagal:
        warn(f"Gagal   : {gagal} bagian — periksa log di MikroTik")


# ══════════════════════════════════════════════
#  MODUL 7: BACKUP KONFIGURASI
# ══════════════════════════════════════════════
def module_backup(api: MikroTikAPI):
    section("Backup Konfigurasi MikroTik")
    os.makedirs(BACKUP_DIR, exist_ok=True)

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"backup_{ts}"
    print(f"  Nama backup  : {clr(backup_name, C.CYAN)}")
    print(f"  Disimpan di  : {clr(BACKUP_DIR, C.CYAN)}")

    if input(f"  {clr('Buat backup sekarang? [y/N]: ', C.YELLOW)}").lower() != "y":
        return

    try:
        done = threading.Event()
        t = threading.Thread(target=spinner, args=("Membuat backup...", done))
        t.start()
        api.cmd("/system/backup/save", name=backup_name)
        time.sleep(2)
        done.set(); t.join()
        ok(f"Backup binary: {clr(backup_name + '.backup', C.GREEN)} (di MikroTik storage)")

    except Exception as e:
        err(f"Gagal backup binary: {e}")

    # Export RSC
    try:
        done = threading.Event()
        t = threading.Thread(target=spinner, args=("Export konfigurasi (.rsc)...", done))
        t.start()
        raw = api.talk(["/export"])
        done.set(); t.join()

        # /export mengembalikan teks mentah dalam '!re' words
        lines = []
        for entry in raw:
            for v in entry.values():
                lines.append(v)

        export_path = os.path.join(BACKUP_DIR, f"{backup_name}.rsc")
        with open(export_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        ok(f"Export RSC: {clr(export_path, C.GREEN)}")

    except Exception as e:
        warn(f"Export RSC gagal (tidak fatal): {e}")


# ══════════════════════════════════════════════
#  MODUL 8: PING TEST DARI MIKROTIK
# ══════════════════════════════════════════════
def module_ping_test(api: MikroTikAPI):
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
                last     = result[-1]
                avg_rtt  = last.get("avg-rtt", "?")
                min_rtt  = last.get("min-rtt", "?")
                loss     = last.get("packet-loss", "?")

                rtt_num  = float(str(avg_rtt).replace("ms","").strip()) \
                           if "ms" in str(avg_rtt) else 999
                rtt_c    = C.GREEN if rtt_num < 20 else C.YELLOW if rtt_num < 60 else C.RED
                loss_c   = C.GREEN if str(loss) == "0" else C.RED

                print(f"  {name:<20} {clr(ip, C.CYAN):<27} "
                      f"{clr(str(avg_rtt), rtt_c):<23} "
                      f"{clr(str(min_rtt), C.DIM):<21} "
                      f"{clr(str(loss) + '%', loss_c)}")
            else:
                print(f"  {name:<20} {ip:<18} {clr('No response', C.RED)}")
        except Exception as e:
            print(f"  {name:<20} {ip:<18} {clr(f'Error: {e}', C.RED)}")


# ══════════════════════════════════════════════
#  MODUL 9: HEALTH WATCHDOG
# ══════════════════════════════════════════════
def module_watchdog(api: MikroTikAPI):
    section("Health Watchdog (monitor internet otomatis)")
    info("Watchdog akan cek internet tiap 30 detik.")
    info("Tekan Ctrl+C untuk berhenti.")

    CHECK_HOST = "1.1.1.1"
    fail_count = 0
    MAX_FAIL   = 3

    print()
    try:
        while True:
            ts = datetime.datetime.now().strftime("%H:%M:%S")
            try:
                result = api.talk([
                    "/ping",
                    f"=address={CHECK_HOST}",
                    "=count=3",
                    "=interval=0.5",
                ])
                loss = "0"
                if result:
                    loss = result[-1].get("packet-loss", "0")

                if str(loss) == "0":
                    fail_count = 0
                    print(f"  {clr(ts, C.DIM)}  {clr('● Internet OK', C.GREEN)}", flush=True)
                else:
                    fail_count += 1
                    warn(f"[{ts}] Packet loss {loss}% ke {CHECK_HOST} (fail #{fail_count})")
                    if fail_count >= MAX_FAIL:
                        print()
                        err(f"Internet terputus {MAX_FAIL}x berturut-turut!")
                        warn("Kemungkinan penyebab:")
                        info("  1. Modem GM220-S bermasalah (coba restart modem)")
                        info("  2. ISP ring.net.id gangguan")
                        info("  3. Kabel WAN MikroTik (ether1) lepas")
                        fail_count = 0

            except Exception as e:
                warn(f"[{ts}] Gagal cek: {e}")
                api.reconnect()

            time.sleep(30)

    except KeyboardInterrupt:
        print()
        info("Watchdog dihentikan")


# ══════════════════════════════════════════════
#  MODUL 10: LOG ROUTER
# ══════════════════════════════════════════════
def module_logs(api: MikroTikAPI):
    section("Log Router MikroTik")
    try:
        n = input(f"  {clr('Tampilkan berapa baris log terakhir? [50]: ', C.DIM)}").strip()
        n = int(n) if n.isdigit() else 50

        done = threading.Event()
        t = threading.Thread(target=spinner, args=("Mengambil log...", done))
        t.start()
        logs = api.cmd("/log/print")
        done.set(); t.join()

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

    except Exception as e:
        err(f"Gagal ambil log: {e}")


# ══════════════════════════════════════════════
#  MODUL 11: FIREWALL RULES
# ══════════════════════════════════════════════
def module_firewall(api: MikroTikAPI):
    section("Firewall Filter Rules")
    try:
        done = threading.Event()
        t = threading.Thread(target=spinner, args=("Mengambil firewall rules...", done))
        t.start()
        rules = api.cmd("/ip/firewall/filter/print")
        done.set(); t.join()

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

            ac = C.GREEN if action == "accept" else C.RED if action == "drop" else C.YELLOW
            row = (f"  {str(i):<4} {chain:<12} {proto:<10} "
                   f"{clr(action, ac):<19} {comment}")
            if disabled:
                row = clr(row + " [DISABLED]", C.DIM)
            print(row)

    except Exception as e:
        err(f"Gagal ambil firewall: {e}")


# ══════════════════════════════════════════════
#  MODUL 12: STATUS WAN & ISP DETAIL
# ══════════════════════════════════════════════
def module_wan_status(api: MikroTikAPI):
    section("Status WAN & ISP Detail")
    try:
        done = threading.Event()
        t = threading.Thread(target=spinner, args=("Mengambil info WAN...", done))
        t.start()

        # Ambil semua data sekaligus
        dhcp_clients = api.cmd("/ip/dhcp-client/print")
        addrs        = api.cmd("/ip/address/print")
        routes       = api.cmd("/ip/route/print")
        ifaces       = api.cmd("/interface/print")
        arp_table    = api.cmd("/ip/arp/print")
        dns_cfg      = api.cmd("/ip/dns/print")

        done.set(); t.join()

        # ── DHCP Client (WAN) ───────────────────────────────
        print(f"\n  {clr('═══ DHCP CLIENT (WAN) ═══', C.BOLD + C.YELLOW)}")
        wan_ip = "?"
        for dc in dhcp_clients:
            iface   = dc.get("interface", "?")
            status  = dc.get("status", "?")
            ip      = dc.get("address", "")
            expires = dc.get("expires-after", "?")
            gw      = dc.get("gateway", "?")
            dns1    = dc.get("primary-dns", "")
            dns2    = dc.get("secondary-dns", "")

            if ip:
                wan_ip = ip.split("/")[0]

            st_c = C.GREEN if status == "bound" else C.RED
            print(f"  {'Interface':<20}: {clr(iface, C.CYAN)}")
            print(f"  {'Status':<20}: {clr(status, st_c)}")
            print(f"  {'IP WAN (dari modem)':<20}: {clr(ip or '─', C.WHITE)}")
            print(f"  {'Gateway (modem)':<20}: {clr(gw, C.GREEN)}")
            print(f"  {'DNS dari ISP':<20}: {clr(dns1 + ('  ' + dns2 if dns2 else ''), C.DIM)}")
            print(f"  {'Lease expires':<20}: {clr(expires, C.DIM)}")

        # ── Interface Stats ─────────────────────────────────
        print(f"\n  {clr('═══ INTERFACE STATS ═══', C.BOLD + C.YELLOW)}")
        for iface in ifaces:
            name    = iface.get("name", "?")
            running = iface.get("running", "false") == "true"
            rx_b    = int(iface.get("rx-byte", 0))
            tx_b    = int(iface.get("tx-byte", 0))
            rx_err  = int(iface.get("rx-error", 0))
            tx_err  = int(iface.get("tx-error", 0))

            def fmt_bytes(b):
                if b >= 1_073_741_824: return f"{b/1_073_741_824:.2f} GB"
                if b >= 1_048_576:     return f"{b/1_048_576:.2f} MB"
                if b >= 1024:          return f"{b/1024:.1f} KB"
                return f"{b} B"

            st = clr("● UP  ", C.GREEN) if running else clr("● DOWN", C.RED)
            err_txt = clr(f"  err rx:{rx_err}/tx:{tx_err}", C.RED) \
                      if rx_err + tx_err > 0 else ""
            print(f"  {st} {clr(name, C.CYAN):<20} "
                  f"↓{fmt_bytes(rx_b):<12} ↑{fmt_bytes(tx_b):<12}{err_txt}")

        # ── ARP (perangkat di WAN side) ─────────────────────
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
            servers = d.get("servers", "?")
            cache   = d.get("cache-used", "?")
            print(f"\n  {clr('═══ DNS CONFIG ═══', C.BOLD + C.YELLOW)}")
            print(f"  {'Servers':<20}: {clr(servers, C.GREEN)}")
            print(f"  {'Cache used':<20}: {clr(cache, C.DIM)}")
            print(f"  {'Allow remote req':<20}: {clr(d.get('allow-remote-requests','?'), C.DIM)}")

        # ── Traceroute cepat ────────────────────────────────
        do_trace = input(
            f"\n  {clr('Jalankan traceroute ke 1.1.1.1 dari MikroTik? [y/N]: ', C.DIM)}"
        ).strip().lower()
        if do_trace == "y":
            info("Traceroute (maks 10 hop)...")
            try:
                hops = api.talk([
                    "/tool/traceroute",
                    "=address=1.1.1.1",
                    "=count=1",
                    "=max-hops=10",
                ])
                print(f"\n  {'Hop':<6} {'IP':<20} {'RTT'}")
                print(clr("  " + "─" * 36, C.DIM))
                seen = set()
                for h in hops:
                    hop_n = h.get("hop", "?")
                    hop_a = h.get("address", "?")
                    rtt   = h.get("rtt1", h.get("time", "?"))
                    key   = (hop_n, hop_a)
                    if key not in seen:
                        seen.add(key)
                        c = C.YELLOW if "192.168" in hop_a else C.WHITE
                        print(f"  {hop_n:<6} {clr(hop_a, c):<29} {rtt}")
            except Exception as e:
                warn(f"Traceroute gagal: {e}")

    except Exception as e:
        err(f"Gagal ambil WAN status: {e}")


# ══════════════════════════════════════════════
#  MODUL 13: GANTI DNS ROUTER
# ══════════════════════════════════════════════
def module_change_dns(api: MikroTikAPI):
    section("Ganti DNS Router")

    PRESETS = [
        ("1", "Cloudflare (tercepat)",     "1.1.1.1,1.0.0.1"),
        ("2", "Google DNS",                "8.8.8.8,8.8.4.4"),
        ("3", "Quad9 (aman + filter)",     "9.9.9.9,149.112.112.112"),
        ("4", "OpenDNS",                   "208.67.222.222,208.67.220.220"),
        ("5", "Cloudflare + Google mix",   "1.1.1.1,9.9.9.9,8.8.8.8"),
        ("6", "Custom (ketik sendiri)",    ""),
    ]

    # Tampilkan DNS sekarang
    try:
        cur = api.cmd("/ip/dns/print")
        if cur:
            info(f"DNS sekarang: {clr(cur[0].get('servers', '?'), C.CYAN)}")
    except Exception:
        pass

    print()
    for key, label, servers in PRESETS:
        servers_txt = clr(f"  [{servers}]", C.DIM) if servers else ""
        print(f"  {clr(f'[{key}]', C.CYAN)} {label}{servers_txt}")

    ch = input(f"\n  {clr('Pilih preset DNS [1-6] atau Enter batal: ', C.YELLOW)}").strip()
    if not ch:
        return

    new_dns = ""
    for key, label, servers in PRESETS:
        if ch == key:
            if key == "6":
                new_dns = input(
                    f"  {clr('Masukkan DNS (pisah koma, misal: 1.1.1.1,8.8.8.8): ', C.YELLOW)}"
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
                   "max-udp-packet-size": "4096",
                   "cache-size": "4096KiB"})
        api.cmd("/ip/dns/cache/flush")
        ok(f"DNS berhasil diubah ke: {clr(new_dns, C.GREEN)}")
        ok("DNS cache di-flush")

        # Update juga di DHCP server network agar perangkat baru dapat DNS baru
        try:
            nets = api.cmd("/ip/dhcp-server/network/print")
            for n in nets:
                if n.get("address", "").startswith("192.168.88"):
                    api.cmd("/ip/dhcp-server/network/set",
                            **{"numbers": n.get(".id",""),
                               "dns-server": new_dns})
                    ok("DHCP server network DNS juga diperbarui ✅")
        except Exception:
            pass

    except Exception as e:
        err(f"Gagal ganti DNS: {e}")


# ══════════════════════════════════════════════
#  MODUL 14: SPEED TEST INTERNAL
# ══════════════════════════════════════════════
def module_speed_test(api: MikroTikAPI):
    section("Speed Test Internal")
    info("Speed test menggunakan /tool/bandwidth-test dari MikroTik.")
    info("Memerlukan server bandwidth-test yang bisa diakses.")

    SUB = [
        ("1", "Test antar MikroTik (ke IP lain di jaringan)"),
        ("2", "Ping latency detail ke 5 host sekaligus"),
        ("3", "Cek paket drop & error semua interface"),
        ("0", "Kembali"),
    ]

    for key, label in SUB:
        print(f"  {clr(f'[{key}]', C.CYAN)} {label}")

    ch = input(f"\n  {clr('Pilih: ', C.YELLOW)}").strip()

    if ch == "1":
        # Bandwidth test ke host lain
        target = input(
            f"  {clr('IP target bandwidth-test (harus ada server): ', C.YELLOW)}"
        ).strip()
        if not target:
            return
        dur = input(f"  {clr('Durasi detik [5]: ', C.DIM)}").strip() or "5"

        info(f"Menjalankan bandwidth test ke {target} selama {dur} detik...")
        warn("Ini akan membebani jaringan sementara!")
        if input(f"  {clr('Lanjut? [y/N]: ', C.YELLOW)}").lower() != "y":
            return

        try:
            done = threading.Event()
            t = threading.Thread(target=spinner, args=(f"Testing ke {target}...", done))
            t.start()
            results = api.talk([
                "/tool/bandwidth-test",
                f"=address={target}",
                f"=duration={dur}",
                "=direction=both",
                "=protocol=tcp",
            ])
            done.set(); t.join()

            if results:
                r = results[-1]
                tx_total = int(r.get("tx-total-average", 0))
                rx_total = int(r.get("rx-total-average", 0))

                def fmt_bps(b):
                    if b >= 1_000_000: return f"{b/1_000_000:.2f} Mbps"
                    if b >= 1_000:     return f"{b/1_000:.1f} Kbps"
                    return f"{b} bps"

                ok(f"Upload ke {target}  : {clr(fmt_bps(tx_total), C.GREEN)}")
                ok(f"Download dari {target}: {clr(fmt_bps(rx_total), C.GREEN)}")
            else:
                warn("Tidak ada hasil — pastikan bandwidth-test server aktif di target")

        except Exception as e:
            err(f"Bandwidth test gagal: {e}")
            info("Aktifkan di target: /tool/bandwidth-server set enabled=yes authenticate=no")

    elif ch == "2":
        # Multi-host ping latency
        targets = [
            ("1.1.1.1",        "Cloudflare"),
            ("8.8.8.8",        "Google"),
            ("9.9.9.9",        "Quad9"),
            ("192.168.1.1",    "Modem GM220-S"),
            ("192.168.88.1",   "MikroTik self"),
        ]
        print()
        print(f"  {'Host':<20} {'IP':<18} {'Min':>8} {'Avg':>8} {'Max':>8} {'Loss':>6}")
        print(clr("  " + "─" * 72, C.DIM))

        for ip, label in targets:
            try:
                res = api.talk([
                    "/ping",
                    f"=address={ip}",
                    "=count=10",
                    "=interval=0.1",
                ])
                if res:
                    r    = res[-1]
                    minr = r.get("min-rtt", "?")
                    avgr = r.get("avg-rtt", "?")
                    maxr = r.get("max-rtt", "?")
                    loss = r.get("packet-loss", "?")

                    avg_num = float(str(avgr).replace("ms","")) \
                              if "ms" in str(avgr) else 999
                    ac = C.GREEN if avg_num < 20 else C.YELLOW if avg_num < 60 else C.RED
                    lc = C.GREEN if str(loss) == "0" else C.RED

                    print(f"  {label:<20} {clr(ip, C.CYAN):<27} "
                          f"{clr(str(minr), C.DIM):>17} "
                          f"{clr(str(avgr), ac):>17} "
                          f"{clr(str(maxr), C.DIM):>17} "
                          f"{clr(str(loss)+'%', lc):>15}")
                else:
                    print(f"  {label:<20} {ip:<18} {clr('no response', C.RED)}")

            except Exception as e:
                print(f"  {label:<20} {ip:<18} {clr(str(e)[:30], C.RED)}")

    elif ch == "3":
        # Cek error per interface
        section("Packet Drop & Error per Interface")
        try:
            ifaces = api.cmd("/interface/print")
            print(f"\n  {'Interface':<22} {'RX-err':>8} {'TX-err':>8} {'RX-drop':>9} {'TX-drop':>9}")
            print(clr("  " + "─" * 60, C.DIM))
            has_error = False
            for i in ifaces:
                name   = i.get("name", "?")
                rx_err = int(i.get("rx-error", 0))
                tx_err = int(i.get("tx-error", 0))
                rx_drp = int(i.get("rx-drop", 0))
                tx_drp = int(i.get("tx-drop", 0))
                total  = rx_err + tx_err + rx_drp + tx_drp

                if total > 0:
                    has_error = True
                    c = C.RED
                else:
                    c = C.DIM

                print(f"  {clr(name, C.CYAN):<31} "
                      f"{clr(str(rx_err), c):>17} "
                      f"{clr(str(tx_err), c):>17} "
                      f"{clr(str(rx_drp), c):>18} "
                      f"{clr(str(tx_drp), c):>18}")

            print()
            if has_error:
                warn("Ada error/drop terdeteksi! Periksa kabel atau driver interface.")
            else:
                ok("Semua interface bersih — tidak ada error/drop ✅")

        except Exception as e:
            err(f"Gagal: {e}")


# ══════════════════════════════════════════════
#  MODUL 15: GANTI PASSWORD ROUTER
# ══════════════════════════════════════════════
def module_change_password(api: MikroTikAPI):
    section("Ganti Password Router")

    warn("WAJIB ganti password dari default (kosong) demi keamanan!")
    info("Password baru akan langsung diterapkan ke akun admin.")
    print()

    # Lihat user yang ada
    try:
        users = api.cmd("/user/print")
        print(f"  {clr('User yang ada:', C.BOLD)}")
        for u in users:
            role  = u.get("group", "?")
            uname = u.get("name", "?")
            last  = u.get("last-logged-in", "belum pernah login")
            print(f"  {clr(uname, C.CYAN):<20} group={role:<15} last-login={clr(last, C.DIM)}")
        print()
    except Exception:
        pass

    username = input(
        f"  {clr('Username yang ingin diganti passwordnya [admin]: ', C.YELLOW)}"
    ).strip() or "admin"

    import getpass
    try:
        old_pwd = getpass.getpass(f"  Password lama (Enter jika kosong): ")
        new_pwd = getpass.getpass(f"  Password baru: ")
        confirm = getpass.getpass(f"  Konfirmasi password baru: ")
    except Exception:
        # Fallback jika getpass tidak tersedia
        old_pwd = input(f"  Password lama (Enter jika kosong): ").strip()
        new_pwd = input(f"  Password baru: ").strip()
        confirm = input(f"  Konfirmasi: ").strip()

    if new_pwd != confirm:
        err("Password baru tidak cocok! Tidak ada perubahan.")
        return

    if len(new_pwd) < 6:
        warn("Password terlalu pendek (minimal 6 karakter)")
        if input(f"  {clr('Tetap lanjutkan? [y/N]: ', C.RED)}").lower() != "y":
            return

    try:
        # Cari .id user
        users = api.cmd("/user/print")
        uid = None
        for u in users:
            if u.get("name", "") == username:
                uid = u.get(".id", "")
                break

        if uid is None:
            err(f"User '{username}' tidak ditemukan")
            return

        api.cmd("/user/set", **{"numbers": uid, "password": new_pwd})
        ok(f"Password {username} berhasil diubah! ✅")

        # Update session tersimpan
        SessionManager.save(api.host, username, new_pwd)
        ok("Sesi tersimpan diperbarui")

        warn("Gunakan password baru ini untuk login Winbox/SSH berikutnya")

    except Exception as e:
        err(f"Gagal ganti password: {e}")


# ══════════════════════════════════════════════
#  AUTO DISCOVERY
# ══════════════════════════════════════════════
def discover_mikrotik(subnet_prefix: str = "192.168.88") -> Optional[str]:
    info(f"Scanning {subnet_prefix}.1–20 untuk MikroTik (port 8728)...")
    candidates = [1, 88, 2] + list(range(3, 20))
    for i in candidates:
        ip = f"{subnet_prefix}.{i}"
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.4)
            if s.connect_ex((ip, 8728)) == 0:
                s.close()
                ok(f"MikroTik ditemukan di: {clr(ip, C.GREEN)}")
                return ip
            s.close()
        except Exception:
            pass
    return None


# ══════════════════════════════════════════════
#  MENU UTAMA
# ══════════════════════════════════════════════
def main():
    os.system("clear")
    header("MikroTik Manager v4.0 — by Antigravity")

    print(f"""
  {clr('Topologi jaringan:', C.BOLD)}
  Internet → {clr('GM220-S XPON (192.168.1.1)', C.YELLOW)}
           → MikroTik ether1 (WAN)
           → {clr('MikroTik bridge-lan (192.168.88.1)', C.GREEN)}
           → Perangkat rumah (192.168.88.10–200)
    """)

    # ── Load sesi tersimpan ──────────────────────────────────
    session = SessionManager.load()
    if session:
        info(f"Sesi tersimpan ditemukan: {clr(session['user'] + '@' + session['host'], C.GREEN)}")
        use_saved = input(f"  {clr('Gunakan sesi tersimpan? [Y/n]: ', C.YELLOW)}").strip().lower()
        if use_saved in ("", "y"):
            host = session["host"]
            user = session["user"]
            pwd  = session["pass"]
        else:
            SessionManager.clear()
            session = None

    if not session:
        print(clr("  ── Koneksi ke MikroTik ──────────────────────────", C.DIM))
        host = input(f"  Host [{clr(DEFAULT_HOST, C.CYAN)}]: ").strip() or DEFAULT_HOST
        user = input(f"  User [{clr(DEFAULT_USER, C.CYAN)}]: ").strip() or DEFAULT_USER
        pwd  = input(f"  Pass [{clr('(kosong)', C.DIM)}]: ").strip() or DEFAULT_PASS

    # ── Koneksi ──────────────────────────────────────────────
    api = MikroTikAPI(host)
    info(f"Menghubungkan ke {clr(host + ':' + str(DEFAULT_PORT), C.CYAN)}...")

    if not api.connect(user, pwd):
        warn("Koneksi langsung gagal. Mencoba auto-discover...")
        # Coba dua subnet umum
        found = discover_mikrotik("192.168.88") or discover_mikrotik("192.168.1")
        if found:
            api = MikroTikAPI(found)
            if not api.connect(user, pwd):
                err("Gagal login ke MikroTik yang ditemukan")
                sys.exit(1)
        else:
            err("MikroTik tidak ditemukan di jaringan ini")
            info("Pastikan:")
            info("  1. MikroTik terhubung & hidup")
            info("  2. API service aktif: IP → Services → api")
            info("  3. IP MikroTik benar (factory: 192.168.88.1)")
            sys.exit(1)

    ok(f"Terhubung! RouterOS {clr(api.ros_version, C.GREEN)} @ {clr(api.host, C.CYAN)}")
    SessionManager.save(api.host, user, pwd)

    # ── Menu ─────────────────────────────────────────────────
    MENU = [
        ("1",  "Informasi Sistem",             module_system_info),
        ("2",  "Daftar Perangkat Terhubung",   module_device_list),
        ("3",  "Monitor Bandwidth Real-Time",  module_bandwidth_monitor),
        ("4",  "Blokir / Buka Perangkat",      module_block_device),
        ("5",  "Static DHCP Lease (IP tetap)", module_static_lease),
        ("6",  "Deploy Konfigurasi (.rsc)",    module_deploy_config),
        ("7",  "Backup Konfigurasi",           module_backup),
        ("8",  "Ping Test dari MikroTik",      module_ping_test),
        ("9",  "Health Watchdog (monitor 24j)",module_watchdog),
        ("10", "Lihat Log Router",             module_logs),
        ("11", "Firewall Rules",               module_firewall),
        ("12", "Status WAN & ISP Detail",      module_wan_status),
        ("13", "Ganti DNS Router",             module_change_dns),
        ("14", "Speed Test Internal",          module_speed_test),
        ("15", "Ganti Password Router",        module_change_password),
        ("r",  "Reconnect ulang",              None),
        ("0",  "Keluar",                       None),
    ]

    while True:
        # Cek koneksi sebelum tampilkan menu
        if not api.is_alive():
            warn("Koneksi terputus. Mencoba reconnect...")
            if not api.reconnect():
                err("Tidak bisa reconnect. Keluar.")
                break

        print()
        print(clr("╔══════════════════════════════════════════╗", C.BLUE))
        print(clr("║            MENU UTAMA  v4.0              ║", C.BLUE))
        print(clr("╚══════════════════════════════════════════╝", C.BLUE))
        for key, label, _ in MENU:
            color = C.RED if key == "0" else C.DIM if key == "r" else C.WHITE
            print(f"  {clr(f'[{key}]', C.CYAN):<18} {clr(label, color)}")

        choice = input(f"\n  {clr('Pilih menu: ', C.YELLOW)}").strip()

        if choice == "0":
            ok("Sampai jumpa! Koneksi diputus.")
            api.disconnect()
            break

        elif choice == "r":
            if api.reconnect():
                ok("Reconnect berhasil")
            else:
                err("Reconnect gagal")
            continue

        matched = False
        for key, label, func in MENU:
            if choice == key and func is not None:
                matched = True
                try:
                    func(api)
                except KeyboardInterrupt:
                    print()
                    warn("Dibatalkan oleh user")
                except RuntimeError as e:
                    err(f"Error: {e}")
                    if "reconnect" in str(e).lower() or "terputus" in str(e).lower():
                        warn("Mencoba reconnect...")
                        api.reconnect()
                except Exception as e:
                    err(f"Error di modul '{label}': {e}")
                input(f"\n  {clr('Tekan Enter untuk kembali ke menu...', C.DIM)}")
                break

        if not matched and choice not in ("0", "r"):
            warn("Pilihan tidak valid")


if __name__ == "__main__":
    main()
