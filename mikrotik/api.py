"""
api.py — MikroTik API Client
Implementasi protokol MikroTik RouterOS API (port 8728).
Mendukung:
  - Login RouterOS v6 (MD5 challenge-response)
  - Login RouterOS v7 (plain password)
  - Auto-reconnect jika koneksi terputus
  - Retry otomatis per perintah (MAX_RETRY kali)

Kompatibel Python 3.8+
"""

import socket
import hashlib
import struct
import binascii
import time
from typing import Optional, List, Dict, Tuple

from .ui import err, warn, info, ok, retry_msg

MAX_RETRY    = 3
RETRY_DELAY  = 2.0
DEFAULT_PORT = 8728


class MikroTikAPI:

    def __init__(self, host: str, port: int = DEFAULT_PORT, timeout: int = 15):
        self.host         = host
        self.port         = port
        self.timeout      = timeout
        self.sock         = None          # type: Optional[socket.socket]
        self.connected    = False
        self.ros_version  = "unknown"
        self._username    = ""
        self._password    = ""

    # ── Koneksi & Login ──────────────────────────────────────

    def connect(self, username: str, password: str) -> bool:
        """Simpan kredensial lalu coba koneksi."""
        self._username = username
        self._password = password
        return self._do_connect()

    def _do_connect(self) -> bool:
        """Internal: buka socket dan login."""
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(self.timeout)
            self.sock.connect((self.host, self.port))

            # Coba RouterOS v6 (MD5 challenge)
            if self._login_v6(self._username, self._password):
                self.connected = True
                return True

            # Fallback RouterOS v7 (plain password)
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
        except OSError as e:
            err(f"Network error: {e}")
            return False
        except Exception as e:
            err(f"Gagal koneksi: {e}")
            return False

    def reconnect(self, max_attempts: int = MAX_RETRY) -> bool:
        """Coba sambung ulang otomatis menggunakan kredensial tersimpan."""
        self.connected = False
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None

        for attempt in range(1, max_attempts + 1):
            warn(f"Reconnecting ke {self.host} (percobaan {attempt}/{max_attempts})...")
            time.sleep(RETRY_DELAY)
            if self._do_connect():
                ok("Reconnect berhasil!")
                return True

        err("Gagal reconnect setelah semua percobaan.")
        return False

    def disconnect(self):
        """Putuskan koneksi dengan bersih."""
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None
        self.connected = False

    def is_alive(self) -> bool:
        """Ping ringan untuk memastikan koneksi masih aktif."""
        try:
            self.cmd("/system/resource/print")
            return True
        except Exception:
            self.connected = False
            return False

    # ── Login v6 (MD5) ───────────────────────────────────────

    def _login_v6(self, username: str, password: str) -> bool:
        """Login RouterOS v6: MD5 challenge-response."""
        try:
            self._write_sentence(["/login"])
            response  = self._read_sentence()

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

            self._write_sentence(["/login",
                                   f"=name={username}",
                                   f"=response={hashed}"])
            response = self._read_sentence()
            if response and response[0] == "!done":
                self.ros_version = "v6"
                return True
            return False
        except Exception:
            return False

    # ── Login v7 (plain) ─────────────────────────────────────

    def _login_v7(self, username: str, password: str) -> bool:
        """Login RouterOS v7: plain password."""
        try:
            self._write_sentence(["/login",
                                   f"=name={username}",
                                   f"=password={password}"])
            response = self._read_sentence()
            if response and response[0] == "!done":
                self.ros_version = "v7"
                return True
            return False
        except Exception:
            return False

    # ── Encode / Decode panjang word ─────────────────────────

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
        raw = self.sock.recv(1)
        if not raw:
            raise ConnectionError("Koneksi terputus saat decode length")
        b0 = raw[0]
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

    # ── Kirim & Terima sentence ──────────────────────────────

    def _write_sentence(self, words: List[str]):
        for word in words:
            encoded = word.encode("utf-8")
            self.sock.send(self._encode_length(len(encoded)) + encoded)
        self.sock.send(b"\x00")  # end-of-sentence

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
        words = []
        while True:
            word = self._read_word()
            if word is None:
                break
            words.append(word)
        return words

    # ── Eksekusi Perintah ────────────────────────────────────

    def talk(self, command: List[str], retry: int = MAX_RETRY) -> List[Dict[str, str]]:
        """
        Kirim perintah ke API MikroTik.
        Jika koneksi terputus (OSError/ConnectionError), otomatis reconnect & retry.
        RuntimeError dari MikroTik (!trap) langsung dilempar tanpa retry.
        """
        last_exc = None

        for attempt in range(1, retry + 1):
            try:
                if not self.connected:
                    if not self.reconnect():
                        raise RuntimeError("Tidak bisa reconnect ke MikroTik")

                self._write_sentence(command)
                results  = []
                current  = {}   # type: Dict[str, str]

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
                            # word format: "=key=value"
                            if len(word) > 1 and "=" in word[1:]:
                                key, _, val = word[1:].partition("=")
                                current[key] = val

                    elif tag == "!trap":
                        # Router mengembalikan error — jangan retry
                        msg = ""
                        for word in sentence[1:]:
                            if word.startswith("=message="):
                                msg = word[9:]
                                break
                        raise RuntimeError(f"MikroTik error: {msg or sentence}")

                    elif tag == "!fatal":
                        self.connected = False
                        raise ConnectionError("Fatal error — router memutus koneksi")

            except (ConnectionError, OSError, BrokenPipeError) as e:
                last_exc   = e
                self.connected = False
                if attempt < retry:
                    retry_msg(attempt, retry)
                    time.sleep(RETRY_DELAY)
                else:
                    raise RuntimeError(
                        f"Perintah gagal setelah {retry}x percobaan: {e}"
                    ) from e

            except RuntimeError:
                raise  # Langsung lempar, jangan retry

        raise RuntimeError(f"talk() gagal: {last_exc}")

    def cmd(self, path: str, **kwargs) -> List[Dict[str, str]]:
        """
        Shortcut untuk talk().
        Keyword args dikonversi ke '=key=value', underscore → dash.
        """
        sentence = [path]
        for k, v in kwargs.items():
            sentence.append(f"={k.replace('_', '-')}={v}")
        return self.talk(sentence)

    def cmd_once(self, path: str, **kwargs) -> List[Dict[str, str]]:
        """cmd() tanpa retry — untuk operasi destructive seperti reboot."""
        sentence = [path] + [f"={k.replace('_','-')}={v}" for k, v in kwargs.items()]
        return self.talk(sentence, retry=1)

    def get_all(self, path: str) -> List[Dict[str, str]]:
        """Ambil semua item dari satu path (alias cmd yang lebih ekspresif)."""
        return self.cmd(path + "/print")

    def find_by_name(self, path: str, name: str) -> Optional[Dict[str, str]]:
        """
        Cari satu item berdasarkan field 'name'.
        Menggunakan filter manual agar kompatibel semua versi RouterOS.
        """
        items = self.get_all(path)
        for item in items:
            if item.get("name") == name:
                return item
        return None

    def remove_by_name(self, path: str, name: str) -> bool:
        """Hapus item berdasarkan name. Return True jika berhasil."""
        item = self.find_by_name(path, name)
        if item and ".id" in item:
            self.cmd(path + "/remove", **{"numbers": item[".id"]})
            return True
        return False
