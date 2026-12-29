import unittest
from unittest.mock import Mock, patch
from tempfile import TemporaryDirectory
from pathlib import Path

import numpy as np

from ok import Config
from src.task import boss_picker as picker
from src.task.FarmEchoTask import FarmEchoTask


class TestBossPicker(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        store = patch.object(picker, 'CUSTOM', Path(temp.name))
        store.start()
        self.addCleanup(store.stop)

    def test_portraits_have_transparent_corners_and_preserve_recognition_pixels(self):
        for mode, count in ((picker.WEEKLY, 12), (picker.FIELD, 25)):
            catalog = picker.catalog(mode)
            self.assertEqual(len(catalog), count)
            for name, image in catalog.values():
                before = image.copy()
                icon = picker.portrait_icon(image, name)
                self.assertTrue(np.array_equal(before, image))
                self.assertEqual(icon[0, 0, 3], 0)
                self.assertEqual(icon[-1, -1, 3], 0)
                self.assertGreater(np.mean(icon[:, :, 3] == 255), .25)

    def test_missing_template_stops_instead_of_shifting_the_catalog(self):
        picker._templates.cache_clear()
        with patch.object(picker, 'read_feature_crops', return_value=({}, {}, None, False, set())):
            with self.assertRaisesRegex(RuntimeError, 'boss_picker_weekly_01'):
                picker.catalog(picker.WEEKLY)

    def test_import_uses_the_existing_book_button(self):
        button, = picker._templates((picker.Labels.boss_proceed.value,))
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        sample = picker.catalog(picker.WEEKLY)[4][1]
        frame[444:556, 750:1198] = sample
        height, width = button.shape[:2]
        top = 500 - height // 2
        frame[top:top+height, 1800:1800+width] = button
        path = picker.CUSTOM / 'book.png'
        path.write_bytes(picker.cv2.imencode('.png', frame)[1].tobytes())
        rows = picker.import_rows(path)
        self.assertEqual(len(rows), 1)
        self.assertTrue(np.array_equal(rows[0], sample))

    def test_legacy_serial_does_not_enable_a_profile(self):
        config = {'Teleport to Boss': picker.FIELD, picker.KEYS[picker.FIELD]: 11}
        self.assertIsNone(picker.selected(config))
        self.assertIsNone(picker.profile(config))

    def test_portrait_selection_survives_config_reload(self):
        self.enterContext(patch.object(Config, 'config_folder', str(picker.CUSTOM)))
        task = FarmEchoTask(Mock(), None)
        task.load_config()
        for mode, code in ((picker.FIELD, 11), (picker.WEEKLY, 3)):
            with self.subTest(mode=mode):
                task.config['Teleport to Boss'] = mode
                task.config[picker.KEYS[mode]] = 7
                task.config[picker.IDS[mode]] = code

                task.load_config()
                target = picker.selected(task.config)
                self.assertIsNotNone(target)
                self.assertEqual(target[:2], (mode, code))
                self.assertEqual(task.config[picker.KEYS[mode]], 7)

    def test_fenrico_profile_is_scoped_to_the_run(self):
        class ChineseTask(FarmEchoTask):
            game_lang = 'zh_CN'

        task = ChineseTask.__new__(ChineseTask)
        task.config = {'Teleport to Boss': picker.FIELD, picker.IDS[picker.FIELD]: 11, 'Boss': 'Lorelei'}

        def farm(retries):
            self.assertEqual(task._boss_profile(), 'Fenrico')
            self.assertEqual(task.config['Boss'], 'Lorelei')
            raise RuntimeError('cancelled')

        task._farm_rounds = farm
        with self.assertRaisesRegex(RuntimeError, 'cancelled'):
            task.do_run()
        self.assertEqual(task._boss_profile(), 'Lorelei')

    def test_weekly_name_and_no_numeric_fallback_for_missing_entry(self):
        config = {'Teleport to Boss': picker.WEEKLY, picker.IDS[picker.WEEKLY]: 4}
        self.assertEqual(picker.selected(config)[2], '虚妄诞生之种')
        config[picker.IDS[picker.WEEKLY]] = 1000
        with self.assertRaises(RuntimeError):
            picker.selected(config)

    def test_custom_entry_is_separate_from_builtin_ids(self):
        sample = picker.catalog(picker.WEEKLY)[4][1].copy()
        code = picker.add_entry(picker.FIELD, 'Test', sample)
        self.assertGreaterEqual(code, 1000)
        self.assertEqual(picker.catalog(picker.FIELD)[code][0], 'Test')
        with self.assertRaises(ValueError):
            picker.add_entry(picker.FIELD, 'Test', sample)

    def test_two_similar_bosses_need_matching_titles(self):
        catalog = picker.catalog(picker.FIELD)
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        frame[444:556, 750:1198] = catalog[18][1]
        self.assertTrue(picker.matches(frame, 500, catalog[18][1]))
        self.assertFalse(picker.matches(frame, 500, catalog[19][1]))
