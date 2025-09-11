# chromedriver_utils.py
import json
import urllib.request
import ssl
import zipfile
import os
import sys
import struct
from pathlib import Path
import subprocess
import re

def download_chromedriver(status_callback=None):
    """Download latest ChromeDriver and return the path or None if failed."""
    try:
        if status_callback:
            status_callback("🔍 Detecting Chrome version...", "orange")

        chrome_version = get_chrome_version()
        if not chrome_version:
            if status_callback:
                status_callback("❌ Chrome not found", "red")
            return None

        milestone = chrome_version.split('.')[0]
        if status_callback:
            status_callback(f"🟢 Chrome v{milestone} detected", "gray")

        api_url = "https://googlechromelabs.github.io/chrome-for-testing/latest-versions-per-milestone-with-downloads.json"
        try:
            req = urllib.request.Request(api_url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=15) as r:
                data = json.loads(r.read().decode())
        except Exception as e:
            if status_callback:
                status_callback("❌ Failed to fetch version data", "red")
            print(f"[chromedriver_utils] API fetch error: {e}")
            return None

        if milestone not in data["milestones"]:
            if status_callback:
                status_callback(f"❌ No driver for v{milestone}", "red")
            return None

        downloads = data["milestones"][milestone]["downloads"]["chromedriver"]

        # Determine platform
        if os.name == "nt":
            platform = "win64" if struct.calcsize("P") * 8 == 64 else "win32"
        elif sys.platform == "darwin":
            import platform as platform_module
            platform = "mac-arm64" if platform_module.machine() == "arm64" else "mac-x64"
        else:
            platform = "linux64"

        download_url = None
        for asset in downloads:
            if platform in asset["platform"]:
                download_url = asset["url"]
                break

        if not download_url:
            if status_callback:
                status_callback("❌ No matching platform", "red")
            return None

        if status_callback:
            status_callback("⬇️ Downloading...", "orange")

        # Create drivers folder
        extract_path = Path("drivers")
        extract_path.mkdir(exist_ok=True)
        zip_path = extract_path / "chromedriver.zip"

        # Download with SSL fallback
        try:
            urllib.request.urlretrieve(download_url, zip_path)
        except Exception as e:
            if "CERTIFICATE_VERIFY_FAILED" in str(e):
                ssl_context = ssl.create_default_context()
                ssl_context.check_hostname = False
                ssl_context.verify_mode = ssl.CERT_NONE
                with urllib.request.urlopen(download_url, context=ssl_context) as resp, open(zip_path, "wb") as f:
                    f.write(resp.read())
            else:
                raise e

        # Extract and find chromedriver
        extracted_driver = None
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(extract_path)
            for root, dirs, files in os.walk(extract_path):
                if os.name == "nt" and "chromedriver.exe" in files:
                    extracted_driver = Path(root) / "chromedriver.exe"
                    break
                elif os.name != "nt" and "chromedriver" in files:
                    extracted_driver = Path(root) / "chromedriver"
                    break

        if not extracted_driver or not extracted_driver.exists():
            if status_callback:
                status_callback("❌ Failed to extract driver", "red")
            return None

        # Rename safely
        final_path = extract_path / ("chromedriver.exe" if os.name == "nt" else "chromedriver")
        if extracted_driver.resolve() != final_path.resolve():
            if final_path.exists():
                final_path.unlink()
            extracted_driver.rename(final_path)
        else:
            final_path = extracted_driver

        if os.name != "nt":
            final_path.chmod(0o755)

        zip_path.unlink(missing_ok=True)

        driver_abs_path = str(final_path.resolve())
        if status_callback:
            status_callback("✅ Driver updated!", "green")
        return driver_abs_path

    except Exception as e:
        if status_callback:
            status_callback("❌ Download failed", "red")
        print(f"[chromedriver_utils] Download error: {e}")
        return None


def get_chrome_version():
    """Detect installed Chrome version."""
    try:
        if os.name == "nt":
            stream = os.popen(r'reg query "HKEY_CURRENT_USER\Software\Google\Chrome\BLBeacon" /v version')
            output = stream.read()
            version_match = re.search(r"[\d.]+", output)
            if version_match:
                return version_match.group(0)
        elif os.name == "posix":
            for cmd in ["google-chrome --version", "google-chrome-stable --version", "chromium-browser --version"]:
                try:
                    output = subprocess.check_output(cmd.split(), stderr=subprocess.STDOUT, text=True)
                    version_match = re.search(r"[\d.]+", output)
                    if version_match:
                        return version_match.group(0)
                except Exception:
                    continue
    except Exception:
        pass
    return None
