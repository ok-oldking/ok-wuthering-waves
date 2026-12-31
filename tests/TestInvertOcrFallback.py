import unittest
from unittest.mock import Mock
from types import SimpleNamespace

import numpy as np

from src.task.BaseWWTask import BaseWWTask, invert_for_ocr
from src.task.FarmEchoTask import FarmEchoTask


def make_base_task():
    task = BaseWWTask.__new__(BaseWWTask)
    task.log_debug = Mock()
    return task


class TestInvertOcrFallback(unittest.TestCase):

    def test_invert_for_ocr_inverts_pixels_and_handles_none(self):
        self.assertIsNone(invert_for_ocr(None))
        image = np.array([[0, 128, 255]], dtype=np.uint8)
        np.testing.assert_array_equal(np.array([[255, 127, 0]], dtype=np.uint8),
                                      invert_for_ocr(image))

    def test_ocr_match_with_invert_retries_inverted_after_an_empty_match(self):
        task = make_base_task()
        box = SimpleNamespace(name='吸收')
        task.ocr = Mock(side_effect=[[], [box]])

        found = task.ocr_match_with_invert(box='pickup', match=['吸收'], name='pickup_text')

        self.assertEqual([box], found)
        self.assertEqual(2, task.ocr.call_count)
        self.assertIs(invert_for_ocr, task.ocr.call_args.kwargs['frame_processor'])

    def test_ocr_match_with_invert_does_not_retry_after_a_normal_match(self):
        task = make_base_task()
        box = SimpleNamespace(name='吸收')
        task.ocr = Mock(return_value=[box])

        found = task.ocr_match_with_invert(box='pickup', match=['吸收'])

        self.assertEqual([box], found)
        task.ocr.assert_called_once()

    def test_ocr_match_with_invert_does_not_override_an_existing_processor(self):
        task = make_base_task()
        task.ocr = Mock(return_value=[])
        processor = Mock()

        task.ocr_match_with_invert(box='pickup', match=['吸收'], frame_processor=processor)

        task.ocr.assert_called_once()
        self.assertIs(processor, task.ocr.call_args.kwargs['frame_processor'])

    def test_boss_name_falls_back_to_inverted_ocr_when_normal_read_is_too_short(self):
        task = FarmEchoTask.__new__(FarmEchoTask)
        normal = [SimpleNamespace(name='V')]
        inverted = [SimpleNamespace(name='伪作的神王')]
        task.ocr = Mock(side_effect=[normal, inverted])

        texts = task.ocr_boss_name(box='boss')

        self.assertEqual(inverted, texts)
        self.assertEqual(2, task.ocr.call_count)
        self.assertIs(invert_for_ocr, task.ocr.call_args.kwargs['frame_processor'])

    def test_boss_name_keeps_normal_ocr_when_it_already_reads_enough_text(self):
        task = FarmEchoTask.__new__(FarmEchoTask)
        normal = [SimpleNamespace(name='罗蕾莱')]
        task.ocr = Mock(return_value=normal)

        texts = task.ocr_boss_name(box='boss')

        self.assertEqual(normal, texts)
        task.ocr.assert_called_once()

    def test_boss_name_keeps_normal_result_when_inverted_read_is_not_better(self):
        task = FarmEchoTask.__new__(FarmEchoTask)
        normal = [SimpleNamespace(name='V')]
        inverted = [SimpleNamespace(name='X')]
        task.ocr = Mock(side_effect=[normal, inverted])

        texts = task.ocr_boss_name(box='boss')

        self.assertEqual(normal, texts)
        self.assertEqual(2, task.ocr.call_count)


if __name__ == '__main__':
    unittest.main()
