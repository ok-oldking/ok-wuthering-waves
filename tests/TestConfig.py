import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import config


class TestCalculatePcExePath(unittest.TestCase):

    def test_none_path_uses_most_recently_run_executable(self):
        expected = r"C:\Games\Wuthering Waves.exe"

        with patch.object(config, "_find_most_recently_run_pc_exe", return_value=expected) as find:
            with patch.object(config, "_find_pc_exe_from_registry") as find_registry:
                result = config.calculate_pc_exe_path(None)

        find.assert_called_once_with()
        find_registry.assert_not_called()
        self.assertEqual(expected, result)

    def test_none_path_falls_back_to_registry_lookup(self):
        expected = r"C:\Games\Wuthering Waves.exe"

        with patch.object(config, "_find_most_recently_run_pc_exe", return_value=None):
            with patch.object(config, "_find_pc_exe_from_registry", return_value=expected) as find, \
                    patch.object(config, "_find_pc_exe_from_shortcuts") as shortcuts:
                result = config.calculate_pc_exe_path(None)

        find.assert_called_once_with()
        shortcuts.assert_not_called()
        self.assertEqual(expected, result)

    def test_none_path_returns_none_when_no_installation_is_found(self):
        with patch.object(config, "_find_most_recently_run_pc_exe", return_value=None):
            with patch.object(config, "_find_pc_exe_from_registry", return_value=None), \
                    patch.object(config, "_find_pc_exe_from_shortcuts", return_value=None):
                result = config.calculate_pc_exe_path(None)

        self.assertIsNone(result)

    def test_running_path_still_derives_game_executable(self):
        running_path = (
            r"C:\Games\Wuthering Waves Game\Client\Binaries"
            r"\Win64\Client-Win64-Shipping.exe"
        )

        result = config.calculate_pc_exe_path(running_path)

        self.assertEqual(r"C:\Games\Wuthering Waves Game\Wuthering Waves.exe", result)

    def test_registered_launcher_path_finds_sibling_game_folder(self):
        with tempfile.TemporaryDirectory() as temp:
            install_root = Path(temp)
            launcher = install_root / "Wuthering Waves bilibili" / "launcher.exe"
            game_exe = install_root / "Wuthering Waves Game" / "Wuthering Waves.exe"
            launcher.parent.mkdir()
            game_exe.parent.mkdir()
            game_exe.touch()

            result = config._find_pc_exe_near_registered_path(str(launcher))

        self.assertEqual(str(game_exe), result)


@unittest.skipUnless(os.name == "nt", "Windows shell links")
class TestGameShortcuts(unittest.TestCase):
    def setUp(self):
        from win32com.shell import shell, shellcon

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.desktop = root / "Desktop"
        self.programs = root / "Programs"
        self.exe = root / "Moved" / "Wuthering Waves Game" / "Wuthering Waves.exe"
        self.exe.parent.mkdir(parents=True)
        self.exe.touch()
        client = self.exe.parent / "Client/Binaries/Win64/Client-Win64-Shipping.exe"
        client.parent.mkdir(parents=True)
        client.touch()
        # Keep the real desktop and Start menu out of the test.
        folders = {shellcon.CSIDL_DESKTOPDIRECTORY: self.desktop, shellcon.CSIDL_PROGRAMS: self.programs}
        self.enterContext(patch.object(shell, "SHGetFolderPath",
                                       side_effect=lambda _, folder, *_args: str(folders.get(folder, root / "empty"))))

    def make_link(self, path, target):
        import pythoncom
        from win32com.shell import shell

        path.parent.mkdir(parents=True, exist_ok=True)
        link = pythoncom.CoCreateInstance(shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER,
                                          shell.IID_IShellLink)
        link.SetPath(str(target))
        link.QueryInterface(pythoncom.IID_IPersistFile).Save(str(path), 0)

    def test_moved_game_found_from_desktop_when_other_lookups_fail(self):
        self.make_link(self.desktop / "鸣潮.lnk", self.exe)
        with patch.object(config, "_find_most_recently_run_pc_exe", return_value=None), \
                patch.object(config, "_find_pc_exe_from_registry", return_value=None):
            self.assertEqual(str(self.exe), config.calculate_pc_exe_path(None))

    def test_broken_link_does_not_hide_start_menu_launcher(self):
        self.desktop.mkdir()
        (self.desktop / "鳴潮.lnk").write_bytes(b"invalid")
        launcher = self.exe.parent.parent / "launcher.exe"
        launcher.touch()
        self.make_link(self.programs / "Kuro" / "Wuthering Waves.lnk", launcher)
        self.assertEqual(str(self.exe), config._find_pc_exe_from_shortcuts())

    def test_missing_and_unrelated_targets_are_ignored(self):
        self.make_link(self.desktop / "鸣潮.lnk", self.desktop / "Wuthering Waves.exe")
        other = self.exe.with_name("uninstall.exe")
        other.touch()
        self.make_link(self.desktop / "Wuthering Waves.lnk", other)
        self.assertIsNone(config._find_pc_exe_from_shortcuts())

    def test_matching_exe_without_game_client_is_ignored(self):
        other = self.exe.parent.parent / self.exe.name
        other.touch()
        self.make_link(self.desktop / "鸣潮.lnk", other)
        self.assertIsNone(config._find_pc_exe_from_shortcuts())


if __name__ == "__main__":
    unittest.main()
