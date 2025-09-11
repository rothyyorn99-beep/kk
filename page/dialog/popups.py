# popups.py
import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog
import os
import config
from .chromedriver_utils import download_chromedriver

class ConfigPopup(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Settings Config")
        self.geometry("720x500")
        self.resizable(False, False)
        self.grab_set()
        self.focus_force()

        # Center the popup
        self.update_idletasks()
        x = (self.winfo_screenwidth() // 2) - (720 // 2)
        y = (self.winfo_screenheight() // 2) - (500 // 2)
        self.geometry(f"+{x}+{y}")

        # --- Load Config Values ---
        self.chromedriver_var = tk.StringVar(value=config.get_config("chromedriver_path", ""))
        self.thread_delay_var = tk.StringVar(value=str(config.get_config("thread_delay")))
        self.max_concurrent_var = tk.StringVar(value=str(config.get_config("max_concurrent")))
        self.port_var = tk.StringVar(value=str(config.get_config("port", "")))
        self.chrome_width_var = tk.StringVar(value=str(config.get_config("chrome_width", "")))
        self.chrome_hight_var = tk.StringVar(value=str(config.get_config("chrome_hight", "")))
        self.action_delay_var = tk.StringVar(value=str(config.get_config("action_delay", "")))
        self.timeout_element_var = tk.StringVar(value=str(config.get_config("timeout_element", "")))

        # --- Scrollable frame ---
        scroll_frame = ctk.CTkScrollableFrame(self, corner_radius=0)
        scroll_frame.pack(fill="both", expand=True, padx=15, pady=15)

        # --- Title ---
        ctk.CTkLabel(scroll_frame, text="ChromeDriver Settings",
                     font=ctk.CTkFont(size=20, weight="bold")).pack(pady=(0,20))

        # --- Form Frame ---
        form_frame = ctk.CTkFrame(scroll_frame, corner_radius=10)
        form_frame.pack(fill="x", padx=10, pady=5)
        form_frame.grid_columnconfigure((1,2,3), weight=1)

        LABEL_WIDTH = 150
        ENTRY_WIDTH = 50  # All inputs width
        BUTTON_BROWSE = 100
        BUTTON_UPDATE = 160
        PADY = 8
        PADX = 5

        # --- Row 0: ChromeDriver Path + Buttons ---
        ctk.CTkLabel(form_frame, text="ChromeDriver Path:", width=LABEL_WIDTH, anchor="w")\
            .grid(row=0, column=0, padx=(PADX,2), pady=PADY, sticky="w")
        ctk.CTkEntry(form_frame, textvariable=self.chromedriver_var, width=ENTRY_WIDTH, corner_radius=8)\
            .grid(row=0, column=1, padx=PADX, pady=PADY, sticky="w")
        ctk.CTkButton(form_frame, text="Browse", width=BUTTON_BROWSE, corner_radius=8, command=self._browse)\
            .grid(row=0, column=2, padx=PADX, pady=PADY)
        ctk.CTkButton(form_frame, text="⬇ Update ChromeDriver", width=BUTTON_UPDATE, corner_radius=8,
                      command=lambda: download_chromedriver(self._update_status))\
            .grid(row=0, column=3, padx=PADX, pady=PADY)

        # --- Numeric validation (integers only) ---
        def validate_int(new_value):
            if new_value == "": return True
            return new_value.isdigit()

        int_vcmd = (self.register(validate_int), "%P")

        # --- Row 1: Max Concurrent / Thread Delay ---
        self._add_entry_row(form_frame, 1, "Max Concurrent:", self.max_concurrent_var, int_vcmd,
                            "Thread Delay (s):", self.thread_delay_var, int_vcmd, LABEL_WIDTH, ENTRY_WIDTH, PADX, PADY)

        # --- Row 2: Port / Action Delay ---
        self._add_entry_row(form_frame, 2, "Port:", self.port_var, int_vcmd,
                            "Action Delay (s):", self.action_delay_var, int_vcmd, LABEL_WIDTH, ENTRY_WIDTH, PADX, PADY)

        # --- Row 3: Chrome Width / Chrome Height ---
        self._add_entry_row(form_frame, 3, "Chrome Width:", self.chrome_width_var, int_vcmd,
                            "Chrome Height:", self.chrome_hight_var, int_vcmd, LABEL_WIDTH, ENTRY_WIDTH, PADX, PADY)

        # --- Row 4: Timeout Element ---
        ctk.CTkLabel(form_frame, text="Timeout Element (s):", width=LABEL_WIDTH, anchor="w")\
            .grid(row=4, column=0, padx=(PADX,2), pady=PADY, sticky="w")
        ctk.CTkEntry(form_frame, textvariable=self.timeout_element_var, width=ENTRY_WIDTH,
                     validate="key", validatecommand=int_vcmd, corner_radius=8)\
            .grid(row=4, column=1, padx=PADX, pady=PADY, sticky="w")

        # --- Status Label ---
        self.status_label = ctk.CTkLabel(scroll_frame, text="", text_color="gray")
        self.status_label.pack(pady=(10,5))

        # --- Bottom Frame for Save Button ---
        bottom_frame = ctk.CTkFrame(self, corner_radius=0)
        bottom_frame.pack(fill="x", side="bottom", padx=15, pady=10)
        ctk.CTkButton(bottom_frame, text="💾 Save Settings", width=120, corner_radius=12,
                      command=self._save).pack(side="right")

    # -----------------------------
    # Helper to add two entries in a row
    # -----------------------------
    def _add_entry_row(self, parent, row, label1, var1, vcmd1, label2, var2, vcmd2,
                       label_width, entry_width, padx, pady):
        ctk.CTkLabel(parent, text=label1, width=label_width, anchor="w")\
            .grid(row=row, column=0, padx=(padx,2), pady=pady, sticky="w")
        ctk.CTkEntry(parent, textvariable=var1, width=entry_width, validate="key", validatecommand=vcmd1, corner_radius=8)\
            .grid(row=row, column=1, padx=padx, pady=pady, sticky="w")

        ctk.CTkLabel(parent, text=label2, width=label_width, anchor="w")\
            .grid(row=row, column=2, padx=(padx,2), pady=pady, sticky="w")
        ctk.CTkEntry(parent, textvariable=var2, width=entry_width, validate="key", validatecommand=vcmd2, corner_radius=8)\
            .grid(row=row, column=3, padx=padx, pady=pady, sticky="w")

    # -----------------------------
    # Browse ChromeDriver
    # -----------------------------
    def _browse(self):
        path = filedialog.askopenfilename(
            title="Select ChromeDriver",
            initialdir=os.path.expanduser("~"),
            filetypes=[("Executable", "*.exe" if os.name == "nt" else "*")]
        )
        if path:
            self.chromedriver_var.set(path)

    # -----------------------------
    # Save settings
    # -----------------------------
    def _save(self):
        try:
            path = self.chromedriver_var.get().strip()
            if not path or not os.path.isfile(path):
                raise ValueError("Valid ChromeDriver path required")

            # Validate integers
            int(self.thread_delay_var.get())
            int(self.max_concurrent_var.get())
            int(self.port_var.get())
            int(self.chrome_width_var.get())
            int(self.chrome_hight_var.get())
            int(self.action_delay_var.get())
            int(self.timeout_element_var.get())

            # Save config
            config.set_config("chromedriver_path", path)
            config.set_config("thread_delay", int(self.thread_delay_var.get()))
            config.set_config("max_concurrent", int(self.max_concurrent_var.get()))
            config.set_config("port", int(self.port_var.get()))
            config.set_config("chrome_width", int(self.chrome_width_var.get()))
            config.set_config("chrome_hight", int(self.chrome_hight_var.get()))
            config.set_config("action_delay", int(self.action_delay_var.get()))
            config.set_config("timeout_element", int(self.timeout_element_var.get()))

            self.status_label.configure(text="✅ Saved!", text_color="green")
            self.after(800, self.destroy)

        except ValueError as e:
            self.status_label.configure(text=f"❌ {e}", text_color="red")

    # -----------------------------
    # Update status callback
    # -----------------------------
    def _update_status(self, message, color="gray"):
        self.status_label.configure(text=message, text_color=color)
        self.update_idletasks()
