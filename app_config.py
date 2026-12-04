import sys
import json
import urllib.request
import urllib.error
from pathlib import Path

if getattr(sys, "frozen", False):
    ROOT_DIR = Path(sys.executable).resolve().parent
    if not (ROOT_DIR / "config.json").exists() and hasattr(sys, "_MEIPASS"):
        ROOT_DIR = Path(sys._MEIPASS)
else:
    ROOT_DIR = Path(__file__).resolve().parent

CONFIG_PATH = ROOT_DIR / "config.json"
VERSION_PATH = ROOT_DIR / "version.json"

DEFAULT_CONFIG = {
    "server_url": "C:\\Users\\alpha\\my-projects\\neema-shop",
    "update_source": "C:\\Users\\alpha\\my-projects\\neema-shop",
    "pwa_url": "",
    "sync_token": "neema_secret_token_789",
    "auto_sync": True,
    "sync_interval_minutes": 5,
    "app_name": "Neema Shop"
}

DEFAULT_VERSION = {
    "version": "1.0.0",
    "release_date": "2026-11-28",
    "whats_new": [
        "Initial stable release of Neema Shop Desktop"
    ]
}

def load_config() -> dict:
    """Loads configuration from config.json with fallback defaults."""
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                cfg = dict(DEFAULT_CONFIG)
                cfg.update(data)
                return cfg
        except Exception:
            pass
    return dict(DEFAULT_CONFIG)

def save_config(new_config: dict) -> bool:
    """Saves updated settings back to config.json."""
    try:
        current = load_config()
        current.update(new_config)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(current, f, indent=2)
        return True
    except Exception:
        return False

def load_version_info() -> dict:
    """Loads version and changelog information from version.json."""
    if VERSION_PATH.exists():
        try:
            with open(VERSION_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                ver = dict(DEFAULT_VERSION)
                ver.update(data)
                return ver
        except Exception:
            pass
    return dict(DEFAULT_VERSION)

def parse_semver(ver_str: str) -> tuple:
    """Converts a version string like '1.2.3' or 'v1.2.3' into a comparable tuple."""
    clean = ver_str.strip().lstrip("vV")
    parts = []
    for p in clean.split("."):
        try:
            parts.append(int(p))
        except ValueError:
            parts.append(0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)

def check_remote_update(server_url: str = None) -> dict:
    """
    Checks for software updates from either a local project folder (e.g. neema-shop)
    or a remote web server URL.
    """
    cfg = load_config()
    if not server_url:
        server_url = cfg.get("update_source") or cfg.get("server_url", "C:\\Users\\alpha\\my-projects\\neema-shop")
    
    local_info = load_version_info()
    local_ver = local_info.get("version", "1.0.0")

    result = {
        "available": False,
        "local_version": local_ver,
        "remote_version": local_ver,
        "whats_new": local_info.get("whats_new", []),
        "release_date": local_info.get("release_date", ""),
        "source_type": "local_folder",
        "source_path": str(server_url),
        "download_url": "",
        "error": None
    }

    # 1. Check if server_url is a local folder or file path
    is_http = str(server_url).strip().lower().startswith("http://") or str(server_url).strip().lower().startswith("https://")
    
    candidate_path = Path(str(server_url).strip())
    if not is_http and (candidate_path.exists() or Path("C:/Users/alpha/my-projects/neema-shop").exists()):
        target_dir = candidate_path if candidate_path.exists() and candidate_path.is_dir() else Path("C:/Users/alpha/my-projects/neema-shop")
        target_version_file = target_dir / "version.json"
        if target_version_file.exists():
            try:
                with open(target_version_file, "r", encoding="utf-8") as f:
                    remote_data = json.load(f)
                remote_ver = remote_data.get("version", local_ver)
                result["remote_version"] = remote_ver
                result["whats_new"] = remote_data.get("whats_new", local_info.get("whats_new", []))
                result["release_date"] = remote_data.get("release_date", "")
                result["source_type"] = "local_folder"
                result["source_path"] = str(target_dir)

                if parse_semver(remote_ver) > parse_semver(local_ver):
                    result["available"] = True
                else:
                    result["available"] = False
                return result
            except Exception as e:
                result["error"] = f"Failed to read local version: {e}"
                return result

    # 2. If it's an HTTP/HTTPS URL
    if is_http:
        url = server_url.rstrip("/") + "/api/version"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "NeemaShopDesktop/1.0"})
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                if resp.status == 200:
                    remote_data = json.loads(resp.read().decode("utf-8"))
                    remote_ver = remote_data.get("version", local_ver)
                    result["remote_version"] = remote_ver
                    result["whats_new"] = remote_data.get("whats_new", local_info.get("whats_new", []))
                    result["release_date"] = remote_data.get("release_date", "")
                    result["download_url"] = remote_data.get("download_url", "")
                    result["source_type"] = "remote_http"

                    if parse_semver(remote_ver) > parse_semver(local_ver):
                        result["available"] = True
                    else:
                        result["available"] = False
                    return result
                else:
                    result["error"] = f"HTTP {resp.status}"
        except Exception as e:
            # Check if local fallback project directory exists
            fallback_dir = Path("C:/Users/alpha/my-projects/neema-shop")
            if fallback_dir.exists() and (fallback_dir / "version.json").exists():
                try:
                    with open(fallback_dir / "version.json", "r", encoding="utf-8") as f:
                        remote_data = json.load(f)
                    remote_ver = remote_data.get("version", local_ver)
                    result["remote_version"] = remote_ver
                    result["whats_new"] = remote_data.get("whats_new", local_info.get("whats_new", []))
                    result["release_date"] = remote_data.get("release_date", "")
                    result["source_type"] = "local_folder"
                    result["source_path"] = str(fallback_dir)
                    result["available"] = parse_semver(remote_ver) > parse_semver(local_ver)
                    return result
                except Exception:
                    pass
            result["error"] = f"Could not reach update server ({e})."

    return result
