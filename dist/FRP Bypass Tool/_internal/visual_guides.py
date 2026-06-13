"""
Visual guides and screen-help data for the web UI.
Reference images are SVG illustrations in web/images/.
"""

from typing import Any, Dict, List, Optional

# Universal FRP screen types (reference images for comparison)
COMMON_SCREENS: List[Dict[str, str]] = [
    {
        "id": "google_verify",
        "title": "Google Account Verification",
        "description": "Phone asks to sign in with a previous Google account after reset.",
        "image": "/images/screens/google_verify.svg",
    },
    {
        "id": "setup_wizard",
        "title": "Android Setup Wizard",
        "description": "Welcome / language / Wi‑Fi setup screens during initial configuration.",
        "image": "/images/screens/setup_wizard.svg",
    },
    {
        "id": "usb_debugging",
        "title": "USB Debugging Prompt",
        "description": "Allow USB debugging? dialog with RSA fingerprint on the phone.",
        "image": "/images/screens/usb_debugging.svg",
    },
    {
        "id": "brand_account",
        "title": "Brand Account Lock",
        "description": "Samsung, Mi, Huawei, OPPO, or other manufacturer account verification.",
        "image": "/images/screens/brand_account.svg",
    },
    {
        "id": "talkback",
        "title": "TalkBack / Accessibility Screen",
        "description": "Emergency call or accessibility menu visible on lock/setup screen.",
        "image": "/images/screens/talkback.svg",
    },
    {
        "id": "fastboot",
        "title": "Fastboot / Bootloader Mode",
        "description": "Bootloader screen showing product name, locked/unlocked state.",
        "image": "/images/screens/fastboot.svg",
    },
]

# Per-brand, per-screen-type help guidance
SCREEN_HELP: Dict[str, Dict[str, Dict[str, Any]]] = {
    "samsung": {
        "google_verify": {
            "summary": "Samsung Google FRP lock — try TalkBack or dialer code bypass first.",
            "steps": [
                "On welcome screen, connect to Wi‑Fi.",
                "Tap emergency call, enter *#0*# or use TalkBack to open Settings.",
                "Enable USB debugging if possible, then run ADB Bypass.",
                "If blocked on Android 14+, see EDL/test point methods.",
            ],
            "recommended_method": "TalkBack Exploit",
            "recommended_action": "manual",
        },
        "brand_account": {
            "summary": "Samsung Knox / account lock may need ADB or combination firmware.",
            "steps": [
                "Try dialer codes: *#0*#, *#011# on emergency dialer.",
                "If USB debugging is on, run ADB Bypass to remove Knox packages.",
                "Otherwise use SamFW / combination firmware method.",
            ],
            "recommended_method": "ADB + Dialer Codes",
            "recommended_action": "adb",
        },
        "usb_debugging": {
            "summary": "Accept the prompt, then ADB Bypass can run.",
            "steps": ["Tap Allow on the phone.", "Check Always allow from this computer.", "Click Refresh in the tool — status should show ADB Authorized."],
            "recommended_method": "ADB + Dialer Codes",
            "recommended_action": "adb",
        },
        "fastboot": {
            "summary": "Device in fastboot — use Fastboot Bypass if bootloader is unlocked.",
            "steps": ["Verify bootloader unlock status.", "Run Fastboot Bypass from Actions.", "Device will reboot after erase frp."],
            "recommended_method": "Fastboot FRP Erase",
            "recommended_action": "fastboot",
        },
    },
    "xiaomi": {
        "google_verify": {
            "summary": "Xiaomi Google FRP — TalkBack or Mi account removal via ADB.",
            "steps": [
                "Try TalkBack exploit from emergency call screen.",
                "If USB debugging enabled, run ADB Bypass to remove Mi Account packages.",
                "MIUI 14+ may need EDL mode for locked devices.",
            ],
            "recommended_method": "TalkBack + Settings",
            "recommended_action": "manual",
        },
        "brand_account": {
            "summary": "Mi Account lock — remove find device and account packages via ADB.",
            "steps": [
                "Enable USB debugging through settings exploit if needed.",
                "Run ADB Bypass for Xiaomi profile.",
                "If Mi Account persists, try fastboot erase (unlocked BL) or EDL.",
            ],
            "recommended_method": "ADB + Package Remove",
            "recommended_action": "adb",
        },
        "fastboot": {
            "summary": "Xiaomi fastboot — erase frp if bootloader unlocked.",
            "steps": ["Run Fastboot Bypass.", "If locked, unlock bootloader via Mi Unlock tool first."],
            "recommended_method": "Fastboot FRP Erase",
            "recommended_action": "fastboot",
        },
    },
    "google": {
        "google_verify": {
            "summary": "Pixel Google FRP — TalkBack exploit or fastboot erase if BL unlocked.",
            "steps": [
                "Try emergency call → TalkBack → open browser/settings.",
                "If in fastboot with unlocked bootloader, use Fastboot Bypass.",
            ],
            "recommended_method": "TalkBack Exploit",
            "recommended_action": "manual",
        },
        "fastboot": {
            "summary": "Pixel in fastboot — fastest path is fastboot erase frp.",
            "steps": ["Run Fastboot Bypass immediately if bootloader unlocked."],
            "recommended_method": "Fastboot FRP Erase",
            "recommended_action": "fastboot",
        },
    },
    "generic": {
        "google_verify": {
            "summary": "Standard Google FRP — enable USB debugging then ADB provisioning.",
            "steps": [
                "Use TalkBack or OTG mouse to reach Settings.",
                "Enable Developer Options and USB debugging.",
                "Run ADB Bypass with Generic profile.",
            ],
            "recommended_method": "ADB Provisioning",
            "recommended_action": "adb",
        },
        "setup_wizard": {
            "summary": "Stuck on setup wizard — bypass provisioning flags via ADB.",
            "steps": ["Get USB debugging enabled.", "Run ADB Bypass.", "Reboot device."],
            "recommended_method": "ADB Provisioning",
            "recommended_action": "adb",
        },
        "usb_debugging": {
            "summary": "Authorize USB debugging, then run bypass.",
            "steps": ["Tap Allow on device.", "Run ADB Bypass."],
            "recommended_method": "ADB Provisioning",
            "recommended_action": "adb",
        },
        "fastboot": {
            "summary": "Generic fastboot FRP erase.",
            "steps": ["Run Fastboot Bypass if bootloader unlocked."],
            "recommended_method": "Fastboot FRP Erase",
            "recommended_action": "fastboot",
        },
    },
}

