import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path

import numpy as np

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

    def test_legacy_serial_does_not_enable_a_profile(self):
        config = {'Teleport to Boss': picker.FIELD, picker.KEYS[picker.FIELD]: 11}
        self.assertIsNone(picker.selected(config))
        self.assertIsNone(picker.profile(config))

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
