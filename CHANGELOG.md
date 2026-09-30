# Changelog

## 0.4.2

### Changed

- Application icon recoloured/repositioned to match [rm-5250](https://github.com/richardm90/rm-5250)'s style: the same navy (`#0F2547`) background, gold (`#D9822B`) border, orange (`#F27C24`) wordmark, and Liberation Sans "RM" wordmark at the same position, size and synthetic-Black weight. rm-5250's "5250" wordmark slot is filled by this app's existing launch-triangle badge instead, sized and positioned to match. Regenerated via new `tools/gen_icon.py`, ported from rm-5250's `tools/gen_icon.cpp` (including that project's same-day follow-up splitting the border back out to a distinct gold, separate from the wordmark's orange).

## 0.4.1

### Fixed

- The window always opened in the top-left corner of the primary monitor under GNOME. The window carried no positioning logic at all, leaving placement entirely to the window manager: Cinnamon's muffin centred it, but GNOME's mutter uses first-fit placement and drops a small window in the corner. Setting `org.gnome.mutter center-new-windows` makes no difference — placement was byte-identical with it on and off. The window now positions itself, so it no longer depends on the window manager's placement policy.

### Added

- The window position is remembered between runs, stored as `window_x`/`window_y` in the per-machine `state.json` (never in the shared `config.json`, since monitor layouts differ between machines). On first run — or when the saved position falls outside every currently-connected monitor's work area, e.g. after a monitor is unplugged — the window centres itself instead. Covered by new tests in `tests/test_config.py`.

## 0.4.0

### Added

- Split the config into a shared `config.json` and a per-machine `state.json` so a single `config.json` can be safely shared read-mostly across machines (e.g. symlinked to a network location). `config.json` now holds only the definitions — systems, functions, and the ACS/Java paths — and is rewritten *only* when you deliberately change them. The last-used system/user/function and the logging toggle move to `~/.config/rm-acs-launcher/state.json`, which is always local and is the only file written on a plain launch. Previously every launch rewrote the whole config, so machines sharing one file would clobber each other's writes (producing "config [conflicted]" copies). Both files are now written atomically (temp file + `os.replace`) and the shared file's symlink is preserved rather than replaced. Old single-file configs are migrated automatically on first save. Added `tests/test_config.py` covering the split, the no-write-on-launch guarantee, migration, and symlink preservation.

## 0.3.2

### Fixed

- "Launched successfully" reported in the status bar when a 5250 (or other `.hod`-based) session failed to open because the configured `.hod` session file did not exist — e.g. a case mismatch on a case-sensitive filesystem, where the config held `MYIBMI.COM.hod` but the file on disk was `myibmi.com.hod`. ACS exits silently with rc=0 when handed a non-existent `.hod` path, which the launcher's "still running / rc=0 ⇒ success" heuristic could not distinguish from a real launch. `launcher.launch` now validates that any `.hod` argument exists before spawning ACS and reports "Launch failed: file not found — …" otherwise. Added `tests/test_launch.py` covering the missing/existing/no-`.hod` cases.

## 0.3.1

### Fixed

- Intermittent "Logon failed (rc=-9): Picked up JAVA_TOOL_OPTIONS…" message in the status bar when authenticating a 5250 (or other logon-gated) session, even though logon had actually succeeded. The PTY prompt detector required the prompt to end with `": "` (colon + space) and expected the username and password prompts to arrive as two separate reads; depending on `os.read` chunk-boundary timing the trailing space could be split off, or the two prompts could coalesce into one chunk, so the password was never sent and the logon loop idled to its 30 s timeout and SIGKILLed the child (rc=-9). The detector now tolerates a missing trailing space and drives the password from the prompt's content (`Password`) rather than its position. Added a `tests/` suite (stdlib `unittest`, no new dependencies) covering both failure modes.

## 0.3.0

### Added

- Diagnostic launch logging. Each launch attempt is recorded to `~/.local/state/rm-acs-launcher/launcher.log` (rotating, 1 MB × 3) including the command, return code, and full stdout/stderr — useful for diagnosing launches that fail or report a spurious error in the status bar. Passwords are redacted from the log via both per-launch secret masking and a regex pass over common password flags.
- "Enable launch logging" toggle and "View log" button in Preferences. View log opens the file with the desktop's default text viewer via `xdg-open`.
- README instructions for pointing the launcher at a central configuration file via a symlink.

### Fixed

- Spurious "Launch failed (rc=1): Picked up JAVA_TOOL_OPTIONS…" message in the status bar when a launch succeeded. The JVM's informational `JAVA_TOOL_OPTIONS` notice is no longer triggered on the launch path — `JAVA_TOOL_OPTIONS` is now only set for the logon path, where output parsing genuinely needs locale-stable English text.

## 0.2.0

### Security

- Passwords are no longer placed on the ACS subprocess command line. The launcher now feeds the password to the ACS logon prompt over a pseudo-terminal, keeping it out of `/proc/<pid>/cmdline` where any local user could read it during the logon. Existing configurations using the previous default `logon_cmd` are migrated automatically; custom templates that still embed `{password}` keep working under the original behaviour.
- Tightened permissions on `~/.config/rm-acs-launcher/` to `0700` and `config.json` to `0600`. Existing installs are migrated on the next save.
- Forced `LANG=C.UTF-8` and `JAVA_TOOL_OPTIONS=-Duser.language=en` on the ACS subprocess so prompt and message parsing is locale-stable.

### Other

- Trim main window image
- Replace bundled function icons with Lucide-derived artwork; rename default fallback icon to `app-default.png` (existing configs are migrated automatically)

## 0.1.2

- Save last used system, user, and function when launching via quick access icons

## 0.1.1

- Fix dual panel icons by setting WM_CLASS and StartupWMClass
- Update application ID and keyring schema to com.github.richardm90.rm-acs-launcher

## 0.1.0

- Initial release of RM ACS Launcher
- GTK3 desktop application for launching IBM i ACS tools
- System, user, and function selection via dropdowns
- Password storage in GNOME Keyring via libsecret
- Configurable favourite quick-launch icon buttons
- Automatic logon with session-aware skip when already authenticated
- ACS launcher button for opening the default ACS GUI
- System Debugger function and auto-merge of new defaults into saved config
- ACS executable preference with `{acs_exe}` placeholder support
- Desktop integration with install/uninstall scripts (XDG conventions)
- Application icon with launcher badge
- Version numbering with status bar display