# Fallback help for any brand/screen combo
DEFAULT_SCREEN_HELP: Dict[str, Dict[str, Any]] = {
    "google_verify": {
        "summary": "Google account verification after reset — need USB debugging or manual exploit.",
        "steps": [
            "Identify your phone brand and select the matching profile.",
            "Try TalkBack, emergency dialer, or OTG mouse to reach Settings.",
            "Enable USB debugging, then run ADB Bypass.",
        ],
        "recommended_method": "See Manual Methods",
        "recommended_action": "manual",
    },
    "brand_account": {
        "summary": "Manufacturer account lock — brand-specific ADB package removal.",
        "steps": [
            "Select your exact brand in the dropdown.",
            "Enable USB debugging if possible.",
            "Run ADB Bypass for that brand.",
        ],
        "recommended_method": "ADB + Package Remove",
        "recommended_action": "adb",
    },
    "setup_wizard": {
        "summary": "Setup wizard lock — bypass via ADB provisioning flags.",
        "steps": ["Reach Settings and enable USB debugging.", "Run ADB Bypass."],
        "recommended_method": "ADB Provisioning",
        "recommended_action": "adb",
    },
    "usb_debugging": {
        "summary": "Accept USB debugging authorization on the phone.",
        "steps": ["Tap Allow.", "Refresh device status in this tool."],
        "recommended_method": "ADB Bypass",
        "recommended_action": "adb",
    },
    "talkback": {
        "summary": "Use TalkBack to navigate to Settings from the lock screen.",
        "steps": [
            "Enable TalkBack from accessibility on emergency call screen.",
            "Use gestures to open Settings or browser.",
            "Enable USB debugging.",
        ],
        "recommended_method": "TalkBack Exploit",
        "recommended_action": "manual",
    },
    "fastboot": {
        "summary": "Device in bootloader/fastboot mode.",
        "steps": ["Run Fastboot Bypass if bootloader is unlocked."],
        "recommended_method": "Fastboot FRP Erase",
        "recommended_action": "fastboot",
    },
}


def get_brand_logo_url(brand_id: str) -> str:
    """Return web path to brand logo SVG."""
    return f"/images/brands/{brand_id}.svg"


def get_screen_help(brand_id: str, screen_id: str) -> Dict[str, Any]:
    """Return guidance for a brand + screen type combination."""
    brand_help = SCREEN_HELP.get(brand_id, {})
    help_data = brand_help.get(screen_id) or DEFAULT_SCREEN_HELP.get(screen_id)
    screen_ref = next((s for s in COMMON_SCREENS if s["id"] == screen_id), None)

    if not help_data:
        return {
            "screen_id": screen_id,
            "summary": "Select a screen type that matches your device, or describe your situation in Manual Methods.",
            "steps": ["Open Show Manual Methods for detailed brand-specific instructions."],
            "recommended_method": None,
            "recommended_action": "manual",
            "reference": screen_ref,
        }

    return {
        "screen_id": screen_id,
        "brand_id": brand_id,
        **help_data,
        "reference": screen_ref,
    }


def get_brand_visuals(brand_id: str) -> Dict[str, Any]:
    """Return logo and applicable screen references for a brand."""
    return {
        "logo": get_brand_logo_url(brand_id),
        "screens": COMMON_SCREENS,
    }
