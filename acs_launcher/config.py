import json
import os
import copy
import tempfile

CONFIG_DIR = os.path.expanduser("~/.config/rm-acs-launcher")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")
STATE_FILE = os.path.join(CONFIG_DIR, "state.json")
ICONS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data", "icons",
)

# The config is split across two files so a single config.json can be shared
# read-mostly across machines (e.g. via a symlink to a network location):
#   - CONFIG_FILE  holds SHARED_KEYS: the system/function definitions and the
#     ACS/Java paths. Rewritten only when you deliberately edit systems,
#     functions or preferences — never on a plain launch.
#   - STATE_FILE   holds STATE_KEYS: per-machine runtime state (which system/
#     user/function was last used, logging on/off). Always local, written on
#     every launch, so launches never touch the shared file and can't collide
#     with another machine writing it.
# Both are written atomically (temp file + os.replace) so even a rare
# concurrent write of the shared file can't leave a half-written JSON.
SHARED_KEYS = (
    "acs_exe_path", "acs_jar_path", "java_path", "java_opts",
    "logon_cmd", "systems", "functions",
)
STATE_KEYS = (
    "last_system", "last_user", "last_function", "enable_logging",
    "window_x", "window_y",
)

DEFAULT_FUNCTIONS = [
    {
        "id": "5250",
        "label": "5250 Terminal Emulator",
        "launch_cmd": "{acs_exe} {hod_file}",
        "requires_logon": True,
        "system_fields": ["hod_file"],
        "is_favourite": True,
        "icon_path": "5250.png",
    },
    {
        "id": "rss",
        "label": "Run SQL Scripts",
        "launch_cmd": "{java} -jar {acs_jar} /plugin=rss /system={system}",
        "requires_logon": True,
        "system_fields": [],
        "is_favourite": True,
        "icon_path": "rss.png",
    },
    {
        "id": "db2",
        "label": "Database Management",
        "launch_cmd": "{java} -jar {acs_jar} /plugin=db2 /system={system}",
        "requires_logon": True,
        "system_fields": [],
        "is_favourite": True,
        "icon_path": "db2.png",
    },
    {
        "id": "ifs",
        "label": "IFS Browser",
        "launch_cmd": "{java} -jar {acs_jar} /plugin=ifs /system={system}",
        "requires_logon": True,
        "system_fields": [],
        "is_favourite": True,
        "icon_path": "ifs.png",
    },
    {
        "id": "splf",
        "label": "Printer Output (Spool Files)",
        "launch_cmd": "{java} -jar {acs_jar} /plugin=splf /system={system}",
        "requires_logon": True,
        "system_fields": [],
        "is_favourite": True,
        "icon_path": "splf.png",
    },
    {
        "id": "rmtcmd",
        "label": "Remote Command",
        "launch_cmd": "{java} -jar {acs_jar} /plugin=rmtcmd /system={system}",
        "requires_logon": True,
        "system_fields": [],
        "is_favourite": False,
        "icon_path": "app-default.png",
    },
    {
        "id": "ssh",
        "label": "SSH Terminal",
        "launch_cmd": "{java} -jar {acs_jar} /plugin=ssh /system={system}",
        "requires_logon": False,
        "system_fields": [],
        "is_favourite": False,
        "icon_path": "app-default.png",
    },
    {
        "id": "cfg",
        "label": "System Configuration",
        "launch_cmd": "{java} -jar {acs_jar} /plugin=cfg /system={system}",
        "requires_logon": False,
        "system_fields": [],
        "is_favourite": False,
        "icon_path": "app-default.png",
    },
    {
        "id": "keyman",
        "label": "Certificate Management",
        "launch_cmd": "{java} -jar {acs_jar} /plugin=keyman /system={system}",
        "requires_logon": False,
        "system_fields": [],
        "is_favourite": False,
        "icon_path": "app-default.png",
    },
    {
        "id": "l1c",
        "label": "Navigator for i",
        "launch_cmd": "{java} -jar {acs_jar} /plugin=l1c /system={system}",
        "requires_logon": True,
        "system_fields": [],
        "is_favourite": False,
        "icon_path": "app-default.png",
    },
    {
        "id": "sysdbg",
        "label": "System Debugger",
        "launch_cmd": "{java} -jar {acs_jar} /plugin=sysdbg /system={system} /user={user}",
        "requires_logon": False,
        "system_fields": [],
        "is_favourite": True,
        "icon_path": "sysdbg.png",
    },
]

# Old default carried by configs from before the PTY-based logon flow.
# Configs matching this exactly are migrated to the new default on load so
# the password no longer appears in the ACS subprocess argv.
_LEGACY_LOGON_CMD = "{acs_exe} /plugin=logon /system={system} /userid={user} /password={password} /auth"


