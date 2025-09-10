# main.py
import customtkinter as ctk
import tkinter.ttk as ttk
import tkinter.font as tkfont
import tkinter as tk
from tkinter import filedialog, messagebox
import os
import json
import subprocess
import re
import urllib.request
import ssl
import zipfile
from PIL import Image, ImageTk
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import socket
import sys
import struct
import platform as platform_module  # Avoid name conflict

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options

# Import global config
import config

# ----------------------------
# Helper Functions
# ----------------------------
def get_icon_path(filename):
    return os.path.join(os.path.dirname(__file__), "icons", filename)

def load_features_from_json(path="features.json"):
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r") as f:
            data = json.load(f)
        return data.get("features", {})
    except Exception as e:
        messagebox.showerror("Load Error", f"Failed to load features.json: {e}")
        return {}


# ----------------------------
# Main Application
# ----------------------------
class ChromeProfilesApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self._setup_main_window()
        self._build_menubar()

        self.checked_state = {}
        self.checked_state_by_id = {}
        self.features_by_profile = {}
        self.all_data = []

        self.BASE_PROFILE_DIR = None
        self.features_by_category = load_features_from_json()
        self.all_features = [feat for feats in self.features_by_category.values() for feat in feats]
        self._create_context_menu()  # ← Now safe to call
        self._load_icons()
        self._build_toolbar()
        self._build_main_treeview()
        self._setup_treeview_style()
        self._create_context_menu()

        # Create log panel (hidden by default)
        self.log_visible = False
        self._create_log_panel()
        self.toggle_log_panel()  # Start hidden

        self.running_drivers = []
        self.driver_lock = threading.Lock()
        self.stop_event = threading.Event()
        self.itemid_to_profile = {}

        # Context menu after all methods defined
        self._create_context_menu()

        # Bind closing event
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

    # ----------------------------
    # GUI Setup
    # ----------------------------
    def _setup_main_window(self):
        self.title("Chrome Profiles Manager - IDE Style")
        self.geometry("1200x700")
        self.minsize(900, 400)
        self.state('zoomed')
        self.configure(bg="#FFFFFF")

    def _build_menubar(self):
        menubar = tk.Menu(self)
        self.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Open Folder", command=self.select_folder_and_load_profiles)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.on_closing)

        settings_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Settings", menu=settings_menu)
        settings_menu.add_command(label="Config", command=self.open_config_popup)
        settings_menu.add_command(label="Preferences", command=self.open_preferences)
        settings_menu.add_separator()
        settings_menu.add_command(label="About", command=self.open_about)

    def open_preferences(self):
        messagebox.showinfo("Preferences", "Preferences dialog not implemented yet.")

    def open_about(self):
        messagebox.showinfo("About", "Chrome Profiles Manager\nVersion 1.0\nPowered by CustomTkinter & Selenium.")

    # ----------------------------
    # Chrome Version Detection
    # ----------------------------
    def get_chrome_version(self):
        """Detect installed Chrome version."""
        try:
            if os.name == "nt":  # Windows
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

    # ----------------------------
    # Download ChromeDriver
    # ----------------------------
    def download_chromedriver(self, status_label):
        """Download ChromeDriver using official Chrome for Testing API."""
        try:
            status_label.configure(text="🔍 Detecting Chrome version...", text_color="orange")
            self.update_idletasks()

            chrome_version = self.get_chrome_version()
            if not chrome_version:
                status_label.configure(text="❌ Chrome not found", text_color="red")
                return

            milestone = chrome_version.split('.')[0]
            status_label.configure(text=f"🟢 Chrome v{milestone} detected", text_color="gray")
            self.update_idletasks()

            # ✅ Fixed: Removed trailing spaces in URL
            api_url = "https://googlechromelabs.github.io/chrome-for-testing/latest-versions-per-milestone-with-downloads.json"
            try:
                req = urllib.request.Request(api_url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=15) as r:
                    data = json.loads(r.read().decode())
            except Exception as e:
                status_label.configure(text="❌ Failed to fetch version data", text_color="red")
                self.log(f"API fetch error: {e}")
                return

            if milestone not in data["milestones"]:
                status_label.configure(text=f"❌ No driver for v{milestone}", text_color="red")
                return

            downloads = data["milestones"][milestone]["downloads"]["chromedriver"]

            # Determine platform
            platform = None
            if os.name == "nt":  # Windows
                platform = "win64" if struct.calcsize("P") * 8 == 64 else "win32"
            elif sys.platform == "darwin":  # macOS
                if platform_module.machine() == "arm64":
                    platform = "mac-arm64"
                else:
                    platform = "mac-x64"
            else:  # Linux
                platform = "linux64"

            download_url = None
            for asset in downloads:
                if platform in asset["platform"]:
                    download_url = asset["url"]
                    break

            if not download_url:
                status_label.configure(text="❌ No matching platform", text_color="red")
                return

            status_label.configure(text="⬇️ Downloading...", text_color="orange")
            self.update_idletasks()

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

            # Extract and find chromedriver (handles nested folder)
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
                status_label.configure(text="❌ Failed to extract driver", text_color="red")
                return

            # Rename to standard name
            final_path = extract_path / ("chromedriver.exe" if os.name == "nt" else "chromedriver")
            if final_path.exists():
                final_path.unlink()
            extracted_driver.rename(final_path)

            # Make executable (macOS/Linux)
            if os.name != "nt":
                final_path.chmod(0o755)

            # Cleanup
            zip_path.unlink(missing_ok=True)

            # Update config
            driver_abs_path = str(final_path.resolve())
            config.set_config("chromedriver_path", driver_abs_path)
            status_label.configure(text="✅ Driver updated!", text_color="green")
            self.log(f"ChromeDriver downloaded: {driver_abs_path}")

        except Exception as e:
            status_label.configure(text="❌ Download failed", text_color="red")
            self.log(f"Download error: {e}")

    # ----------------------------
    # Config Popup with Download
    # ----------------------------
    def open_config_popup(self):
        popup = ctk.CTkToplevel(self)
        popup.title("Set ChromeDriver Location")
        popup.geometry("520x360")
        popup.grab_set()
        popup.resizable(False, False)

        try:
            thread_delay = str(config.get_config("thread_delay"))
        except KeyError:
            thread_delay = "5"

        try:
            max_concurrent = str(config.get_config("max_concurrent"))
        except KeyError:
            max_concurrent = "3"

        try:
            chromedriver_path = config.get_config("chromedriver_path")
        except KeyError:
            chromedriver_path = ""

        thread_delay_var = tk.StringVar(value=thread_delay)
        max_concurrent_var = tk.StringVar(value=max_concurrent)
        chromedriver_var = tk.StringVar(value=chromedriver_path)

        frame = ctk.CTkFrame(popup)
        frame.pack(pady=20, padx=20, fill="both", expand=True)

        ctk.CTkLabel(frame, text="ChromeDriver Path:", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, sticky="w", pady=5)
        chromedriver_entry = ctk.CTkEntry(frame, textvariable=chromedriver_var, width=280)
        chromedriver_entry.grid(row=0, column=1, padx=5, pady=5)

        def browse():
            path = filedialog.askopenfilename(
                title="Select ChromeDriver",
                initialdir=os.path.expanduser("~"),
                filetypes=[("Executable", "*.exe" if os.name == "nt" else "*")]
            )
            if path:
                chromedriver_var.set(path)

        ctk.CTkButton(frame, text="Browse", command=browse).grid(row=0, column=2, padx=5)

        ctk.CTkButton(
            frame, text="🔽 Download Latest ChromeDriver",
            command=lambda: self.download_chromedriver(status_label)
        ).grid(row=1, column=0, columnspan=3, pady=10)

        status_label = ctk.CTkLabel(frame, text="", text_color="gray", font=ctk.CTkFont(size=12))
        status_label.grid(row=2, column=0, columnspan=3, pady=5)

        ctk.CTkLabel(frame, text="Max Concurrent:", font=ctk.CTkFont(weight="bold")).grid(
            row=3, column=0, sticky="w", pady=5)
        ctk.CTkEntry(frame, textvariable=max_concurrent_var).grid(row=3, column=1, columnspan=2, pady=5, sticky="ew")

        ctk.CTkLabel(frame, text="Thread Delay (s):", font=ctk.CTkFont(weight="bold")).grid(
            row=4, column=0, sticky="w", pady=5)
        ctk.CTkEntry(frame, textvariable=thread_delay_var).grid(row=4, column=1, columnspan=2, pady=5, sticky="ew")

        def save():
            path = chromedriver_var.get().strip()
            if not path or not os.path.isfile(path):
                status_label.configure(text="Error: Valid path required", text_color="red")
                return
            try:
                float(thread_delay_var.get())
                int(max_concurrent_var.get())
            except ValueError:
                status_label.configure(text="Error: Invalid number", text_color="red")
                return

            config.set_config("chromedriver_path", path)
            config.set_config("thread_delay", float(thread_delay_var.get()))
            config.set_config("max_concurrent", int(max_concurrent_var.get()))

            status_label.configure(text="✅ Saved!", text_color="green")
            self.after(800, popup.destroy)

        ctk.CTkButton(frame, text="Save", command=save).grid(row=5, column=0, columnspan=3, pady=15)
        frame.grid_columnconfigure(1, weight=1)

    # ----------------------------
    # Icons & Toolbar
    # ----------------------------
    def _load_icons(self):
        try:
            self.run_icon = ctk.CTkImage(
                light_image=Image.open(get_icon_path("run.png")),
                size=(20, 20)
            )
            self.stop_icon = ctk.CTkImage(
                light_image=Image.open(get_icon_path("stop.png")),
                size=(20, 20)
            )
            self.show_log_icon = ctk.CTkImage(
                light_image=Image.open(get_icon_path("log.png")),
                size=(16, 16)
            )
            self.hide_log_icon = ctk.CTkImage(
                light_image=Image.open(get_icon_path("log.png")),
                size=(16, 16)
            )

            self.unchecked_icon = ImageTk.PhotoImage(
                Image.open(get_icon_path("uncheck.png")).resize((20, 20), Image.Resampling.LANCZOS)
            )
            self.checked_icon = ImageTk.PhotoImage(
                Image.open(get_icon_path("checked.png")).resize((20, 20), Image.Resampling.LANCZOS)
            )
        except Exception as e:
            messagebox.showerror("Icon Error", f"Failed to load icons: {e}")
            self.checked_icon = ImageTk.PhotoImage(Image.new('RGB', (20, 20), 'gray'))

    def _build_toolbar(self):
        toolbar = ctk.CTkFrame(self, height=50, fg_color="#FFFFFF")
        toolbar.pack(side="top", fill="x")

        self.run_button = ctk.CTkButton(
            toolbar, text="Run", width=100, height=32,
            fg_color="#2563eb", hover_color="#1e40af",
            font=ctk.CTkFont(size=14, weight="bold"), image=self.run_icon, compound="left",
            command=self.run_selected_profile
        )
        self.run_button.pack(side="left", padx=10, pady=8)

        self.stop_button = ctk.CTkButton(
            toolbar, text="Stop", width=100, height=32,
            fg_color="#ef4444", hover_color="#b91c1c",
            font=ctk.CTkFont(size=14, weight="bold"), image=self.stop_icon, compound="left",
            command=self.stop_action
        )
        self.stop_button.pack(side="left", padx=10, pady=8)
        self.stop_button.configure(state="disabled")

        # Toggle Log Button
        self.toggle_log_button = ctk.CTkButton(
            toolbar, text="Show Log", width=90, height=30,
            fg_color="#6B7280", hover_color="#4B5563",
            font=ctk.CTkFont(size=12), image=self.show_log_icon, compound="left",
            command=self.toggle_log_panel
        )
        self.toggle_log_button.pack(side="right", padx=10, pady=8)

    # ----------------------------
    # Treeview & UI
    # ----------------------------
    def _build_main_treeview(self):
        main_frame = ctk.CTkFrame(self, fg_color="#FFFFFF")
        main_frame.pack(side="top", fill="both", expand=True)

        self.columns = ("No", "Profile Name", "Folder", "Type", "Status", "Feature")
        self.col_widths = [50, 200, 300, 100, 150, 300]

        self.tree = ttk.Treeview(main_frame, columns=self.columns, show="tree headings", selectmode="extended")
        vsb = ctk.CTkScrollbar(main_frame, orientation="vertical", command=self.tree.yview)
        hsb = ctk.CTkScrollbar(main_frame, orientation="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        main_frame.grid_rowconfigure(0, weight=1)
        main_frame.grid_columnconfigure(0, weight=1)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        self.tree.heading("#0", text="Select", anchor="center")
        self.tree.column("#0", width=50, anchor="center")

        for col, width in zip(self.columns, self.col_widths):
            self.tree.heading(col, text=col)
            self.tree.column(col, width=width, anchor="w", stretch=(col == "Feature"))

        self.tree.tag_configure("oddrow", background="#FFFFFF")
        self.tree.tag_configure("evenrow", background="#F3F3F3")
        self.tree.bind("<Button-1>", self._on_tree_click)
        self.tree.bind("<Button-3>", self._on_right_click)

    def _on_tree_click(self, event):
        region = self.tree.identify("region", event.x, event.y)
        column = self.tree.identify_column(event.x)
        if region == "tree" and column == "#0":
            item = self.tree.identify_row(event.y)
            if item:
                new_state = not self.checked_state.get(item, False)
                self._set_checked_state(item, new_state)

    def _set_checked_state(self, item, state):
        self.checked_state[item] = state
        profile_name = self.tree.item(item, "values")[1]
        self.checked_state_by_id[profile_name] = state
        self.tree.item(item, image=self.checked_icon if state else self.unchecked_icon)

    def _on_right_click(self, event):
        region = self.tree.identify("region", event.x, event.y)
        if region in ("cell", "tree"):
            self.context_menu.post(event.x_root, event.y_root)

    def _setup_treeview_style(self):
        style = ttk.Style()
        style.theme_use("clam")
        font = tkfont.Font(family="Arial", size=12)
        style.configure("Treeview", rowheight=28, font=font, background="#FFFFFF")
        style.configure("Treeview.Heading", font=font, background="#C0C0C0", foreground="#FFFFFF")

    def _create_context_menu(self):
        self.context_menu = tk.Menu(self, tearoff=0)
        self.context_menu.add_command(label="Assign Feature to Selected", command=self.assign_feature_to_selected)
        self.context_menu.add_command(label="Assign Feature to Checked", command=self.assign_feature_to_checked)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Select All", command=lambda: self.select_all_profiles())
        self.context_menu.add_command(label="Unselect All", command=lambda: self.unselect_all_profiles())
    # --- Add these methods early ---
    def select_all_profiles(self):
        for item in self.checked_state:
            self._set_checked_state(item, True)

    def unselect_all_profiles(self):
        for item in self.checked_state:
            self._set_checked_state(item, False)
    def _create_log_panel(self):
        self.log_frame = ctk.CTkFrame(self, height=120, fg_color="#111")
        self.log_frame.pack_propagate(False)
        self.log_textbox = ctk.CTkTextbox(self.log_frame, fg_color="#000", text_color="#0f0", font=("Consolas", 10))
        self.log_textbox.pack(fill="both", expand=True, padx=5, pady=5)

    def toggle_log_panel(self):
        if self.log_visible:
            self.log_frame.pack_forget()
            self.toggle_log_button.configure(text="Show Log", image=self.show_log_icon)
        else:
            self.log_frame.pack(side="bottom", fill="x", padx=10, pady=5)
            self.toggle_log_button.configure(text="Hide Log", image=self.hide_log_icon)
        self.log_visible = not self.log_visible

    # ----------------------------
    # Folder & Profiles
    # ----------------------------
    def select_folder_and_load_profiles(self):
        folder_path = filedialog.askdirectory(title="Select Chrome Profiles Folder")
        if folder_path:
            if not os.access(folder_path, os.R_OK):
                messagebox.showerror("Access Denied", "Cannot read folder.")
                return
            self.BASE_PROFILE_DIR = folder_path
            self.load_profiles_from_folder(folder_path)

    def load_profiles_from_folder(self, folder_path):
        try:
            profile_names = [d for d in os.listdir(folder_path) if os.path.isdir(os.path.join(folder_path, d))]
        except Exception as e:
            messagebox.showerror("Error", f"Read failed: {e}")
            return

        self.all_data.clear()
        self.tree.delete(*self.tree.get_children())
        self.itemid_to_profile.clear()

        for i, name in enumerate(profile_names):
            row = [str(i+1), name, folder_path, "Chrome", "Ready", ""]
            tag = "evenrow" if i % 2 == 0 else "oddrow"
            item_id = self.tree.insert("", "end", text="", image=self.unchecked_icon, values=row, tags=(tag,))
            self.checked_state[item_id] = False
            self.checked_state_by_id[name] = False
            self.features_by_profile[name] = []
            self.itemid_to_profile[item_id] = name

    # ----------------------------
    # Features Assignment
    # ----------------------------
    def assign_feature_to_selected(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("Assign", "No profile selected.")
            return
        profile_names = [self.tree.item(i, "values")[1] for i in selected]
        self._open_feature_assignment_popup(profile_names)

    def assign_feature_to_checked(self):
        checked = [item for item, checked in self.checked_state.items() if checked]
        if not checked:
            messagebox.showinfo("Assign", "No checked profiles.")
            return
        profile_names = [self.tree.item(i, "values")[1] for i in checked]
        self._open_feature_assignment_popup(profile_names)

    def _open_feature_assignment_popup(self, profile_names):
        popup = ctk.CTkToplevel(self)
        popup.title("Assign Features")
        popup.geometry("400x400")
        popup.grab_set()

        feature_vars = {}
        frame = ctk.CTkScrollableFrame(popup)
        frame.pack(expand=True, fill="both", padx=10, pady=10)

        for cat, feats in self.features_by_category.items():
            ctk.CTkLabel(frame, text=cat, font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", pady=(5,0))
            for feat in feats:
                var = tk.BooleanVar()
                ctk.CTkCheckBox(frame, text=feat, variable=var).pack(anchor="w", padx=15)
                feature_vars[feat] = var

        def assign():
            selected = [f for f, v in feature_vars.items() if v.get()]
            if not selected:
                messagebox.showinfo("Assign", "No features selected.")
                return
            for name in profile_names:
                self.features_by_profile[name] = selected
                item = next((iid for iid, n in self.itemid_to_profile.items() if n == name), None)
                if item:
                    values = list(self.tree.item(item, "values"))
                    values[-1] = ", ".join(selected)
                    self.tree.item(item, values=values)
            popup.destroy()

        ctk.CTkButton(popup, text="Assign", command=assign).pack(pady=10)

    # ----------------------------
    # Status & Logging
    # ----------------------------
    def update_status(self, profile_name, status):
        item_id = next((iid for iid, name in self.itemid_to_profile.items() if name == profile_name), None)
        if item_id:
            values = list(self.tree.item(item_id, "values"))
            values[4] = status
            self.tree.item(item_id, values=values)

    def log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        self.log_textbox.insert("end", f"[{timestamp}] {message}\n")
        self.log_textbox.see("end")

    # ----------------------------
    # Launch Chrome
    # ----------------------------
    def launch_chrome(self, profile_name, remote_port):
        if self.stop_event.is_set():
            self.update_status(profile_name, "Stopped")
            return

        driver_path = config.get_config("chromedriver_path")
        if not os.path.isfile(driver_path):
            self.update_status(profile_name, "Driver Missing")
            return

        profile_path = Path(self.BASE_PROFILE_DIR) / profile_name
        profile_path.mkdir(parents=True, exist_ok=True)

        options = Options()
        options.add_argument(f"--user-data-dir={profile_path}")
        options.add_argument(f"--profile-directory={profile_name}")
        options.add_argument(f"--remote-debugging-port={remote_port}")
        options.add_argument("--disable-notifications")
        options.add_experimental_option("useAutomationExtension", False)
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_argument("--log-level=3")
        options.add_argument("--silent")

        self.update_status(profile_name, "Working")
        self.log(f"Launching: {profile_name}")

        driver = None
        try:
            service = Service(driver_path, log_path=os.devnull)
            driver = webdriver.Chrome(service=service, options=options)

            with self.driver_lock:
                self.running_drivers.append(driver)

            self.update_status(profile_name, "Running")
            time.sleep(10)

            with self.driver_lock:
                if driver in self.running_drivers:
                    self.running_drivers.remove(driver)
            driver.quit()

            self.update_status(profile_name, "Done")
        except Exception as e:
            self.update_status(profile_name, f"Error: {e}")
            self.log(f"Error: {e}")
            if driver:
                try:
                    driver.quit()
                except:
                    pass

    # ----------------------------
    # Run & Stop
    # ----------------------------
    def run_selected_profile(self):
        checked = [item for item, checked in self.checked_state.items() if checked]
        if not checked:
            messagebox.showinfo("Run", "No profile checked.")
            return

        for item in checked:
            name = self.tree.item(item, "values")[1]
            self.update_status(name, "Pending")

        if self.stop_event.is_set():
            self.stop_event.clear()

        self.run_button.configure(state="disabled")
        self.stop_button.configure(state="normal")

        def worker():
            with ThreadPoolExecutor(max_workers=config.get_config("max_concurrent")) as executor:
                futures = []
                for i, item in enumerate(checked):
                    name = self.tree.item(item, "values")[1]
                    port = self.find_free_port(9222 + i)
                    futures.append(executor.submit(self.launch_chrome, name, port))
                    time.sleep(config.get_config("thread_delay"))
                for f in futures:
                    if self.stop_event.is_set():
                        break
                    f.result()
            
            self.after(0, lambda: self.run_button.configure(state="normal"))
            self.after(0, lambda: self.stop_button.configure(state="disabled"))

        threading.Thread(target=worker, daemon=True).start()

    def find_free_port(self, start=9222):
        port = start
        while True:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.bind(("127.0.0.1", port))
                s.close()
                return port
            except OSError:
                port += 1

    def stop_action(self):
        self.stop_event.set()
        with self.driver_lock:
            for d in self.running_drivers[:]:
                try:
                    d.quit()
                except:
                    pass
            self.running_drivers.clear()
        self.stop_button.configure(state="disabled")
        self.run_button.configure(state="normal")

    def on_closing(self):
        self.stop_action()
        self.after(500, self.destroy)


# ----------------------------
# Run App
# ----------------------------
if __name__ == "__main__":
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")
    app = ChromeProfilesApp()
    app.mainloop()