import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import config
from ok.util.config import Config
from ok.util.GlobalConfig import GlobalConfig
from src import game_launcher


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
            with patch.object(config, "_find_pc_exe_from_registry", return_value=expected) as find:
                result = config.calculate_pc_exe_path(None)

        find.assert_called_once_with()
        self.assertEqual(expected, result)

    def test_none_path_returns_none_when_no_installation_is_found(self):
        with patch.object(config.og, "global_config", None), \
                patch.object(config, "_find_most_recently_run_pc_exe", return_value=None):
            with patch.object(config, "_find_pc_exe_from_registry", return_value=None):
                result = config.calculate_pc_exe_path(None)

        self.assertIsNone(result)

    def test_running_path_still_derives_game_executable(self):
        with tempfile.TemporaryDirectory() as temp:
            client = Path(temp) / "Client/Binaries/Win64/Client-Win64-Shipping.exe"
            client.parent.mkdir(parents=True)
            client.touch()
            exe = Path(temp) / "Wuthering Waves.exe"
            exe.touch()
            with patch.object(config, "_find_most_recently_run_pc_exe") as find:
                self.assertEqual(str(exe), config.calculate_pc_exe_path(str(client)))
            find.assert_not_called()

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


class TestGameFolder(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(Config, 'config_folder', str(root / 'configs')))
        self.enterContext(patch.object(config, '_find_most_recently_run_pc_exe', return_value=None))
        self.registry = self.enterContext(patch.object(config, '_find_pc_exe_from_registry', return_value=None))
        self.enterContext(patch.object(config.og, 'global_config', GlobalConfig([config.basic_config_option])))
        self.settings = config.og.global_config.get_config(config.basic_config_option.name)
        self.exe = root / "迁移后" / "Wuthering Waves Game" / "Wuthering Waves.exe"
        self.client = self.exe.parent / "Client/Binaries/Win64/Client-Win64-Shipping.exe"
        self.client.parent.mkdir(parents=True)
        self.client.touch()
        self.exe.touch()

    def test_split_install_prefers_selected_bundle_over_legacy_path(self):
        launcher = self.exe.parents[2] / 'Launcher'
        cache = launcher / 'kr_game_cache'
        cache.mkdir(parents=True)
        (cache / 'kr_game_temp.bin').touch()
        other = self.exe.parents[2] / 'Old'
        client = other / 'Client/Binaries/Win64/Client-Win64-Shipping.exe'
        client.parent.mkdir(parents=True)
        client.touch()
        (other / self.exe.name).touch()
        prefs = {'installDirPath': str(other), 'resources': json.dumps([
            {'bundleName': 'SD', 'installDirPath': str(other)},
            {'bundleName': 'HD', 'installDirPath': str(self.exe.parent)},
        ])}
        state = {'recentGames': {'Aki': {'bundleName': 'HD'}}}
        with patch.object(game_launcher, '_read_launcher_config', side_effect=[prefs, state]):
            self.assertEqual(str(self.exe), config._find_pc_exe_near_registered_path(str(launcher)))
        with patch.object(game_launcher, '_read_launcher_config', side_effect=[prefs, {}]):
            self.assertIsNone(game_launcher.find_launcher_game_exe(launcher))

    def test_invalid_bundle_list_can_use_valid_legacy_folder(self):
        launcher = self.exe.parents[2] / 'Launcher'
        cache = launcher / 'kr_game_cache'
        cache.mkdir(parents=True)
        (cache / 'kr_game_temp.bin').touch()
        prefs = {'installDirPath': str(self.exe.parent), 'resources': 'invalid'}
        with patch.object(game_launcher, '_read_launcher_config', return_value=prefs):
            self.assertEqual(str(self.exe), game_launcher.find_launcher_game_exe(launcher))

    def test_saved_folder_survives_restart_and_stale_device_path(self):
        self.settings[config.GAME_FOLDER] = str(self.exe.parent)
        config.og.global_config = GlobalConfig([config.basic_config_option])
        self.assertEqual(str(self.exe), config.calculate_pc_exe_path(None))
        old_client = self.exe.parent.parent / "Old/Client/Binaries/Win64/Client-Win64-Shipping.exe"
        self.assertEqual(str(self.exe), config.calculate_pc_exe_path(str(old_client)))

    def test_automatic_lookup_still_wins(self):
        self.settings[config.GAME_FOLDER] = str(self.exe.parent)
        self.registry.return_value = r"C:\Games\Wuthering Waves.exe"
        self.assertEqual(self.registry.return_value, config.calculate_pc_exe_path(None))

    def test_launcher_directory_does_not_replace_valid_setting(self):
        self.settings[config.GAME_FOLDER] = str(self.exe.parent)
        launcher = self.exe.parent.parent / 'launcher.exe'
        launcher.touch()
        self.settings[config.GAME_FOLDER] = str(launcher.parent)
        self.assertEqual(str(self.exe.parent), self.settings[config.GAME_FOLDER])

    def test_disappearing_client_and_reset(self):
        self.settings[config.GAME_FOLDER] = str(self.exe.parent)
        self.client.unlink()
        self.assertIsNone(config.calculate_pc_exe_path(None))
        self.client.touch()
        self.settings[config.GAME_FOLDER] = ''
        self.assertIsNone(config.calculate_pc_exe_path(None))


if __name__ == "__main__":
    unittest.main()
