import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
import os
import json

# ----------------------------
# Load Features from JSON
# ----------------------------
def load_features_from_json(path="resources/config/features.json"):
    """
    Load the features.json file and return the features dictionary.
    """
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
# Feature Assignment Popup
# ----------------------------
def open_feature_assignment_popup(parent, profile_names, features_by_category, 
                                  features_by_profile, itemid_to_profile, tree,
                                  checked_icon, unchecked_icon):
    popup = ctk.CTkToplevel(parent)
    popup.title("Assign Features")
    
    # Center the popup
    popup_width, popup_height = 800, 400
    screen_width = popup.winfo_screenwidth()
    screen_height = popup.winfo_screenheight()
    x = (screen_width // 2) - (popup_width // 2)
    y = (screen_height // 2) - (popup_height // 2)
    popup.geometry(f"{popup_width}x{popup_height}+{x}+{y}")
    popup.grab_set()

    feature_vars = {}
    frame = ctk.CTkScrollableFrame(popup)
    frame.pack(expand=True, fill="both", padx=10, pady=10)

    col_idx = 0
    column_spacing = 30  # space between columns
    row_spacing = 5      # space between features

    for cat, feats in features_by_category.items():
        # Category label at top
        ctk.CTkLabel(
            frame, text=cat,
            font=ctk.CTkFont(family="Arial", size=11, weight="bold")
        ).grid(row=0, column=col_idx, sticky="n", pady=(0, row_spacing))

        # Features below category
        for row_idx, feat in enumerate(feats, start=1):
            var = tk.BooleanVar()
            ctk.CTkCheckBox(
                frame,
                text=feat,
                variable=var,
                border_width=1,
                font=ctk.CTkFont(family="Arial", size=11),
                width=15,
                height=15
            ).grid(row=row_idx, column=col_idx, sticky="w", pady=row_spacing)
            feature_vars[feat] = var

        # Add horizontal padding for next column
        frame.grid_columnconfigure(col_idx, pad=column_spacing)
        col_idx += 1  # move to next column

    # ----------------------------
    # Bottom Buttons
    # ----------------------------
    button_frame = ctk.CTkFrame(popup)
    button_frame.pack(side="bottom", fill="x", padx=10, pady=10)

    def check_all():
        for var in feature_vars.values():
            var.set(True)

    def clear_all():
        for var in feature_vars.values():
            var.set(False)

    def close_popup():
        popup.destroy()

    ctk.CTkButton(button_frame, text="Check All", command=check_all,
                   font=ctk.CTkFont(family="Arial", size=11)).pack(side="left", padx=5)
    ctk.CTkButton(button_frame, text="Clear All", command=clear_all,
                   font=ctk.CTkFont(family="Arial", size=11)).pack(side="left", padx=5)
    ctk.CTkButton(button_frame, text="Close", command=close_popup,
                   font=ctk.CTkFont(family="Arial", size=11)).pack(side="right", padx=5)

    # ----------------------------
    # Assign Button
    # ----------------------------
    def assign():
        selected = [f for f, v in feature_vars.items() if v.get()]
        if not selected:
            messagebox.showinfo("Assign", "No features selected.")
            return

        for name in profile_names:
            # Save selected features per profile
            features_by_profile[name] = selected
            # Update Treeview column
            item = next((iid for iid, n in itemid_to_profile.items() if n == name), None)
            if item:
                values = list(tree.item(item, "values"))
                values[-1] = ", ".join(selected)
                tree.item(item, values=values)
                # Optionally: highlight row
                tree.item(item, tags=("checked",))

        popup.destroy()


    ctk.CTkButton(button_frame, text="Assign", command=assign,
                   font=ctk.CTkFont(family="Arial", size=11)).pack(side="right", padx=5)

# ----------------------------
# Treeview Select/Unselect
# ----------------------------
def select_all_profiles(checked_state, tree, checked_icon, unchecked_icon):
    """Select all profiles in the treeview and update row color."""
    for item in checked_state:
        checked_state[item] = True
        tree.item(item, image=checked_icon, tags=("checked",))

def unselect_all_profiles(checked_state, tree, checked_icon, unchecked_icon):
    """Unselect all profiles in the treeview and restore original row color."""
    for item in checked_state:
        checked_state[item] = False
        index = tree.index(item)
        original_tag = "evenrow" if index % 2 == 0 else "oddrow"
        tree.item(item, image=unchecked_icon, tags=(original_tag,))

