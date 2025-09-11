import os
from PIL import Image, ImageTk
import customtkinter as ctk
from tkinter import messagebox

def get_icon_path(filename):
    return os.path.join(os.path.dirname(__file__), "..", "icons", filename)

def load_icons(master):
    """
    Load all icons and return as a dictionary.
    """
    try:
        icons = {
            "RUN_ICON": ctk.CTkImage(light_image=Image.open(get_icon_path("run.png")), size=(20, 20)),
            "STOP_ICON": ctk.CTkImage(light_image=Image.open(get_icon_path("stop.png")), size=(20, 20)),
            "SHOW_LOG_ICON": ctk.CTkImage(light_image=Image.open(get_icon_path("log.png")), size=(16, 16)),
            "HIDE_LOG_ICON": ctk.CTkImage(light_image=Image.open(get_icon_path("log.png")), size=(16, 16)),
            "UNCHECKED_ICON": ImageTk.PhotoImage(Image.open(get_icon_path("uncheck.png")).resize((20, 20)), master=master),
            "CHECKED_ICON": ImageTk.PhotoImage(Image.open(get_icon_path("checked.png")).resize((20, 20)), master=master)
        }
        return icons
    except Exception as e:
        messagebox.showerror("Icon Error", f"Failed to load icons: {e}")
        return {}
