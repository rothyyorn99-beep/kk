# config.py
import json
import os
from threading import Lock
import sys
from pathlib import Path

# ----------------------------
# Configuration Settings
# ----------------------------
_config_lock = Lock()
_config_data = {}
_config_path = "config.json"
_skeleton_config = {
    "chromedriver_path": "",
    "max_concurrent": 3,
    "thread_delay": 5
}


# ----------------------------
# Create Skeleton Config
# ----------------------------
def _create_skeleton_config():
    """Create a skeleton config.json for user to fill out."""
    try:
        # Ensure directory exists
        config_dir = Path(_config_path).parent
        if config_dir != Path(".") and not config_dir.exists():
            config_dir.mkdir(parents=True, exist_ok=True)

        with open(_config_path, "w", encoding="utf-8") as f:
            json.dump(_skeleton_config, f, indent=4)
        print(f"[CONFIG] Created default config: {_config_path}")
        print("[CONFIG] Please edit it with ChromeDriver path before running again.")
    except Exception as e:
        print(f"[CONFIG] Failed to create config file: {e}")
    sys.exit(1)


# ----------------------------
# Validate Config
# ----------------------------
def _validate_config(data):
    """Validate required keys and types."""
    errors = []

    # Validate chromedriver_path
    if "chromedriver_path" not in data:
        errors.append("Missing 'chromedriver_path'")
    elif not isinstance(data["chromedriver_path"], str):
        errors.append("'chromedriver_path' must be a string")
    else:
        path = data["chromedriver_path"].strip()
        if path and not os.path.isfile(path):
            errors.append(f"ChromeDriver not found: {path}")

    # Validate max_concurrent
    if "max_concurrent" not in data:
        errors.append("Missing 'max_concurrent'")
    elif not isinstance(data["max_concurrent"], int) or data["max_concurrent"] <= 0:
        errors.append("'max_concurrent' must be a positive integer")

    # Validate thread_delay
    if "thread_delay" not in data:
        errors.append("Missing 'thread_delay'")
    elif not isinstance(data["thread_delay"], (int, float)) or data["thread_delay"] <= 0:
        errors.append("'thread_delay' must be a positive number")

    return errors


# ----------------------------
# Load Config
# ----------------------------
def load_config(path=None):
    """
    Load and validate config.json.
    Creates skeleton if missing.
    Exits on error.
    """
    global _config_data
    target_path = path or _config_path

    with _config_lock:
        if not os.path.exists(target_path):
            print(f"[CONFIG] Config file '{target_path}' not found.")
            _create_skeleton_config()

        try:
            with open(target_path, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
        except PermissionError:
            print(f"[CONFIG] Permission denied: {_config_path}")
            sys.exit(1)
        except json.JSONDecodeError as e:
            print(f"[CONFIG] Invalid JSON in config: {e}")
            sys.exit(1)
        except Exception as e:
            print(f"[CONFIG] Error reading config: {e}")
            sys.exit(1)

        validation_errors = _validate_config(raw_data)
        if validation_errors:
            print("[CONFIG] Configuration validation failed:")
            for err in validation_errors:
                print(f"  - {err}")
            print(f"[CONFIG] Please fix '{target_path}' and restart.")
            sys.exit(1)

        _config_data = raw_data
        print(f"[CONFIG] Successfully loaded config from {target_path}")
        return _config_data.copy()


# ----------------------------
# Get Config (Main Public API)
# ----------------------------
def get_config(key=None, default=None):
    """
    Get config value by key.
    - If key is None → returns full config copy
    - If key exists → returns value
    - If key missing and default provided → returns default
    - If key missing and no default → raises KeyError
    """
    with _config_lock:
        if key is None:
            return _config_data.copy()
        if key in _config_data:
            return _config_data[key]
        if default is not None:
            return default
        raise KeyError(f"Config key '{key}' is not set. Please configure it.")


# ----------------------------
# Set Config
# ----------------------------
def set_config(key, value, save_to_file=True):
    """
    Set a config value at runtime.
    Optionally save to file.
    """
    with _config_lock:
        _config_data[key] = value
        if save_to_file:
            try:
                with open(_config_path, "w", encoding="utf-8") as f:
                    json.dump(_config_data, f, indent=4)
                print(f"[CONFIG] Updated '{key}' in {_config_path}")
            except Exception as e:
                print(f"[CONFIG] Failed to save config: {e}")


# ----------------------------
# Auto-load on Import
# ----------------------------
load_config()