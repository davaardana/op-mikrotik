# ============================================================
#  MikroTik RouterOS Configuration Script
#  Dibuat untuk jaringan rumah dengan ISP: ring.net.id
#  Modem upstream: GM220-S XPON @ 192.168.1.1
#  MikroTik IP (setelah dipasang): 192.168.88.1
#
#  TOPOLOGI:
#  Internet → GM220-S (192.168.1.1) → [LAN port]
#           → MikroTik ether1 (WAN/192.168.1.x)
#           → MikroTik ether2-5 / wlan (LAN/192.168.88.0/24)
#           → Perangkat rumah
#
#  CARA PAKAI:
#  1. Buka Winbox → Connect ke MikroTik
#  2. Klik New Terminal
#  3. Ketik: /import flash/mikrotik_config.rsc
#     ATAU copy-paste per bagian ke terminal
#
#  PERINGATAN: Script ini RESET konfigurasi ke factory
#              lalu terapkan ulang. BACKUP dulu!
# ============================================================

# ============================================================
# BAGIAN 0: RESET BERSIH (opsional, hapus '#' jika mau reset)
# ============================================================
# /system reset-configuration no-defaults=yes skip-backup=yes


# ============================================================
# BAGIAN 1: IDENTITAS ROUTER
# ============================================================
/system identity set name="MikroTik-Rumah"

/system clock set time-zone-name=Asia/Makassar

# NTP untuk sinkronisasi waktu otomatis
/system ntp client set enabled=yes
/system ntp client set servers=0.id.pool.ntp.org,1.id.pool.ntp.org


# ============================================================
# BAGIAN 2: INTERFACE - BRIDGE LAN
# ============================================================

# Hapus bridge lama jika ada
/interface bridge remove [find name=bridge-lan]

# Buat bridge untuk semua port LAN
/interface bridge add \
    name=bridge-lan \
    protocol-mode=rstp \
    comment="Bridge utama LAN rumah"

# Masukkan ether2 s/d ether5 ke bridge (ether1 = WAN ke modem)
/interface bridge port add interface=ether2 bridge=bridge-lan
/interface bridge port add interface=ether3 bridge=bridge-lan
/interface bridge port add interface=ether4 bridge=bridge-lan
/interface bridge port add interface=ether5 bridge=bridge-lan

# Jika ada port wlan1 (MikroTik dengan WiFi built-in)
# /interface bridge port add interface=wlan1 bridge=bridge-lan


# ============================================================
# BAGIAN 3: IP ADDRESS
# ============================================================

# WAN - ether1 ke modem GM220-S (akan dapat IP via DHCP dari 192.168.1.x)
/ip address remove [find interface=ether1]
# Biarkan DHCP client yang assign IP ke ether1 (lihat Bagian 5)

# LAN - bridge mendapat IP statis
/ip address remove [find interface=bridge-lan]
/ip address add \
    address=192.168.88.1/24 \
    interface=bridge-lan \
    comment="Gateway LAN rumah"


# ============================================================
# BAGIAN 4: DHCP SERVER (untuk perangkat di LAN)
# ============================================================

# Pool IP yang akan dibagikan ke perangkat
/ip pool remove [find name=dhcp-pool-lan]
/ip pool add \
    name=dhcp-pool-lan \
    ranges=192.168.88.10-192.168.88.200

# Hapus DHCP server lama
/ip dhcp-server remove [find interface=bridge-lan]

# Buat DHCP server baru
/ip dhcp-server add \
    name=dhcp-server-lan \
    interface=bridge-lan \
    address-pool=dhcp-pool-lan \
    lease-time=1d \
    enabled=yes \
    comment="DHCP Server LAN Rumah"

# Network info untuk DHCP (gateway, DNS, subnet)
/ip dhcp-server network remove [find address=192.168.88.0/24]
/ip dhcp-server network add \
    address=192.168.88.0/24 \
    gateway=192.168.88.1 \
    dns-server=1.1.1.1,9.9.9.9,8.8.8.8 \
    domain=lan.local \
    comment="Network LAN Rumah"


# ============================================================
# BAGIAN 5: DHCP CLIENT (WAN - ambil IP dari modem)
# ============================================================

