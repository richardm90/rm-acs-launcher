import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from acs_launcher import config  # noqa: E402


class ConfigSplitTest(unittest.TestCase):
    """The shared/local config split (config.json vs state.json)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._orig = (config.CONFIG_DIR, config.CONFIG_FILE, config.STATE_FILE)
        config.CONFIG_DIR = self.tmp
        config.CONFIG_FILE = os.path.join(self.tmp, "config.json")
        config.STATE_FILE = os.path.join(self.tmp, "state.json")

    def tearDown(self):
        config.CONFIG_DIR, config.CONFIG_FILE, config.STATE_FILE = self._orig
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _cfg(self):
        c = config.load_config()  # defaults on an empty dir
        c["systems"] = [{"name": "SYS1", "users": ["u1"], "fields": {}}]
        c["last_system"] = "SYS1"
        c["last_user"] = "u1"
        c["last_function"] = "5250"
        return c

    def test_save_splits_shared_and_state(self):
        config.save_config(self._cfg())
        shared = json.load(open(config.CONFIG_FILE))
        state = json.load(open(config.STATE_FILE))
        # Shared file carries definitions, not runtime state.
        self.assertIn("systems", shared)
        for k in config.STATE_KEYS:
            self.assertNotIn(k, shared)
        # State file carries runtime state, not definitions.
        self.assertEqual(state["last_system"], "SYS1")
        for k in config.SHARED_KEYS:
            self.assertNotIn(k, state)

    def test_roundtrip(self):
        config.save_config(self._cfg())
        loaded = config.load_config()
        self.assertEqual(loaded["systems"][0]["name"], "SYS1")
        self.assertEqual(loaded["last_user"], "u1")

    def test_launch_save_does_not_touch_shared_file(self):
        c = self._cfg()
        config.save_config(c)
        before = os.stat(config.CONFIG_FILE)
        # Simulate a launch: only runtime state changes.
        c["last_user"] = "u2"
        config.save_config(c)
        after = os.stat(config.CONFIG_FILE)
        # Same inode + mtime => the shared file was not rewritten.
        self.assertEqual(before.st_ino, after.st_ino)
        self.assertEqual(before.st_mtime_ns, after.st_mtime_ns)
        # ...but the new state was persisted.
        self.assertEqual(config.load_config()["last_user"], "u2")

    def test_shared_edit_rewrites_shared_file(self):
        c = self._cfg()
        config.save_config(c)
        before_ino = os.stat(config.CONFIG_FILE).st_ino
        c["systems"].append({"name": "SYS2", "users": [], "fields": {}})
        config.save_config(c)
        after = json.load(open(config.CONFIG_FILE))
        self.assertEqual([s["name"] for s in after["systems"]], ["SYS1", "SYS2"])
        # atomic replace swaps the inode
        self.assertNotEqual(before_ino, os.stat(config.CONFIG_FILE).st_ino)

    def test_migrates_old_single_file_format(self):
        # Old format: one config.json holding shared keys AND state keys.
        old = {
            "systems": [{"name": "SYS1", "users": ["u1"], "fields": {}}],
            "functions": [],
            "last_system": "SYS1",
            "last_user": "u1",
            "enable_logging": False,
        }
        with open(config.CONFIG_FILE, "w") as f:
            json.dump(old, f)
        self.assertFalse(os.path.exists(config.STATE_FILE))

        loaded = config.load_config()
        self.assertEqual(loaded["last_system"], "SYS1")   # read from old file
        self.assertFalse(loaded["enable_logging"])

        config.save_config(loaded)
        shared = json.load(open(config.CONFIG_FILE))
        state = json.load(open(config.STATE_FILE))
        for k in config.STATE_KEYS:                        # stripped from shared
            self.assertNotIn(k, shared)
        self.assertEqual(state["last_system"], "SYS1")     # migrated to state

    def test_shared_file_symlink_is_preserved(self):
        # config.json is a symlink to a file elsewhere (the network case).
        target_dir = tempfile.mkdtemp()
        try:
            target = os.path.join(target_dir, "shared.json")
            with open(target, "w") as f:
                json.dump({"systems": []}, f)
            os.symlink(target, config.CONFIG_FILE)

            c = self._cfg()
            config.save_config(c)

            # The symlink still exists (not clobbered by a regular file)...
            self.assertTrue(os.path.islink(config.CONFIG_FILE))
            # ...and the write went through to the real target.
            self.assertEqual(
                json.load(open(target))["systems"][0]["name"], "SYS1"
            )
        finally:
            shutil.rmtree(target_dir, ignore_errors=True)

    def test_window_position_is_per_machine_state(self):
        c = self._cfg()
        c["window_x"], c["window_y"] = 2500, 600
        config.save_config(c)

        state = json.load(open(config.STATE_FILE))
        shared = json.load(open(config.CONFIG_FILE))
        # The position is local to this machine, so it must never reach the
        # shared file — monitor layouts differ between machines.
        self.assertEqual((state["window_x"], state["window_y"]), (2500, 600))
        self.assertNotIn("window_x", shared)
        self.assertNotIn("window_y", shared)

        loaded = config.load_config()
        self.assertEqual((loaded["window_x"], loaded["window_y"]), (2500, 600))

    def test_window_position_defaults_to_none(self):
        # No saved position => the window centres itself on first run.
        loaded = config.load_config()
        self.assertIsNone(loaded["window_x"])
        self.assertIsNone(loaded["window_y"])


class WindowPositionTest(unittest.TestCase):
    """The off-screen guard for a restored window position."""

    def test_point_on_a_monitor(self):
        import gi
        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gdk
        from acs_launcher.window import MainWindow

        display = Gdk.Display.get_default()
        if display is None or display.get_n_monitors() == 0:
            self.skipTest("no display")

        area = display.get_monitor(0).get_workarea()
        self.assertTrue(MainWindow._point_on_a_monitor(area.x, area.y))
        # Far outside any plausible layout, e.g. a monitor since unplugged.
        self.assertFalse(MainWindow._point_on_a_monitor(1_000_000, 1_000_000))


if __name__ == "__main__":
    unittest.main()
