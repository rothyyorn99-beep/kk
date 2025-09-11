import time

# Map feature names to functions
def ad_blocker(profile_name, log, stop_event):
    log(f"{profile_name} -> Executing Ad Blocker")
    time.sleep(5)

def incognito(profile_name, log, stop_event):
    log(f"{profile_name} -> Executing Incognito")
    time.sleep(5)

def vpn(profile_name, log, stop_event):
    log(f"{profile_name} -> Executing VPN")
    time.sleep(5)

def dark_mode(profile_name, log, stop_event):
    log(f"{profile_name} -> Executing Dark Mode")
    time.sleep(5)

def developer_mode(profile_name, log, stop_event):
    log(f"{profile_name} -> Executing Developer Mode")
    time.sleep(5)

def extensions_enabled(profile_name, log, stop_event):
    log(f"{profile_name} -> Executing Extensions Enabled")
    time.sleep(5)

# Map JSON feature names to functions
FEATURE_FUNCTIONS = {
    "Ad Blocker": ad_blocker,
    "Incognito": incognito,
    "VPN": vpn,
    "Dark Mode": dark_mode,
    "Developer Mode": developer_mode,
    "Extensions Enabled": extensions_enabled
}

def execute_features(profile_name, features_by_profile, log, stop_event, update_status_callback=None):
    features = features_by_profile.get(profile_name, [])
    for feature in features:
        if stop_event.is_set():
            if update_status_callback:
                update_status_callback(profile_name, "Stopped")
            log(f"{profile_name} stopped before executing {feature}")
            return

        if update_status_callback:
            update_status_callback(profile_name, f"Running {feature}")

        # Call the actual function if it exists
        func = FEATURE_FUNCTIONS.get(feature)
        if func:
            func(profile_name, log, stop_event)
        else:
            log(f"{profile_name} -> Feature {feature} not implemented, simulating...")
            time.sleep(5)

    if update_status_callback:
        update_status_callback(profile_name, "Done")