/ip dhcp-client remove [find interface=ether1]
/ip dhcp-client add \
    interface=ether1 \
    disabled=no \
    add-default-route=yes \
    default-route-distance=1 \
    use-peer-dns=no \
    use-peer-ntp=no \
    comment="WAN DHCP dari GM220-S XPON"


# ============================================================
# BAGIAN 6: DNS
# ============================================================

/ip dns set \
    servers=1.1.1.1,9.9.9.9,8.8.8.8,1.0.0.1 \
    allow-remote-requests=yes \
    max-udp-packet-size=4096 \
    cache-size=4096KiB \
    cache-max-ttl=1d

# Flush DNS cache
/ip dns cache flush


# ============================================================
# BAGIAN 7: MASQUERADE / NAT (agar semua perangkat bisa internet)
# ============================================================

/ip firewall nat remove [find comment~"Masquerade"]

/ip firewall nat add \
    chain=srcnat \
    out-interface=ether1 \
    action=masquerade \
    comment="Masquerade WAN - Semua LAN ke internet"


# ============================================================
# BAGIAN 8: FIREWALL - FILTER (Keamanan Dasar)
# ============================================================

# Hapus semua rule filter lama
/ip firewall filter remove [find]

# --- INPUT CHAIN (ke router itu sendiri) ---

# Izinkan koneksi yang sudah established
/ip firewall filter add \
    chain=input \
    connection-state=established,related \
    action=accept \
    comment="Accept established/related"

# Drop koneksi invalid
/ip firewall filter add \
    chain=input \
    connection-state=invalid \
    action=drop \
    comment="Drop invalid connections"

# Izinkan ICMP (ping ke router)
/ip firewall filter add \
    chain=input \
    protocol=icmp \
    action=accept \
    comment="Accept ICMP ping"

# Izinkan akses dari LAN ke router (Winbox, SSH, web)
/ip firewall filter add \
    chain=input \
    in-interface=bridge-lan \
    action=accept \
    comment="Accept semua dari LAN"

# Drop semua input dari WAN yang tidak diminta
/ip firewall filter add \
    chain=input \
    in-interface=ether1 \
    action=drop \
    comment="Drop semua input dari WAN"

# --- FORWARD CHAIN (lewat router) ---

# Izinkan koneksi yang sudah established/related
/ip firewall filter add \
    chain=forward \
    connection-state=established,related \
    action=accept \
    comment="Accept established/related forward"

# Drop koneksi invalid di forward
/ip firewall filter add \
    chain=forward \
    connection-state=invalid \
    action=drop \
    comment="Drop invalid forward"

# Izinkan LAN ke WAN (akses internet)
/ip firewall filter add \
    chain=forward \
    in-interface=bridge-lan \
    out-interface=ether1 \
    action=accept \
    comment="LAN ke WAN - akses internet"

# Drop forward dari WAN ke LAN yang tidak diminta
/ip firewall filter add \
    chain=forward \
    in-interface=ether1 \
    action=drop \
    comment="Drop WAN ke LAN"


# ============================================================
# BAGIAN 9: FIREWALL - RAW (Anti DDoS & Port Scanner)
# ============================================================

/ip firewall raw remove [find]

# Drop paket dari WAN yang bukan unicast
/ip firewall raw add \
    chain=prerouting \
    in-interface=ether1 \
    dst-address-type=!unicast \
    action=drop \
    comment="Drop non-unicast dari WAN"

# Drop bogon / martian addresses dari WAN
/ip firewall raw add \
    chain=prerouting \
    in-interface=ether1 \
    src-address-list=bogon \
    action=drop \
    comment="Drop bogon addresses"

# Definisikan bogon address list
/ip firewall address-list remove [find list=bogon]
/ip firewall address-list add list=bogon address=0.0.0.0/8
/ip firewall address-list add list=bogon address=10.0.0.0/8
/ip firewall address-list add list=bogon address=100.64.0.0/10
/ip firewall address-list add list=bogon address=127.0.0.0/8
/ip firewall address-list add list=bogon address=169.254.0.0/16
/ip firewall address-list add list=bogon address=172.16.0.0/12
/ip firewall address-list add list=bogon address=192.0.0.0/24
/ip firewall address-list add list=bogon address=192.168.0.0/16
/ip firewall address-list add list=bogon address=198.18.0.0/15
/ip firewall address-list add list=bogon address=198.51.100.0/24
/ip firewall address-list add list=bogon address=203.0.113.0/24
/ip firewall address-list add list=bogon address=240.0.0.0/4
/ip firewall address-list add list=bogon address=255.255.255.255/32


