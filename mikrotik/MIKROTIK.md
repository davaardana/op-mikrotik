# 📡 MikroTik Manager v5.0 — Dokumentasi Lengkap

> **Versi:** 5.0 · **Python:** 3.8+ · **Dependensi:** stdlib only (tidak perlu `pip install`)  
> **Jalankan:** `python3 -m mikrotik` dari folder `op-mikrotik/`

---

## Daftar Isi

1. [Arsitektur & Struktur Folder](#arsitektur--struktur-folder)
2. [Cara Menjalankan](#cara-menjalankan)
3. [Koneksi & Sesi](#koneksi--sesi)
4. [Modul Inti (1–15)](#modul-inti-115)
5. [Modul Tambahan (16–28)](#modul-tambahan-1628)
6. [Komponen Internal](#komponen-internal)
7. [Format File Konfigurasi](#format-file-konfigurasi)
8. [Troubleshooting](#troubleshooting)
9. [Changelog](#changelog)

---

## Arsitektur & Struktur Folder

```
op-mikrotik/
├── python3 -m mikrotik          ← perintah jalankan
├── mikrotik_config.rsc          ← konfigurasi untuk di-deploy
├── backups/                     ← hasil backup otomatis
└── mikrotik/
    ├── __init__.py
    ├── __main__.py              ← titik masuk `python3 -m mikrotik`
    ├── main.py                  ← menu utama, auto-discovery, loop
    ├── api.py                   ← MikroTikAPI (koneksi, auth, talk)
    ├── session.py               ← simpan/muat sesi login
    ├── ui.py                    ← warna ANSI, spinner, hdr/dim/bold
    ├── MIKROTIK.md              ← dokumentasi ini
    └── modules/
        ├── __init__.py          ← ekspor semua 28 modul
        │
        ├── [Modul Inti 1–15]
        ├── system_info.py       ·  devices.py     ·  bandwidth.py
        ├── block.py             ·  static_lease.py ·  deploy.py
        ├── backup.py            ·  ping.py         ·  watchdog.py
        ├── logs.py              ·  firewall.py     ·  wan_status.py
        ├── dns.py               ·  speedtest.py    ·  password.py
        │
        └── [Modul Tambahan 16–28]
            ├── port_forward.py  ·  scheduler.py    ·  user_manager.py
            ├── iface_toggle.py  ·  arp_scan.py     ·  routing.py
            ├── queue_editor.py  ·  wireless.py     ·  fw_toggle.py
            ├── bulk_block.py    ·  diff_viewer.py  ·  auto_backup.py
            └── ssh_runner.py
```

**Pola setiap modul:**
```python
def run(api: MikroTikAPI) -> None:
    """Satu-satunya entry point dipanggil oleh main.py."""
    ...
```

---

## Cara Menjalankan

```bash
# Dari folder op-mikrotik/
cd ~/Desktop/op-mikrotik
python3 -m mikrotik
```

**Persyaratan di sisi MikroTik:**
- Aktifkan API service: `IP → Services → api` (port 8728)
- User dengan permission `read` + `write` (atau `full`)
- IP MikroTik dapat dijangkau dari komputer Anda

---

## Koneksi & Sesi

### Auto-Discovery
Jika koneksi langsung gagal, program otomatis scan subnet:
- `192.168.88.1–20` (factory default MikroTik)
- `192.168.1.1–20` (umum untuk router upstream)

### Session Tersimpan
Login tersimpan di `~/.mikrotik_session.json` (host, user, pass terenkripsi base64).  
Pilih `r` di menu utama untuk reconnect manual.

### Topologi Referensi
```
Internet → GM220-S XPON (192.168.1.1)
         → MikroTik ether1 (WAN)
         → MikroTik bridge-lan (192.168.88.1)
         → Perangkat LAN (192.168.88.10–200)
```

---

## Modul Inti (1–15)

### [1] Informasi Sistem — `system_info.py`
**Tujuan:** Tampilkan ringkasan lengkap kondisi router.

| Info | Detail |
|------|--------|
| RouterOS version | Versi firmware yang berjalan |
| CPU load | Persentase beban prosesor saat ini |
| Free memory | RAM tersisa |
| Uptime | Lama router menyala tanpa restart |
| Board name | Model hardware MikroTik |
| Temperature | Suhu (jika sensor tersedia) |

**Cara pakai:** Pilih `[1]` → data ditampilkan langsung, tekan Enter untuk kembali.

---

### [2] Daftar Perangkat Terhubung — `devices.py`
**Tujuan:** Lihat semua perangkat yang mendapat IP dari DHCP server.

**Kolom:** Nomor · Hostname · IP Address · MAC Address · Uptime Lease · Status

**Fitur:**
- Deteksi apakah device sedang aktif (ARP lookup)
- Jumlah total device ditampilkan di header
- Sortir berdasarkan IP

**Cara pakai:** Pilih `[2]` → tabel muncul otomatis.

---

### [3] Monitor Bandwidth Real-Time — `bandwidth.py`
**Tujuan:** Pantau trafik masuk/keluar setiap interface secara live.

**Fitur:**
- Update setiap 1 detik
- Tampilkan TX/RX dalam bps, Kbps, atau Mbps (auto-scale)
- Semua interface aktif ditampilkan
- Tekan `Ctrl+C` untuk berhenti

**Cara pakai:** Pilih `[3]` → monitoring berjalan, Ctrl+C untuk keluar.

---

### [4] Blokir / Buka Perangkat — `block.py`
**Tujuan:** Blokir atau buka blokir device satu per satu berdasarkan MAC address.

**Mekanisme:**
- Blokir: tambah MAC ke `address-list = blocked`
- Firewall drop rule dibuat otomatis jika belum ada
- Unblokir: hapus dari address-list

**Cara pakai:** Pilih `[4]` → pilih device dari daftar → pilih [b]lock / [u]nblock.

---

### [5] Static DHCP Lease — `static_lease.py`
**Tujuan:** Tetapkan IP permanen untuk device tertentu (IP reservation).

**Operasi:**
- Lihat semua static lease yang sudah ada
- Tambah lease baru (MAC + IP + nama)
- Hapus lease yang ada

**Cara pakai:** Pilih `[5]` → pilih operasi → isi detail device.

---

### [6] Deploy Konfigurasi (.rsc) — `deploy.py`
**Tujuan:** Upload dan terapkan file konfigurasi MikroTik (`.rsc`) ke router.

**File default:** `op-mikrotik/mikrotik_config.rsc`

**Fitur:**
- Validasi file `.rsc` sebelum deploy
- Deploy per-seksi dengan retry jika gagal
- Log setiap perintah yang berhasil/gagal
- Konfirmasi sebelum eksekusi

**Cara pakai:** Pastikan `mikrotik_config.rsc` ada → Pilih `[6]` → konfirmasi.

---

### [7] Backup Konfigurasi — `backup.py`
**Tujuan:** Ambil backup konfigurasi router dan simpan ke disk lokal.

**Format backup:** File teks `.rsc` (export) + binary `.backup` (opsional)

**Lokasi:** `op-mikrotik/backups/backup_YYYYMMDD_HHMMSS.rsc`

**Cara pakai:** Pilih `[7]` → pilih jenis backup → file tersimpan otomatis.

---

### [8] Ping Test dari MikroTik — `ping.py`
**Tujuan:** Jalankan ping dari router ke host tujuan (bukan dari komputer Anda).

**Berguna untuk:**
- Cek konektivitas WAN dari sisi router
- Diagnosa masalah routing
- Test DNS resolution

**Cara pakai:** Pilih `[8]` → masukkan host/IP → hasil ping ditampilkan.

---

### [9] Health Watchdog — `watchdog.py`
**Tujuan:** Monitor kesehatan router terus-menerus: CPU, RAM, koneksi.

**Cek yang dilakukan:**
- CPU load > 80% → peringatan
- Free memory < 20% → peringatan
- Interface WAN down → alert
- Ping ke 8.8.8.8 gagal → alert koneksi internet

**Interval:** Setiap 60 detik (dapat diubah di kode)

**Cara pakai:** Pilih `[9]` → monitoring berjalan, Ctrl+C untuk berhenti.

---

### [10] Lihat Log Router — `logs.py`
**Tujuan:** Tampilkan log sistem MikroTik secara real-time atau filter berdasarkan topik.

**Filter tersedia:** `info` · `warning` · `error` · `firewall` · `dhcp` · `wireless`

**Cara pakai:** Pilih `[10]` → pilih filter → log ditampilkan.

---

### [11] Firewall Rules — `firewall.py`
**Tujuan:** Lihat semua firewall filter, NAT, dan mangle rules.

**Tampilkan:**
- Chain · Action · Protocol · Src/Dst Address · Port · Status

**Cara pakai:** Pilih `[11]` → pilih tabel (filter/nat/mangle) → data ditampilkan.

---

### [12] Status WAN & ISP — `wan_status.py`
**Tujuan:** Cek status koneksi internet dan detail interface WAN.

**Info yang ditampilkan:**
- Interface WAN aktif + IP address
- Default gateway
- DNS server yang digunakan
- Latency ke gateway + internet
- Status PPPoE/DHCP/Static

**Cara pakai:** Pilih `[12]` → informasi muncul otomatis.

---

### [13] Ganti DNS Router — `dns.py`
**Tujuan:** Ubah DNS server yang digunakan oleh router.

**Preset tersedia:**
| Nama | Primary | Secondary |
|------|---------|-----------|
| Google | 8.8.8.8 | 8.8.4.4 |
| Cloudflare | 1.1.1.1 | 1.0.0.1 |
| OpenDNS | 208.67.222.222 | 208.67.220.220 |
| AdGuard | 94.140.14.14 | 94.140.15.15 |
| Custom | (input manual) | — |

**Cara pakai:** Pilih `[13]` → pilih preset atau input manual → konfirmasi.

---

### [14] Speed Test & Diagnostik — `speedtest.py`
**Tujuan:** Ukur latensi dan perkiraan bandwidth dari router.

**Metode:** Ping ke beberapa server + download test menggunakan socket TCP.

> **Catatan:** Karena tidak ada koneksi langsung ke internet dari tool ini, speed test menggunakan metode estimasi berbasis round-trip time dan throughput socket.

**Cara pakai:** Pilih `[14]` → test berjalan otomatis (±15 detik).

---

### [15] Ganti Password Router — `password.py`
**Tujuan:** Ubah password user aktif di MikroTik.

**Fitur:**
- Input password lama untuk verifikasi
- Input password baru + konfirmasi ulang
- Update session tersimpan setelah berhasil

**Cara pakai:** Pilih `[15]` → ikuti prompt input password.

---

## Modul Tambahan (16–28)

### [16] Port Forward Manager — `port_forward.py`
**Tujuan:** Kelola aturan NAT Destination (port forwarding) secara visual.

**Operasi:**
- Lihat semua rule port forward yang ada
- Tambah rule baru (protokol, port luar, IP tujuan, port dalam)
- Hapus rule berdasarkan nomor
- Enable/disable rule

**Contoh:** Forward port 80 (WAN) → 192.168.88.100:8080 (server lokal)

**Cara pakai:** Pilih `[16]` → pilih operasi dari submenu.

---

### [17] Scheduler / Jadwal Otomatis — `scheduler.py`
**Tujuan:** Buat dan kelola task terjadwal di RouterOS (setara cron).

**Operasi:**
- Lihat semua scheduler yang aktif
- Tambah jadwal baru (nama, interval, perintah RouterOS)
- Hapus/enable/disable jadwal

**Contoh jadwal:** Restart interface setiap hari jam 03:00, backup mingguan.

**Format interval RouterOS:** `1d` · `12h` · `30m` · `00:03:00`

**Cara pakai:** Pilih `[17]` → pilih operasi → isi detail jadwal.

---

### [18] User & Access Manager — `user_manager.py`
**Tujuan:** Kelola user yang bisa login ke MikroTik (Winbox/API/SSH).

**Operasi:**
- Lihat semua user + group/permission
- Tambah user baru dengan group tertentu
- Ubah password user
- Hapus user (dengan konfirmasi, tidak bisa hapus diri sendiri)

**Group tersedia:** `full` · `read` · `write` · `policy` (custom)

**Cara pakai:** Pilih `[18]` → pilih operasi dari submenu.

---

### [19] Interface Toggle On/Off — `iface_toggle.py`
**Tujuan:** Aktifkan atau nonaktifkan interface jaringan dengan cepat.

**Fitur:**
- Tampilkan semua interface + status (up/down/disabled)
- Toggle satu interface (enable ↔ disable)
- Konfirmasi sebelum nonaktifkan interface aktif

> **Peringatan:** Jangan nonaktifkan interface yang sedang Anda gunakan untuk terhubung ke router!

**Cara pakai:** Pilih `[19]` → pilih nomor interface → konfirmasi toggle.

---

### [20] ARP Scanner + Identifikasi Vendor — `arp_scan.py`
**Tujuan:** Scan semua device di jaringan dan identifikasi vendor berdasarkan OUI MAC address.

**Fitur:**
- Scan ARP table dari MikroTik
- Lookup OUI database lokal (1000+ vendor: Apple, Samsung, Xiaomi, OPPO, Huawei, TP-Link, MikroTik, Intel, dsb.)
- Tampilkan: IP · MAC · Vendor · Interface · Status
- Sortir berdasarkan IP

**Cara pakai:** Pilih `[20]` → scan berjalan otomatis → hasil ditampilkan.

---

### [21] Routing Table Viewer — `routing.py`
**Tujuan:** Lihat routing table aktif di MikroTik dengan format yang mudah dibaca.

**Info per route:**
- Destination network
- Gateway
- Interface
- Distance (administrative distance)
- Status (active/inactive/ecmp)
- Routing protocol sumber (static/OSPF/BGP/connected)

**Cara pakai:** Pilih `[21]` → routing table ditampilkan langsung.

---

### [22] Queue / QoS Editor — `queue_editor.py`
**Tujuan:** Kelola Simple Queue untuk pembatasan bandwidth per perangkat atau IP range.

**Operasi:**
- Lihat semua queue yang ada + target + limit
- Tambah queue baru (nama, target IP, max-limit upload/download)
- Edit limit queue yang ada
- Hapus queue

**Format limit:** `10M` · `512k` · `1G` (Mega/Kilo/Giga bits per second)

**Cara pakai:** Pilih `[22]` → pilih operasi dari submenu.

---

### [23] Wireless Scanner & Info — `wireless.py`
**Tujuan:** Tampilkan info interface wireless router dan scan jaringan WiFi di sekitar.

**Sub-fitur:**
- **Info interface:** SSID, band, channel, frekuensi, status
- **Scan jaringan:** SSID tetangga, MAC, channel, signal strength, keamanan
- **Client terhubung:** MAC client, signal, TX/RX rate, uptime, CCQ

> **Catatan:** Hanya tersedia jika router memiliki interface wireless (wlan1, dsb.)

**Cara pakai:** Pilih `[23]` → pilih interface → pilih aksi (scan/lihat client).

---

### [24] Firewall Rule Toggle — `fw_toggle.py`
**Tujuan:** Enable/disable firewall filter rules tanpa harus menghapusnya.

**Fitur:**
- Tampilkan semua rules dengan status berwarna (enabled=hijau, disabled=merah)
- Toggle satu rule berdasarkan nomor
- Toggle banyak rule sekaligus (input: `1 3 5` atau `2-7`)
- Filter tampilkan: hanya yang enabled (`e`) atau hanya disabled (`a`)
- Konfirmasi before/after sebelum apply

**Cara pakai:** Pilih `[24]` → masukkan nomor rule → konfirmasi toggle.

---

### [25] Bulk Device Action — `bulk_block.py`
**Tujuan:** Blokir atau buka blokir banyak device sekaligus dalam satu operasi batch.

**Fitur:**
- Tampilkan semua DHCP lease + status blokir
- Input fleksibel: `1 2 3` · `1,3,5` · `2-7` · `1-3 5 8`
- Aksi: **[b]** block pilihan · **[u]** unblock pilihan · **[ba]** block semua · **[ua]** unblock semua
- Progress bar: `Memproses 2/5: hostname...`
- Ringkasan hasil: `X/Y device berhasil`
- Firewall drop rule dibuat otomatis jika belum ada

**Cara pakai:** Pilih `[25]` → pilih aksi → masukkan nomor device.

---

### [26] Config Diff Viewer — `diff_viewer.py`
**Tujuan:** Bandingkan konfigurasi router saat ini dengan backup sebelumnya.

**Cara kerja:**
- Ambil export konfigurasi live dari router
- Bandingkan dengan file backup terpilih di folder `backups/`
- Tampilkan diff dengan warna: hijau = tambahan, merah = dihapus

**Cara pakai:** Pilih `[26]` → pilih file backup → diff ditampilkan.

---

### [27] Scheduled Backup Otomatis — `auto_backup.py`
**Tujuan:** Jalankan backup terjadwal secara otomatis selama tool aktif.

**Fitur:**
- Konfigurasi interval (jam): `6` · `12` · `24`
- Simpan ke `backups/auto_YYYYMMDD_HHMMSS.rsc`
- Rotasi otomatis: simpan maksimum N backup terbaru (hapus yang lama)
- Background thread — menu tetap bisa digunakan
- Log waktu backup terakhir

**Cara pakai:** Pilih `[27]` → set interval → backup mulai berjalan di background.

---

### [28] RouterOS Command Runner (REPL) — `ssh_runner.py`
**Tujuan:** Jalankan perintah RouterOS API secara langsung — seperti terminal interaktif.

**Fitur:**
- Input perintah RouterOS (contoh: `/system identity print`)
- Output ditampilkan dalam format yang mudah dibaca
- History perintah (panah atas/bawah via `readline` jika tersedia)
- Perintah khusus: `help` · `clear` · `exit`
- Tidak perlu SSH — menggunakan API port 8728

**Contoh perintah:**
```
> /system resource print
> /ip address print
> /interface print
> /ip dhcp-server lease print
```

**Cara pakai:** Pilih `[28]` → ketik perintah RouterOS → tekan Enter.

---

## Komponen Internal

### `api.py` — MikroTikAPI
Kelas utama untuk komunikasi dengan MikroTik RouterOS API Protocol.

| Method | Keterangan |
|--------|-----------|
| `connect(user, password)` | Login ke router (support v6 MD5 + v7 plain) |
| `disconnect()` | Tutup koneksi |
| `talk(sentence)` | Kirim command, terima response |
| `is_alive()` | Cek apakah koneksi masih aktif |
| `reconnect()` | Putuskan + hubungkan ulang |
| `find_by_name(path, name)` | Cari resource berdasarkan nama |
| `remove_by_name(path, name)` | Hapus resource berdasarkan nama |
| `get_all(path)` | Ambil semua resource dari path |

**Port:** 8728 (plain API), tidak menggunakan API-SSL.

---

### `session.py` — SessionManager
Simpan dan muat kredensial login.

| Method | Keterangan |
|--------|-----------|
| `save(host, user, password)` | Simpan ke `~/.mikrotik_session.json` |
| `load()` | Muat sesi tersimpan, `None` jika tidak ada |
| `clear()` | Hapus file sesi |

---

### `ui.py` — Terminal UI Helpers

| Fungsi | Keterangan |
|--------|-----------|
| `clr(text, color)` | Warna ANSI — support 2 mode: `clr(text, C.GREEN)` atau `clr("GREEN", text)` |
| `ok(msg)` | Print `✓ msg` warna hijau |
| `warn(msg)` | Print `⚠ msg` warna kuning |
| `err(msg)` | Print `✗ msg` warna merah |
| `info(msg)` | Print `ℹ msg` warna biru |
| `header(title)` | Box besar dengan judul (ASCII art border) |
| `section(title)` | Judul seksi dengan garis bawah |
| `hdr(title)` | Alias `section()` |
| `dim(text)` | Kembalikan teks redup (tidak print) |
| `bold(text)` | Kembalikan teks tebal (tidak print) |
| `spinner(msg, event)` | Animasi spinner di thread terpisah |
| `run_with_spinner(msg, fn, ...)` | Jalankan `fn()` dengan spinner |

**Konstanta warna di `C`:** `RED` · `GREEN` · `YELLOW` · `BLUE` · `CYAN` · `WHITE` · `MAGENTA` · `PURPLE` · `BOLD` · `DIM`

---

## Format File Konfigurasi

### `mikrotik_config.rsc`
File konfigurasi RouterOS dalam format script (`.rsc`). Contoh:

```routeros
# MikroTik Configuration
# Generated: 2026-11-15

/ip address
add address=192.168.88.1/24 interface=bridge-lan

/ip dhcp-server
add address-pool=dhcp-pool disabled=no interface=bridge-lan name=dhcp1

/ip firewall filter
add chain=input action=accept connection-state=established,related
add chain=input action=drop in-interface=ether1

/ip dns
set servers=1.1.1.1,8.8.8.8 allow-remote-requests=yes
```

### Format Backup Otomatis
```
backups/
├── backup_20261115_143000.rsc     ← backup manual
├── auto_20261115_060000.rsc       ← backup otomatis
└── auto_20261114_060000.rsc
```

---

## Troubleshooting

### Koneksi gagal
```
✗ Gagal konek ke 192.168.88.1:8728
```
**Solusi:**
1. Pastikan API service aktif: `IP → Services → api` (port 8728)
2. Cek firewall MikroTik tidak memblokir port 8728
3. Cek IP MikroTik benar (factory default: `192.168.88.1`)
4. Coba auto-discovery: program akan scan `192.168.88.1–20`

---

### Login gagal
```
✗ Login gagal: bad credentials
```
**Solusi:**
1. User factory default: `admin` / password: kosong
2. Jika sudah diubah, masukkan password yang benar
3. Pastikan user punya permission `api` atau `full`

---

### Modul tidak tampil di menu
**Penyebab:** Module tidak ter-import di `modules/__init__.py`  
**Cek:** `python3 -c "from mikrotik.modules import wireless; print(hasattr(wireless,'run'))"`

---

### Error `cannot import name`
**Penyebab:** Versi Python tidak kompatibel atau dependensi hilang  
**Cek:** `python3 --version` → harus 3.8+  
**Solusi:** `python3 -m py_compile mikrotik/modules/nama_modul.py`

---

### Wireless scanner tidak menampilkan hasil
**Kemungkinan:**
- Router tidak punya interface wireless (router kabel)
- Interface wireless disabled
- RouterOS tidak support `/interface/wireless/scan` (router non-wireless)

---

## Changelog

### v5.0 (November 2026) — 28 Modul
- ✅ Tambah 13 modul baru: port_forward, scheduler, user_manager, iface_toggle, arp_scan, routing, queue_editor, wireless, fw_toggle, bulk_block, diff_viewer, auto_backup, ssh_runner
- ✅ `ui.py`: tambah `hdr()`, `dim()`, `bold()`, `MAGENTA`; `clr()` dual-mode (nama string atau ANSI code)
- ✅ Verifikasi: 28/28 modul import OK, semua punya `run(api)`
- ✅ Verifikasi: 35/35 file `.py` syntax OK

### v4.0 — 15 Modul
- ✅ Refactor dari `mikrotik_manager.py` monolitik ke struktur modular
- ✅ Fix: `str | None` → `Optional[str]` (Python 3.8+ compat)
- ✅ Fix: MikroTik API filter syntax, `/export` parsing, dead code removal
- ✅ Auto-discovery jaringan
- ✅ Session manager (simpan login)
- ✅ Spinner UI untuk operasi lama

---

*Dibuat dengan Antigravity AI · MikroTik Manager adalah project open-source untuk manajemen router MikroTik via terminal.*
