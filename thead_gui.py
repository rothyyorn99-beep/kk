# main.py
import os
import json
import threading
import time
import socket
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from tkinter import filedialog, messagebox, ttk, font as tkfont
import customtkinter as ctk
import tkinter as tk
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options

import config
from page.dialog import *
from resources.icons_loader import *
from features.features import *

# ----------------------------
# Constants
# ----------------------------
CHROMEDRIVER_PATH = os.path.join(os.path.dirname(__file__), "drivers", "chromedriver.exe")


# ----------------------------
# Main Application
# ----------------------------
class ChromeProfilesApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self._load_icons()
        self._init_state()
        self._setup_gui()
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

    # ----------------------------
    # Initialization
    # ----------------------------
    def _load_icons(self):
        icons = load_icons(self)
        self.run_icon = icons.get("RUN_ICON")
        self.stop_icon = icons.get("STOP_ICON")
        self.show_log_icon = icons.get("SHOW_LOG_ICON")
        self.hide_log_icon = icons.get("HIDE_LOG_ICON")
        self.checked_icon = icons.get("CHECKED_ICON")
        self.unchecked_icon = icons.get("UNCHECKED_ICON")

    def _init_state(self):
        self.checked_state = {}
        self.checked_state_by_id = {}
        self.features_by_profile = {}
        self.all_data = []
        self.itemid_to_profile = {}
        self.running_drivers = []
        self.driver_lock = threading.Lock()
        self.stop_event = threading.Event()
        self.log_visible = True
        self.BASE_PROFILE_DIR = None
        self.features_by_category = load_features_from_json()
        self.all_features = [feat for feats in self.features_by_category.values() for feat in feats]

    # ----------------------------
    # GUI Setup
    # ----------------------------
    def _setup_gui(self):
        self._setup_main_window()
        self._build_menubar()
        self._build_toolbar()
        self._build_treeview()
        self._create_log_panel()
        self.toggle_log_panel()  # start hidden
        self._create_context_menu()

    def _setup_main_window(self):
        self.title("Chrome Profiles Manager - IDE Style")
        window_width, window_height = 900, 600

        # Get screen dimension
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()

        # Find center position
        x = int((screen_width / 2) - (window_width / 2))
        y = int((screen_height / 2) - (window_height / 2))

        # Set geometry
        self.geometry(f"{window_width}x{window_height}+{x}+{y}")
        self.minsize(900, 400)
        self.configure(bg="#FFFFFF")

        # Fonts
        default_font = tkfont.nametofont("TkDefaultFont")
        default_font.configure(family="Arial", size=11)
        text_font = tkfont.nametofont("TkTextFont")
        text_font.configure(family="Arial", size=11)
        menu_font = tkfont.nametofont("TkMenuFont")
        menu_font.configure(family="Arial", size=11)
        fixed_font = tkfont.nametofont("TkFixedFont")
        fixed_font.configure(family="Consolas", size=10)  # log panel

        self.option_add("*Font", default_font)


    # ----------------------------
    # Menubar
    # ----------------------------
    def _build_menubar(self):
        menubar = tk.Menu(self)               # Create the menubar
        self.config(menu=menubar)             # Attach menubar to the window

        # File Menu
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Open Folder", command=self.select_folder_and_load_profiles)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.on_closing)
        menubar.add_cascade(label="File", menu=file_menu)

        # Settings Menu
        settings_menu = tk.Menu(menubar, tearoff=0)
        settings_menu.add_command(label="Config", command=self.open_config_popup)
        settings_menu.add_command(label="Preferences", command=self.open_preferences)
        settings_menu.add_separator()
        settings_menu.add_command(label="About", command=self.open_about)
        menubar.add_cascade(label="Settings", menu=settings_menu)



    def open_preferences(self):
        messagebox.showinfo("Preferences", "Preferences dialog not implemented yet.")

    def open_about(self):
        messagebox.showinfo("About", "Chrome Profiles Manager\nVersion 1.0\nPowered by CustomTkinter & Selenium.")

    def open_config_popup(self):
        ConfigPopup(self)

    # ----------------------------
    # Toolbar
    # ----------------------------
    def _build_toolbar(self):
        toolbar = ctk.CTkFrame(self, height=50, fg_color="#FFFFFF")
        toolbar.pack(side="top", fill="x")

        self.run_button = ctk.CTkButton(toolbar, text="Run", image=self.run_icon, compound="left",
                                        fg_color="#2563eb", hover_color="#1e40af",
                                        font=ctk.CTkFont(size=12),
                                        command=self.run_selected_profile)
        self.run_button.pack(side="left", padx=10, pady=8)

        self.stop_button = ctk.CTkButton(toolbar, text="Stop", image=self.stop_icon, compound="left",
                                         fg_color="#ef4444", hover_color="#b91c1c",
                                         font=ctk.CTkFont(size=12),
                                         command=self.stop_action)
        self.stop_button.pack(side="left", padx=10, pady=8)
        self.stop_button.configure(state="disabled")

        self.toggle_log_button = ctk.CTkButton(toolbar, text="Show Log", image=self.show_log_icon, compound="left",
                                               fg_color="#6B7280", hover_color="#4B5563",
                                               font=ctk.CTkFont(size=12),
                                               command=self.toggle_log_panel)
        self.toggle_log_button.pack(side="right", padx=10, pady=8)

    # ----------------------------
    # Treeview
    # ----------------------------
    def _build_treeview(self):
        frame = ctk.CTkFrame(self, fg_color="#F9FAFB")
        frame.pack(side="top", fill="both", expand=True, padx=10, pady=10)

        self.columns = ("No", "Profile Name", "Folder", "Type", "Status", "Feature")
        self.col_widths = [100, 200, 300, 100, 150, 400]

        self.tree = ttk.Treeview(frame, columns=self.columns, show="tree headings",
                                selectmode="extended", style="Modern.Treeview")

        # Scrollbars
        vsb = ctk.CTkScrollbar(frame, orientation="vertical", command=self.tree.yview)
        hsb = ctk.CTkScrollbar(frame, orientation="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        # Grid layout
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        # Columns
        self.tree.heading("#0", text="Select", anchor="center")
        self.tree.column("#0", width=80, minwidth=80, anchor="center")  # fixed width

        for col, width in zip(self.columns, self.col_widths):
            self.tree.heading(col, text=col, anchor="center")
            self.tree.column(col, width=width, anchor="w", stretch=False)

        # Row tags
        self.tree.tag_configure("oddrow", background="#FFFFFF")
        self.tree.tag_configure("evenrow", background="#F3F4F6")
        self.tree.tag_configure("checked", background="#D1FAE5")  # light green for checked

        # Bind click for checkbox toggle
        self.tree.bind("<Button-1>", self._on_tree_click)
        self.tree.bind("<Button-3>", self._on_right_click)

        # Modern styling with fonts
        style = ttk.Style()
        style.theme_use("clam")

        # Font for rows
        row_font = tkfont.Font(family="Segoe UI", size=11)
        style.configure("Modern.Treeview",
                        background="#FFFFFF",
                        foreground="#111111",
                        rowheight=30,
                        fieldbackground="#F9FAFB",
                        font=row_font)
        style.map("Modern.Treeview",
                background=[("selected", "#A9A9A9")],
                foreground=[("selected", "#FFFFFF")])

       # Font for headers (Arial)
        header_font = tkfont.Font(family="Arial", size=11, weight="bold")
        style.configure("Modern.Treeview.Heading",
                        font=header_font,
                        background="#36454F",
                        foreground="#FFFFFF",
                        relief="flat")

        # Remove hover/pressed effect from header
        style.map("Modern.Treeview.Heading",
                background=[("active", "#36454F"), ("pressed", "#36454F")],
                foreground=[("active", "#FFFFFF"), ("pressed", "#FFFFFF")])


        # ----------------------------
        # Keep #0 column fixed width
        # ----------------------------
        def resize_columns(event=None):
            tree_width = self.tree.winfo_width()
            select_width = self.tree.column("#0")["width"]
            other_widths = sum(self.tree.column(c)["width"] for c in self.columns[:-1])
            remaining = tree_width - select_width - other_widths - 2
            if remaining > 80:
                self.tree.column(self.columns[-1], width=remaining)

        # Bind resize to the treeview itself
        self.tree.bind("<Configure>", resize_columns)



    # ----------------------------
    # Context Menu
    # ----------------------------
    def _create_context_menu(self):
        self.context_menu = tk.Menu(self, tearoff=0)
        self.context_menu.add_command(label="Assign Feature to Selected",
                                      command=lambda: self._open_feature_assignment_popup(
                                          [self.tree.item(i, "values")[1] for i in self.tree.selection()]))
        self.context_menu.add_command(label="Assign Feature to Checked",
                                      command=lambda: self._open_feature_assignment_popup(
                                          [self.tree.item(i, "values")[1] for i, checked in self.checked_state.items() if checked]))
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Select All", command=self.select_all_profiles)
        self.context_menu.add_command(label="Unselect All", command=self.unselect_all_profiles)

    # ----------------------------
    # Treeview Click Handling
    # ----------------------------
    def _on_tree_click(self, event):
        if self.tree.identify_column(event.x) == "#0":
            item = self.tree.identify_row(event.y)
            if item:
                self._set_checked_state(item, not self.checked_state.get(item, False))
                return "break"

    def _set_checked_state(self, item, state):
        self.checked_state[item] = state
        profile_name = self.tree.item(item, "values")[1]
        self.checked_state_by_id[profile_name] = state
        self.tree.item(item, image=self.checked_icon if state else self.unchecked_icon)

        # Update row color based on checked state
        if state:
            self.tree.item(item, tags=("checked",))
        else:
            # Restore original odd/even row color
            index = self.tree.index(item)
            original_tag = "evenrow" if index % 2 == 0 else "oddrow"
            self.tree.item(item, tags=(original_tag,))


    def _on_right_click(self, event):
        if self.tree.identify("region", event.x, event.y) in ("cell", "tree"):
            self.context_menu.post(event.x_root, event.y_root)

    # ----------------------------
    # Log Panel
    # ----------------------------
    def _create_log_panel(self):
        self.log_frame = ctk.CTkFrame(self, height=120, fg_color="#111")
        self.log_frame.pack_propagate(False)
        self.log_textbox = ctk.CTkTextbox(self.log_frame, fg_color="#000", text_color="#0f0",
                                          font=("Consolas", 10))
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
    # Profiles & Folder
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
            row = [str(i + 1), name, folder_path, "Chrome", "Ready", ""]
            tag = "evenrow" if i % 2 == 0 else "oddrow"
            item_id = self.tree.insert("", "end", text="", image=self.unchecked_icon, values=row, tags=(tag,))
            self.checked_state[item_id] = False
            self.checked_state_by_id[name] = False
            self.features_by_profile[name] = []
            self.itemid_to_profile[item_id] = name

    # ----------------------------
    # Features
    # ----------------------------
    def _open_feature_assignment_popup(self, profile_names):
        open_feature_assignment_popup(
            parent=self,
            profile_names=profile_names,
            features_by_category=self.features_by_category,
            features_by_profile=self.features_by_profile,
            itemid_to_profile=self.itemid_to_profile,
            tree=self.tree,
            checked_icon=self.checked_icon,
            unchecked_icon=self.unchecked_icon
        )

    def select_all_profiles(self):
        select_all_profiles(self.checked_state, self.tree, self.checked_icon, self.unchecked_icon)

    def unselect_all_profiles(self):
        unselect_all_profiles(self.checked_state, self.tree, self.checked_icon, self.unchecked_icon)

    # ----------------------------
    # Logging & Status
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
    # Chrome Launch
    # ----------------------------
    def launch_chrome(self, profile_name, remote_port):
        if self.stop_event.is_set():
            self.update_status(profile_name, "Stopped")
            return

        if not os.path.isfile(CHROMEDRIVER_PATH):
            self.update_status(profile_name, "Driver Missing")
            return

        profile_path = Path(self.BASE_PROFILE_DIR) / profile_name
        profile_path.mkdir(parents=True, exist_ok=True)
        chrome_width = config.get_config("chrome_width")
        chrome_hight = config.get_config("chrome_hight")

        options = Options()
        options.add_argument(f"--user-data-dir={profile_path}")
        options.add_argument(f"--profile-directory={profile_name}")
        options.add_argument(f"--remote-debugging-port={remote_port}")
        options.add_argument("--disable-notifications")
        options.add_experimental_option("useAutomationExtension", False)
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        # ✅ Performance tweaks
        options.add_argument("--disable-extensions")
        options.add_argument("--disable-background-networking")
        options.add_argument("--disable-sync")
        options.add_argument("--disable-default-apps")
        options.add_argument("--no-first-run")
        options.add_argument("--no-default-browser-check")
        options.add_argument("--disable-popup-blocking")
        options.add_argument("--disable-translate")
        options.add_argument("--disable-features=TranslateUI")
        options.add_argument("--disable-component-update")
        options.add_argument("--disable-background-timer-throttling")
        options.add_argument("--disable-renderer-backgrounding")
        options.add_argument("--disable-backgrounding-occluded-windows")
        options.add_argument("--mute-audio")
        options.add_argument("--log-level=3")
        options.add_argument("--silent")
        options.add_argument(f"--window-size={chrome_width},{chrome_hight}")

        self.update_status(profile_name, "Working")
        self.log(f"Launching: {profile_name}")

        driver = None
        try:
            service = Service(CHROMEDRIVER_PATH, log_path=os.devnull)
            driver = webdriver.Chrome(service=service, options=options)

            with self.driver_lock:
                self.running_drivers.append(driver)

            self.update_status(profile_name, "Running")

            # Execute checked features and update status in real time
            execute_features(
                profile_name,
                self.features_by_profile,
                self.log,
                self.stop_event,
                update_status_callback=self.update_status
            )

        except Exception as e:
            self.update_status(profile_name, f"Error: {e}")
            self.log(f"Error launching {profile_name}: {e}")
        finally:
            with self.driver_lock:
                if driver in self.running_drivers:
                    try:
                        driver.quit()
                    except Exception as e:
                        self.log(f"Driver quit error: {e}")
                    self.running_drivers.remove(driver)


    def find_free_port(self, start=config.get_config("port")):
        port = start
        while True:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.bind(("127.0.0.1", port))
                s.close()
                return port
            except OSError:
                port += 1

    # ----------------------------
    # Run / Stop Actions
    # ----------------------------
    def run_selected_profile(self):
        checked_items = [item for item, checked in self.checked_state.items() if checked]
        if not checked_items:
            messagebox.showinfo("Run", "No profile checked.")
            return

        for item in checked_items:
            profile_name = self.tree.item(item, "values")[1]
            self.update_status(profile_name, "Pending")

        if self.stop_event.is_set():
            self.stop_event.clear()

        # ✅ Update button text and disable it
        self.run_button.configure(state="disabled", text="Running...", fg_color="#4CBB17", hover_color="#4CBB17")  
        self.stop_button.configure(state="normal")

        def worker():
            with ThreadPoolExecutor(max_workers=config.get_config("max_concurrent")) as executor:
                futures = []
                for i, item in enumerate(checked_items):
                    if self.stop_event.is_set():
                        break
                    profile_name = self.tree.item(item, "values")[1]
                    port = self.find_free_port(config.get_config("port") + i)
                    futures.append(executor.submit(self.launch_chrome, profile_name, port))
                    time.sleep(config.get_config("thread_delay"))

                # Wait for all tasks to finish
                for f in futures:
                    f.result()

            # ✅ Restore button text and state
            self.after(0, lambda: self.run_button.configure(state="normal", text="Run"))
            self.after(0, lambda: self.stop_button.configure(state="disabled"))

        threading.Thread(target=worker, daemon=True).start()


    def stop_action(self):
        if self.stop_event.is_set():
            return

        self.log("Stop requested, destroying all browser sessions immediately...")
        self.stop_event.set()
        with self.driver_lock:
            for driver in self.running_drivers[:]:
                try:
                    driver.quit()
                except Exception as e:
                    self.log(f"Driver quit error: {e}")
            self.running_drivers.clear()

        self.stop_button.configure(state="disabled")
        self.run_button.configure(state="normal")

    # ----------------------------
    # Close
    # ----------------------------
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