# ============================================================
# BAGIAN 10: QoS - QUEUE TREE (Bandwidth Management)
# ============================================================
# Asumsi bandwidth internet: 20 Mbps download / 5 Mbps upload
# Sesuaikan angka ini dengan paket ISP Anda!

/queue type remove [find name~"pcq"]

# PCQ untuk download (per client)
/queue type add \
    name=pcq-download \
    kind=pcq \
    pcq-classifier=dst-address \
    pcq-rate=0 \
    pcq-limit=100KiB \
    pcq-burst-rate=0 \
    pcq-burst-threshold=0 \
    pcq-burst-time=10s \
    pcq-total-limit=2000KiB

# PCQ untuk upload (per client)
/queue type add \
    name=pcq-upload \
    kind=pcq \
    pcq-classifier=src-address \
    pcq-rate=0 \
    pcq-limit=100KiB \
    pcq-burst-rate=0 \
    pcq-burst-threshold=0 \
    pcq-burst-time=10s \
    pcq-total-limit=2000KiB

# Hapus queue lama
/queue simple remove [find]

# Queue utama: semua traffic LAN dibagi rata
/queue simple add \
    name="Queue-LAN-Total" \
    target=192.168.88.0/24 \
    max-limit=20M/5M \
    queue=pcq-download/pcq-upload \
    burst-limit=25M/7M \
    burst-threshold=15M/3M \
    burst-time=10s/10s \
    priority=1/1 \
    comment="Total bandwidth LAN 20Mbps down / 5Mbps up"


# ============================================================
# BAGIAN 11: MANGLE - Prioritas Traffic (QoS Lanjutan)
# ============================================================

/ip firewall mangle remove [find]

# Mark connection DNS - prioritas tinggi
/ip firewall mangle add \
    chain=prerouting \
    protocol=udp dst-port=53 \
    action=mark-connection new-connection-mark=dns-conn \
    passthrough=yes \
    comment="Mark DNS connections"

/ip firewall mangle add \
    chain=prerouting \
    connection-mark=dns-conn \
    action=mark-packet new-packet-mark=dns-packet \
    passthrough=no \
    comment="Mark DNS packets"

# Mark VoIP/Video call - prioritas tinggi  
/ip firewall mangle add \
    chain=prerouting \
    protocol=udp dst-port=3478-3480 \
    action=mark-connection new-connection-mark=voip-conn \
    passthrough=yes \
    comment="Mark VoIP/WebRTC connections"

/ip firewall mangle add \
    chain=prerouting \
    connection-mark=voip-conn \
    action=mark-packet new-packet-mark=voip-packet \
    passthrough=no \
    comment="Mark VoIP/WebRTC packets"

# Mark HTTP/HTTPS - prioritas normal
/ip firewall mangle add \
    chain=prerouting \
    protocol=tcp dst-port=80,443 \
    action=mark-connection new-connection-mark=web-conn \
    passthrough=yes \
    comment="Mark Web connections"

/ip firewall mangle add \
    chain=prerouting \
    connection-mark=web-conn \
    action=mark-packet new-packet-mark=web-packet \
    passthrough=no \
    comment="Mark Web packets"


# ============================================================
# BAGIAN 12: BLOKIR PERANGKAT (Contoh - sesuaikan MAC)
# ============================================================

# Address list untuk perangkat yang diblokir
/ip firewall address-list remove [find list=blocked-devices]

# Contoh blokir perangkat tertentu (ganti MAC-nya):
# /interface bridge filter add \
#     chain=forward \
#     src-mac-address=AA:BB:CC:DD:EE:FF/FF:FF:FF:FF:FF:FF \
#     action=drop \
#     comment="Blokir perangkat tidak dikenal"


# ============================================================
# BAGIAN 13: STATIC DHCP LEASE (IP tetap untuk perangkat)
# ============================================================
# Perangkat di jaringan lama (dari DHCP table modem):
# - OPPO-A38      → 192.168.88.11
# - OPPO-A3x      → 192.168.88.12
# - Redmi-Note-14 → 192.168.88.13
# - MacBook Apple → 192.168.88.14

