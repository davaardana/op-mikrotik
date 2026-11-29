# mikrotik/modules/__init__.py
# Eksplisit export semua modul agar import di main.py berjalan konsisten
from . import (
    # ─── Modul Inti (1–15) ─────────────────────────────────────────
    system_info,
    devices,
    bandwidth,
    block,
    static_lease,
    deploy,
    backup,
    ping,
    watchdog,
    logs,
    firewall,
    wan_status,
    dns,
    speedtest,
    password,
    # ─── Modul Tambahan (16–28) ────────────────────────────────────
    port_forward,
    scheduler,
    user_manager,
    iface_toggle,
    arp_scan,
    routing,
    queue_editor,
    wireless,
    fw_toggle,
    bulk_block,
    diff_viewer,
    auto_backup,
    ssh_runner,
    traffic_report,
    net_config,
)

__all__ = [
    # Inti
    "system_info", "devices", "bandwidth", "block", "static_lease",
    "deploy", "backup", "ping", "watchdog", "logs", "firewall",
    "wan_status", "dns", "speedtest", "password",
    # Tambahan
    "port_forward", "scheduler", "user_manager", "iface_toggle",
    "arp_scan", "routing", "queue_editor", "wireless", "fw_toggle",
    "bulk_block", "diff_viewer", "auto_backup", "ssh_runner",
    "traffic_report", "net_config",
]
