"""
routing.py — Menu [21] Routing Table Viewer
Tampilkan semua route dari /ip/route/print dengan warna dan summary.
"""
from ..ui import clr, C, section, ok, warn, err, info, run_with_spinner


def _parse_limit(val):
    """Parse max-limit string ke Mbps display."""
    if not val:
        return "?"
    val = val.upper()
    if val.endswith("M"):
        return val
    if val.endswith("K"):
        try:
            return f"{int(val[:-1]) / 1000:.1f}M"
        except Exception:
            return val
    if val.endswith("G"):
        return val
    return val


def _detect_route_type(route: dict) -> str:
    """Deteksi tipe route dari atribut MikroTik."""
    comment = route.get("comment", "").lower()
    # MikroTik routing-mark / protocol
    if route.get("bgp-as-path") is not None or "bgp" in comment:
        return "bgp"
    if "ospf" in comment:
        return "ospf"
    # dynamic flag
    flags = route.get("flags", "")
    if "C" in flags or route.get("type") == "connected":
        return "connected"
    if "D" in flags or route.get("dhcp-gateway") or "dhcp" in comment:
        return "dhcp"
    if route.get("gateway", "") == "" and route.get("type") == "connected":
        return "connected"
    # check routing-mark / distance
    dist = route.get("distance", "1")
    try:
        if int(dist) == 0:
            return "connected"
    except Exception:
        pass
    return "static"


def _colorize_row(dst: str, is_active: bool, route_type: str) -> str:
    """Return color string for a route row."""
    if not is_active:
        return C.DIM
    if dst == "0.0.0.0/0":
        return C.YELLOW + C.BOLD
    if route_type == "connected":
        return C.GREEN
    return C.WHITE


def run(api):
    section("Routing Table Viewer [21]")

    try:
        routes = run_with_spinner("Mengambil routing table...", lambda: api.cmd("/ip/route/print"))
    except Exception as e:
        err(f"Gagal mengambil routing table: {e}")
        return

    if not routes:
        warn("Tidak ada route yang ditemukan.")
        return

    total = len(routes)
    active_count = 0
    inactive_count = 0

    # Header tabel
    print()
    header_line = (
        f"{'No':>3}  "
        f"{'Dst-Address':<20} "
        f"{'Gateway':<17} "
        f"{'Interface':<15} "
        f"{'Dist':>4} "
        f"{'Type':<10} "
        f"{'Status':<10}"
    )
    print(clr(header_line, C.BOLD + C.CYAN))
    print(clr("─" * 90, C.DIM))

    for idx, route in enumerate(routes, start=1):
        dst = route.get("dst-address", "?")
        gateway = route.get("gateway", "-")
        interface = route.get("interface", route.get("gateway-interface", "-"))
        distance = route.get("distance", "-")
        # Active: MikroTik menandai dengan flag "A" atau field active
        flags = route.get("flags", "")
        is_active = (
            route.get("active") in ("true", True, "yes")
            or "A" in flags
        )
        # fallback: jika tidak ada field active, asumsikan active
        if "active" not in route and "flags" not in route:
            is_active = True

        if is_active:
            active_count += 1
        else:
            inactive_count += 1

        route_type = _detect_route_type(route)
        color = _colorize_row(dst, is_active, route_type)
        status_str = "active" if is_active else "inactive"

        row = (
            f"{idx:>3}  "
            f"{dst:<20} "
            f"{gateway:<17} "
            f"{interface:<15} "
            f"{distance:>4} "
            f"{route_type:<10} "
            f"{status_str:<10}"
        )
        print(clr(row, color))

    # Summary
    print(clr("─" * 90, C.DIM))
    print()
    print(
        f"  {clr('Total:', C.BOLD)} {total} routes  |  "
        f"{clr(str(active_count) + ' active', C.GREEN)}  |  "
        f"{clr(str(inactive_count) + ' inactive', C.DIM)}"
    )

    # Legenda warna
    print()
    print(clr("  Legenda:", C.DIM))
    print(f"    {clr('■', C.YELLOW + C.BOLD)} Default route (0.0.0.0/0)  "
          f"{clr('■', C.GREEN)} Connected  "
          f"{clr('■', C.DIM)} Inactive")
    print()