# Contoh static lease (ganti MAC address sesuai perangkat nyata):
# /ip dhcp-server lease add \
#     address=192.168.88.11 \
#     mac-address=XX:XX:XX:XX:XX:XX \
#     server=dhcp-server-lan \
#     comment="OPPO-A38"
#
# /ip dhcp-server lease add \
#     address=192.168.88.14 \
#     mac-address=XX:XX:XX:XX:XX:XX \
#     server=dhcp-server-lan \
#     comment="MacBook Apple"


# ============================================================
# BAGIAN 14: MONITORING - NETWATCH (Ping otomatis ke internet)
# ============================================================

/tool netwatch remove [find]

/tool netwatch add \
    host=1.1.1.1 \
    interval=30s \
    timeout=5s \
    up-script="" \
    down-script=[:log warning "Internet DOWN - 1.1.1.1 tidak terjangkau!"] \
    comment="Monitor koneksi internet ke Cloudflare"

/tool netwatch add \
    host=8.8.8.8 \
    interval=60s \
    timeout=5s \
    up-script="" \
    down-script=[:log warning "Internet DOWN - 8.8.8.8 tidak terjangkau!"] \
    comment="Monitor koneksi internet ke Google DNS"


# ============================================================
# BAGIAN 15: LOGGING
# ============================================================

/system logging remove [find]

# Log standar ke memory
/system logging add topics=info,warning,error action=memory
/system logging add topics=firewall action=memory
/system logging add topics=dhcp action=memory


# ============================================================
# BAGIAN 16: KEAMANAN ROUTER
# ============================================================

# Ganti password admin (WAJIB ganti dari default!)
# /user set [find name=admin] password="GantiPasswordIni123!"

# Nonaktifkan service yang tidak dipakai
/ip service disable telnet
/ip service disable ftp
/ip service disable www
/ip service disable api-ssl

# Aktifkan dan batasi akses Winbox hanya dari LAN
/ip service enable winbox
/ip service set winbox address=192.168.88.0/24

# Aktifkan SSH (opsional, untuk remote)
/ip service enable ssh
/ip service set ssh address=192.168.88.0/24 port=22

# Aktifkan web UI hanya dari LAN
/ip service enable www-ssl
/ip service set www-ssl address=192.168.88.0/24

# Nonaktifkan neighbor discovery di WAN
/ip neighbor discovery-settings set discover-interface-list=LAN

# Buat interface list
/interface list add name=WAN
/interface list add name=LAN
/interface list member add interface=ether1 list=WAN
/interface list member add interface=bridge-lan list=LAN


# ============================================================
# BAGIAN 17: BANDWIDTH TEST SERVER (Opsional)
# ============================================================

/tool bandwidth-server set enabled=yes authenticate=no


# ============================================================
# BAGIAN 18: SNMP (Opsional - monitoring)
# ============================================================

/snmp set enabled=no


# ============================================================
# BAGIAN 19: GRAPH (Traffic monitoring di web browser)
# ============================================================

/tool graphing interface add interface=ether1 store-on-disk=yes
/tool graphing interface add interface=bridge-lan store-on-disk=yes
/tool graphing resource add store-on-disk=yes


# ============================================================
# BAGIAN 20: SCRIPT OTOMATIS - REBOOT MINGGUAN
# ============================================================

/system scheduler remove [find name~"reboot"]

/system scheduler add \
    name="weekly-reboot" \
    start-time=04:00:00 \
    interval=1w \
    on-event=/system reboot \
    policy=reboot \
    comment="Reboot otomatis tiap Minggu pagi jam 04:00"


# ============================================================
# SELESAI!
# ============================================================
:log info "======================================"
:log info " MikroTik Config berhasil diterapkan!"
:log info " Router: MikroTik-Rumah"
:log info " LAN: 192.168.88.0/24"  
:log info " Gateway: 192.168.88.1"
:log info " DNS: 1.1.1.1, 9.9.9.9, 8.8.8.8"
:log info "======================================"
:put "✅ Konfigurasi selesai! Silakan cek /log print"
