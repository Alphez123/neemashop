#!/usr/bin/env python3
"""
Neema Shop Windows Desktop Distribution Builder
Compiles the application into a standalone Windows binary (no Python required on target machine)
and creates a ready-to-send ZIP archive for instant client distribution.
"""

import os
import sys
import shutil
import zipfile
import subprocess
from pathlib import Path
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent
DIST_DIR = ROOT_DIR / "dist"
BUILD_DIR = ROOT_DIR / "build"
OUTPUT_APP_DIR = DIST_DIR / "NeemaShop"
VERSION_FILE = ROOT_DIR / "version.json"
CONFIG_FILE = ROOT_DIR / "config.json"
PWA_LOGO = ROOT_DIR / "pwa" / "static" / "icons" / "logo.png"
ICON_FILE = ROOT_DIR / "data" / "app_icon.ico"

def log(msg, color="36"):
    print(f"\033[{color}m{msg}\033[0m")

def get_version():
    try:
        import json
        with open(VERSION_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("version", "1.0.0")
    except Exception:
        return "1.0.0"

def stop_running_instances():
    log("[*] Terminating any running NeemaShop instances to unlock binaries...", "34")
    try:
        subprocess.run(["taskkill", "/F", "/IM", "NeemaShop.exe", "/T"], capture_output=True)
    except Exception:
        pass

def generate_icon():
    log("[1/5] Generating multi-resolution Windows .ico...", "34")
    if PWA_LOGO.exists():
        ICON_FILE.parent.mkdir(exist_ok=True)
        img = Image.open(PWA_LOGO)
        img.save(
            ICON_FILE,
            format="ICO",
            sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
        )
        log(f"      ✓ Generated: {ICON_FILE.name}", "32")
    else:
        log("      ⚠️ Logo file not found, skipping icon generation.", "33")

def run_pyinstaller():
    log("[2/5] Running PyInstaller build with NeemaShop.spec...", "34")
    spec_file = ROOT_DIR / "NeemaShop.spec"
    if not spec_file.exists():
        log("      ❌ NeemaShop.spec not found!", "31")
        sys.exit(1)

    cmd = [
        sys.executable,
        "-m", "PyInstaller",
        "--noconfirm",
        str(spec_file)
    ]
    res = subprocess.run(cmd, cwd=str(ROOT_DIR))
    if res.returncode != 0:
        log("      ❌ PyInstaller build failed!", "31")
        sys.exit(res.returncode)
    log("      ✓ PyInstaller build finished successfully.", "32")

def copy_config_files():
    log("[3/5] Verifying external config and version files in dist...", "34")
    for f in [CONFIG_FILE, VERSION_FILE]:
        if f.exists():
            target = OUTPUT_APP_DIR / f.name
            shutil.copy2(f, target)
            log(f"      ✓ Placed {f.name} into distribution directory", "32")

    # Ensure a fresh data directory exists
    data_target = OUTPUT_APP_DIR / "data"
    data_target.mkdir(exist_ok=True)
    splash_logo = ROOT_DIR / "data" / "logo_splash.png"
    if splash_logo.exists():
        shutil.copy2(splash_logo, data_target / "logo_splash.png")

    app_ico = ROOT_DIR / "data" / "app_icon.ico"
    if app_ico.exists():
        shutil.copy2(app_ico, data_target / "app_icon.ico")

    pwa_icons_target = OUTPUT_APP_DIR / "pwa" / "static" / "icons"
    pwa_icons_target.mkdir(parents=True, exist_ok=True)
    if PWA_LOGO.exists():
        shutil.copy2(PWA_LOGO, pwa_icons_target / "logo.png")

    # Always preserve and copy active store database (sales, purchases, inventory)
    db_src = ROOT_DIR / "data" / "neema_shop.db"
    if db_src.exists():
        shutil.copy2(db_src, data_target / "neema_shop.db")
        log(f"      ✓ Included active store database ({db_src.name})", "32")
        # Defensive schema verification
        try:
            import sqlite3
            con = sqlite3.connect(data_target / "neema_shop.db")
            sales_cnt = con.execute("SELECT COUNT(*) FROM daily_sales").fetchone()[0]
            con.close()
            log(f"      ✓ Verified standalone DB: {sales_cnt} daily sales intact", "32")
        except Exception as ex:
            log(f"      ⚠️ DB verification note: {ex}", "33")

    sync_cfg = ROOT_DIR / "data" / "sync_settings.json"
    if sync_cfg.exists():
        shutil.copy2(sync_cfg, data_target / "sync_settings.json")

def create_dist_zip(version: str):
    log("[4/5] Packaging into ready-to-send ZIP archive...", "34")
    zip_filename = f"NeemaShop-Windows-v{version}.zip"
    zip_path = DIST_DIR / zip_filename

    if zip_path.exists():
        zip_path.unlink()

    total_files = 0
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zipf:
        for root, _, files in os.walk(OUTPUT_APP_DIR):
            for file in files:
                # Do not package transient sqlite journals
                if file.endswith("-journal") or file.endswith("-wal") or file.endswith("-shm"):
                    continue
                file_path = Path(root) / file
                archive_name = Path("NeemaShop") / file_path.relative_to(OUTPUT_APP_DIR)
                zipf.write(file_path, arcname=str(archive_name))
                total_files += 1

    size_mb = zip_path.stat().st_size / (1024 * 1024)
    log(f"      ✓ Created distributable archive: {zip_filename} ({size_mb:.1f} MB, {total_files} files)", "32")
    return zip_path

def main():
    print("=" * 65)
    log("       🛍️   NEEMA SHOP STANDALONE WINDOWS BUILDER", "32")
    print("=" * 65)

    version = get_version()
    log(f"[*] Target Release Version: v{version}", "35")

    stop_running_instances()
    generate_icon()
    run_pyinstaller()
    copy_config_files()
    zip_path = create_dist_zip(version)

    print("=" * 65)
    log("[5/5] BUILD COMPLETED SUCCESSFULLY! 🎉", "32")
    print("=" * 65)
    print(f"📁 Extracted Standalone App : {OUTPUT_APP_DIR}\\NeemaShop.exe")
    print(f"📦 Ready-to-Send ZIP Package: {zip_path}")
    print()
    log("HOW TO SEND TO USERS:", "33")
    print("1. Send the file:")
    print(f"   -> {zip_path.name}")
    print("   (via WhatsApp, Telegram, Google Drive, Email, or USB drive)")
    print()
    print("2. The recipient simply extracts the ZIP file and double-clicks:")
    print("   -> NeemaShop.exe")
    print("   (No Python, Node.js, or command line required on their machine!)")
    print("=" * 65)

if __name__ == "__main__":
    main()