DEFAULT_CONFIG = {
    "acs_exe_path": "/opt/ibm/iAccessClientSolutions/Start_Programs/Linux_x86-64/acslaunch_linux-64",
    "acs_jar_path": "/opt/ibm/iAccessClientSolutions/acsbundle.jar",
    "java_path": "/usr/bin/java",
    "java_opts": "-Xmx1024m",
    "logon_cmd": "{acs_exe} /plugin=logon /system={system} /userid={user} /auth /gui=0",
    "systems": [],
    "functions": DEFAULT_FUNCTIONS,
    "last_system": "",
    "last_user": "",
    "last_function": "",
    "enable_logging": True,
    # None until the window has been placed once; see MainWindow._restore_window_position.
    "window_x": None,
    "window_y": None,
}


def _read_json(path):
    """Return the parsed JSON at `path`, or {} if missing/unreadable."""
    try:
        with open(path, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _atomic_write_json(path, data, mode):
    """Write `data` as JSON to `path` atomically, preserving symlinks.

    Writes to a temp file in the *resolved* target's directory then
    os.replace()s it into place, so a shared config.json (which may be a
    symlink to a network file) is never left half-written and the symlink
    itself is not clobbered by a regular file.
    """
    real = os.path.realpath(path)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(real), prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, indent=2)
        os.chmod(tmp, mode)
        os.replace(tmp, real)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def load_config():
    """Load config from disk, returning defaults for missing keys.

    Merges the shared file (CONFIG_FILE, SHARED_KEYS) with the per-machine
    state file (STATE_FILE, STATE_KEYS). For backward compatibility with the
    old single-file format, STATE_KEYS still present in CONFIG_FILE are used
    when STATE_FILE does not exist yet; they migrate into STATE_FILE on the
    next save.
    """
    config = copy.deepcopy(DEFAULT_CONFIG)
    saved = _read_json(CONFIG_FILE)
    for key in config:
        if key in saved:
            config[key] = saved[key]
    # Per-machine state overrides whatever the shared file happened to carry.
    state = _read_json(STATE_FILE)
    for key in STATE_KEYS:
        if key in state:
            config[key] = state[key]
    # Migrate the old logon_cmd default to the new PTY-friendly one.
    # Custom user templates (anything that doesn't match the old default
    # exactly) are left untouched.
    if config.get("logon_cmd") == _LEGACY_LOGON_CMD:
        config["logon_cmd"] = DEFAULT_CONFIG["logon_cmd"]
    # Add any new default functions not present in the saved config
    saved_ids = {fn["id"] for fn in config["functions"]}
    for fn in DEFAULT_FUNCTIONS:
        if fn["id"] not in saved_ids:
            config["functions"].append(copy.deepcopy(fn))
    # Migrate the old default-icon filename
    for fn in config["functions"]:
        if fn.get("icon_path") == "acs-logo.png":
            fn["icon_path"] = "app-default.png"
    return config


def save_config(config):
    """Persist config, splitting shared definitions from per-machine state.

    STATE_FILE (local, per-machine) is written on every call. CONFIG_FILE
    (potentially a shared/symlinked file) is written only when its SHARED_KEYS
    actually differ from what is on disk, or when an old-format file still
    carries STATE_KEYS that need stripping out. This keeps plain launches —
    which only change last_*/state — from ever rewriting the shared file, so
    multiple machines can share it without colliding.
    """
    os.makedirs(CONFIG_DIR, exist_ok=True)
    os.chmod(CONFIG_DIR, 0o700)

    # Per-machine runtime state — always local, always written.
    state = {k: config[k] for k in STATE_KEYS if k in config}
    _atomic_write_json(STATE_FILE, state, 0o600)

    # Shared definitions — write only if they changed (or need migrating).
    shared = {k: config[k] for k in SHARED_KEYS if k in config}
    on_disk = _read_json(CONFIG_FILE)
    on_disk_shared = {k: on_disk[k] for k in SHARED_KEYS if k in on_disk}
    stale_state_keys = any(k in on_disk for k in STATE_KEYS)
    if shared != on_disk_shared or stale_state_keys or not os.path.exists(CONFIG_FILE):
        _atomic_write_json(CONFIG_FILE, shared, 0o644)


def get_system(config, system_name):
    """Find a system dict by name, or None."""
    for s in config["systems"]:
        if s["name"] == system_name:
            return s
    return None


def get_function(config, function_id):
    """Find a function dict by id, or None."""
    for fn in config["functions"]:
        if fn["id"] == function_id:
            return fn
    return None


def get_default_icon(function_id):
    """Return the default icon_path for a built-in function, or empty string."""
    for fn in DEFAULT_FUNCTIONS:
        if fn["id"] == function_id:
            return fn.get("icon_path", "")
    return ""


def resolve_icon_path(icon_path, function_id=None):
    """Resolve an icon path. Bare filenames are looked up in the bundled icons dir.
    If icon_path is empty and function_id is given, falls back to the built-in default."""
    if not icon_path and function_id:
        icon_path = get_default_icon(function_id)
    if not icon_path:
        return ""
    if os.path.sep not in icon_path and "/" not in icon_path:
        return os.path.join(ICONS_DIR, icon_path)
    return icon_path


def system_has_required_fields(system, function):
    """Check if a system has all custom fields required by a function."""
    fields = system.get("fields", {})
    for field_name in function.get("system_fields", []):
        if not fields.get(field_name):
            return False
    return True
