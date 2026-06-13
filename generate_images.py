"""Generate brand and screen reference SVG images for the web UI."""
from pathlib import Path

BRANDS = {
    "samsung": ("Samsung", "#1428A0"),
    "xiaomi": ("Xiaomi", "#FF6900"),
    "huawei": ("Huawei", "#CF0A2C"),
    "vivo": ("vivo", "#415FFF"),
    "oppo": ("OPPO", "#1A7849"),
    "oneplus": ("OnePlus", "#F5010C"),
    "realme": ("realme", "#F4C300"),
    "google": ("Pixel", "#4285F4"),
    "lg": ("LG", "#A50034"),
    "motorola": ("Moto", "#5C92FA"),
    "sony": ("Sony", "#111111"),
    "tecno": ("Tecno", "#0066CC"),
    "infinix": ("Infinix", "#00B050"),
    "itel": ("itel", "#E30613"),
    "nokia": ("Nokia", "#124191"),
    "asus": ("ASUS", "#00529B"),
    "htc": ("HTC", "#0BB5B0"),
    "lenovo": ("Lenovo", "#E2231A"),
    "generic": ("Android", "#3DDC84"),
}

SCREENS = {
    "google_verify": ("Google Verify", "#4285F4", "Sign in with Google account"),
    "setup_wizard": ("Setup Wizard", "#34A853", "Welcome / Wi-Fi setup"),
    "usb_debugging": ("USB Debug", "#FBBC04", "Allow USB debugging?"),
    "brand_account": ("Brand Lock", "#EA4335", "Manufacturer account"),
    "talkback": ("TalkBack", "#9C27B0", "Accessibility menu"),
    "fastboot": ("Fastboot", "#607D8B", "Bootloader mode"),
}


def main() -> None:
    base = Path(__file__).parent / "web" / "images"
    brands_dir = base / "brands"
    screens_dir = base / "screens"
    brands_dir.mkdir(parents=True, exist_ok=True)
    screens_dir.mkdir(parents=True, exist_ok=True)

    for bid, (label, color) in BRANDS.items():
        size = 16 if len(label) > 6 else 22
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" role="img">'
            f'<rect width="120" height="120" rx="24" fill="{color}"/>'
            f'<text x="60" y="68" text-anchor="middle" fill="white" '
            f'font-family="Segoe UI,Arial,sans-serif" font-size="{size}" font-weight="700">{label}</text>'
            f"</svg>"
        )
        (brands_dir / f"{bid}.svg").write_text(svg, encoding="utf-8")

    for sid, (title, color, sub) in SCREENS.items():
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 360" role="img">'
            f'<rect width="200" height="360" rx="20" fill="#1a2230" stroke="#243044" stroke-width="4"/>'
            f'<rect x="60" y="12" width="80" height="8" rx="4" fill="#243044"/>'
            f'<rect x="16" y="40" width="168" height="280" rx="12" fill="{color}" opacity="0.15"/>'
            f'<text x="100" y="120" text-anchor="middle" fill="{color}" '
            f'font-family="Segoe UI,Arial,sans-serif" font-size="16" font-weight="700">{title}</text>'
            f'<text x="100" y="150" text-anchor="middle" fill="#8b9bb4" '
            f'font-family="Segoe UI,Arial,sans-serif" font-size="11">{sub}</text>'
            f'<rect x="40" y="200" width="120" height="36" rx="8" fill="{color}" opacity="0.8"/>'
            f'<rect x="40" y="250" width="120" height="36" rx="8" fill="#243044"/>'
            f"</svg>"
        )
        (screens_dir / f"{sid}.svg").write_text(svg, encoding="utf-8")

    print(f"Generated {len(BRANDS)} brand + {len(SCREENS)} screen SVGs")


if __name__ == "__main__":
    main()
