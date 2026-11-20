# 🚀 Net-Boost Pro: Panduan & Dokumentasi Optimasi Jaringan

Selamat datang di dokumentasi **Net-Boost Pro (macOS Core Engine v2.0)**. 
Dokumen ini menjelaskan latar belakang optimasi jaringan rumah Anda, apa saja yang diubah di modem maupun di Mac lokal, serta cara pengoperasian script optimizer secara lengkap.

---

## 📌 1. Tentang Apa Proyek Ini?

Awalnya, jaringan internet di rumah Anda mengalami **latensi tinggi (avg 43.6 ms)** dan **jitter yang tidak stabil (hingga 98.9 ms)** saat digunakan bersama oleh berbagai perangkat (HP, laptop, Smart TV).

Proyek ini bertujuan untuk:
1. **Mengoptimalkan Modem/ONT Fiber (GM220-S XPON) di `192.168.1.1`** agar seluruh perangkat satu rumah (keluarga) otomatis menikmati internet yang lebih cepat, adil, dan stabil.
2. **Mengoptimalkan Buffer & Stack Jaringan di macOS lokal** melalui codingan Python (`network_optimizer.py`) agar koneksi minim jitter, bebas packet loss, dan tidak mudah lag saat multitasking atau gaming.

---

## 🏠 2. Optimasi yang Sudah Diterapkan di Modem (Satu Rumah)

Semua perangkat yang terhubung ke WiFi rumah (**LENTAYA**) kini otomatis menikmati pengaturan berikut:

| Lokasi Setting | Nilai Awal | Nilai Baru | Manfaat Nyata |
| :--- | :--- | :--- | :--- |
| **DHCP Server DNS** | `192.168.1.1` (lambat) | `1.1.1.1`, `1.0.0.1`, `8.8.8.8` | Semua HP/device langsung diarahkan ke server DNS Cloudflare & Google yang responsif tanpa antre di modem. |
| **WLAN Radio Channel** | Channel `11` | **Channel `6`** | Menghindari tumpang-tindih (interferensi) frekuensi dari WiFi tetangga di sekitar. |
| **WLAN Bandwidth** | `20MHz` | **`40MHz`** | Jalur data radio WiFi dibuka 2x lebih lebar untuk kecepatan transfer lebih tinggi. |
| **WLAN Encryption** | `TKIP + AES` | **Murni `AES`** | Membuang enkripsi TKIP lawas yang memperlambat throughput WiFi standar 802.11n. |
| **QoS (Quality of Service)**| Disabled | **Enabled** | Mengatur antrean traffic agar satu orang streaming/download tidak membuat pengguna lain lag. |

---

## 💻 3. Fitur Script Python Lokal (`network_optimizer.py`)

File script Python [network_optimizer.py](file:///Users/apple/Desktop/op-mikrotik/network_optimizer.py) dirancang khusus untuk macOS dengan teknologi:
1. **Asynchronous Multi-Probe**: Menguji latensi 8 DNS publik secara paralel hanya dalam hitungan detik.
2. **Radar Spektrum WiFi Native**: Memindai kepadatan sinyal WiFi sekitar secara native tanpa memerlukan tool tambahan.
3. **Kernel TCP/IP Safe Tuning**: Menyesuaikan buffer MSS, Window Scaling, dan Delayed ACK macOS agar transmisi paket super lancar tanpa memutus koneksi internet.
4. **Proteksi & Safe Mode**: Tidak lagi menyentuh rute routing table atau filter blackhole yang berpotensi memutus sambungan.

---

## 🛠️ 4. Cara Penggunaan & 4 Mode Eksekusi

Buka aplikasi **Terminal** di Mac Anda, arahkan ke folder proyek:
```bash
cd ~/Desktop/op-mikrotik
```

Pilih salah satu dari **4 mode** berikut sesuai kebutuhan:

### 🌟 Mode 1: Optimasi Lengkap (Rekomendasi)
Menjalankan benchmark DNS otomatis, memindai radar WiFi sekitar, mengoptimalkan TCP/IP stack kernel, dan memverifikasi kesehatan latensi jaringan.
```bash
python3 network_optimizer.py
```
> *Catatan:* Script akan meminta password admin Mac (saat mengetik, karakter tidak terlihat di layar demi keamanan, ketik password lalu tekan Enter).

---

### 🔍 Mode 2: Dry-Run (Hanya Simulasi / Cek Kondisi)
Menganalisis performa jaringan, menguji DNS tercepat, dan membaca beban channel WiFi tetangga **tanpa mengubah pengaturan sistem apa pun**.
```bash
python3 network_optimizer.py --dry-run
```
> *Kapan digunakan?* Sangat cocok jika Anda hanya ingin memantau kondisi jaringan tanpa izin `sudo`.

---

### ↺ Mode 3: Rollback / Restore ke Default Pabrik macOS
Mengembalikan seluruh pengaturan Mac (DNS, MTU 1500, IPv6 Otomatis, dan TCP kernel) ke setelan standar bawaan Apple seperti semula.
```bash
python3 network_optimizer.py --restore
```
> *Kapan digunakan?* Jalankan mode ini jika Anda membawa Mac ke luar rumah (misal ke kafe, kantor, atau kampus) dan ingin Mac menggunakan setelan otomatis jaringan publik tersebut.

---

### ⚡ Mode 4: Optimasi DNS Saja
Hanya mencari 3 DNS publik tercepat dan menerapkannya ke Wi-Fi tanpa menyentuh pengaturan MTU atau kernel sistem.
```bash
python3 network_optimizer.py --dns-only
```

---

## 📊 5. Hasil Sebelum vs Sesudah Optimasi

| Parameter | Sebelum Optimasi | Sesudah Optimasi | Status Peningkatan |
| :--- | :--- | :--- | :--- |
| **Ping Gateway Router** | 8.2 ms (Jitter 10.9 ms) | **3.6 ms (Jitter 0.25 ms)** | 🚀 **Jauh Lebih Stabil** |
| **Ping Cloudflare DNS** | 43.6 ms | **8.2 ms** | 🚀 **5x Lebih Cepat** |
| **Packet Loss** | Ada fluktuasi | **0.0%** | 🟢 **Sempurna** |
| **Konektivitas Rumah** | Antrean DNS di router | **Direct Public Anycast** | 🟢 **Semua Gadget Lancar** |

---
*Dibuat untuk pengelolaan jaringan lokal di op-mikrotik.*
