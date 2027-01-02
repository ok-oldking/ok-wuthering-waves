import logging
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np

from ok import TaskDisabledException, FinishedException
from src.task.BaseWWTask import BaseWWTask, invert_for_ocr
from src.task.FarmEchoTask import FarmEchoTask


BOSS_DICT = {
    '伪作的神王': {'name': r'伪作的神王'},
    '异构武装': {'name': r'(异构武装|加尔古耶)'},
    '荣耀狮像': {'name': r'(狮像|亚狮诺索)'},
    '罗蕾莱': {'name': r'(罗蕾莱|夜之女皇)'},
}


def make_boss_task():
    task = FarmEchoTask.__new__(FarmEchoTask)
    task.boss_dict = BOSS_DICT
    return task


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

    def test_ocr_match_with_invert_propagates_task_cancellation(self):
        task = make_base_task()
        task.ocr = Mock(side_effect=[[], TaskDisabledException()])

        with self.assertRaises(TaskDisabledException):
            task.ocr_match_with_invert(box='pickup', match=['吸收'])

    def test_ocr_match_with_invert_propagates_finished_before_retry(self):
        task = make_base_task()
        task.ocr = Mock(side_effect=FinishedException())

        with self.assertRaises(FinishedException):
            task.ocr_match_with_invert(box='pickup', match=['吸收'])

        task.ocr.assert_called_once()

    def test_ocr_match_with_invert_propagates_finished_on_retry(self):
        task = make_base_task()
        task.ocr = Mock(side_effect=[[], FinishedException()])

        with self.assertRaises(FinishedException):
            task.ocr_match_with_invert(box='pickup', match=['吸收'])

        self.assertEqual(2, task.ocr.call_count)

    def test_boss_name_falls_back_to_inverted_ocr_when_normal_read_is_too_short(self):
        task = make_boss_task()
        normal = [SimpleNamespace(name='V')]
        inverted = [SimpleNamespace(name='伪作的神王')]
        task.ocr = Mock(side_effect=[normal, inverted])

        texts = task.ocr_boss_name(box='boss')

        self.assertEqual(inverted, texts)
        self.assertEqual(2, task.ocr.call_count)
        self.assertIs(invert_for_ocr, task.ocr.call_args.kwargs['frame_processor'])

    def test_boss_name_keeps_normal_ocr_when_it_already_matches_known_boss(self):
        task = make_boss_task()
        normal = [SimpleNamespace(name='罗蕾莱')]
        task.ocr = Mock(return_value=normal)

        texts = task.ocr_boss_name(box='boss')

        self.assertEqual(normal, texts)
        task.ocr.assert_called_once()

    def test_boss_name_prefers_known_boss_over_longer_unrelated_inverted_text(self):
        task = make_boss_task()
        normal = [SimpleNamespace(name='Lv.90伪作的神')]
        inverted = [SimpleNamespace(name='无关文字很长很长很长')]
        task.ocr = Mock(side_effect=[normal, inverted])

        texts = task.ocr_boss_name(box='boss')

        self.assertEqual(normal, texts)
        self.assertEqual(2, task.ocr.call_count)

    def test_boss_name_keeps_normal_result_when_inverted_read_is_not_better(self):
        task = make_boss_task()
        normal = [SimpleNamespace(name='V')]
        inverted = [SimpleNamespace(name='X')]
        task.ocr = Mock(side_effect=[normal, inverted])

        texts = task.ocr_boss_name(box='boss')

        self.assertEqual(normal, texts)
        self.assertEqual(2, task.ocr.call_count)

    def test_boss_name_ignores_failed_second_pass(self):
        task = make_boss_task()
        normal = [SimpleNamespace(name='Lv.90')]
        task.ocr = Mock(side_effect=[normal, RuntimeError('ocr crashed')])

        texts = task.ocr_boss_name(box='boss')

        self.assertEqual(normal, texts)
        self.assertEqual(2, task.ocr.call_count)

    def test_boss_name_propagates_task_cancellation_on_first_pass(self):
        task = make_boss_task()
        task.ocr = Mock(side_effect=TaskDisabledException())

        with self.assertRaises(TaskDisabledException):
            task.ocr_boss_name(box='boss')

    def test_boss_name_propagates_task_cancellation_on_second_pass(self):
        task = make_boss_task()
        task.ocr = Mock(side_effect=[[SimpleNamespace(name='Lv.90')], TaskDisabledException()])

        with self.assertRaises(TaskDisabledException):
            task.ocr_boss_name(box='boss')

    def test_boss_name_propagates_finished_before_retry(self):
        task = make_boss_task()
        task.ocr = Mock(side_effect=FinishedException())

        with self.assertRaises(FinishedException):
            task.ocr_boss_name(box='boss')

        task.ocr.assert_called_once()

    def test_boss_name_propagates_finished_on_second_pass(self):
        task = make_boss_task()
        task.ocr = Mock(side_effect=[[SimpleNamespace(name='Lv.90')], FinishedException()])

        with self.assertRaises(FinishedException):
            task.ocr_boss_name(box='boss')

        self.assertEqual(2, task.ocr.call_count)

    def test_boss_name_recovers_when_first_pass_errors(self):
        task = make_boss_task()
        inverted = [SimpleNamespace(name='伪作的神王')]
        task.ocr = Mock(side_effect=[RuntimeError('ocr crashed'), inverted])

        texts = task.ocr_boss_name(box='boss')

        self.assertEqual(inverted, texts)


class TestBrightBackgroundOcr(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from PIL import Image, ImageDraw, ImageFilter, ImageFont
            import onnxocr
            from onnxocr.onnx_paddleocr import ONNXPaddleOcr
        except ImportError as error:
            raise unittest.SkipTest(f'OCR runtime unavailable: {error}')
        cls.Image = Image
        cls.ImageDraw = ImageDraw
        cls.ImageFilter = ImageFilter
        cls.ImageFont = ImageFont
        cls.font_path = Path(onnxocr.__file__).with_name('fonts') / 'simfang.ttf'
        cls.engine = ONNXPaddleOcr(use_angle_cls=False, logger=logging.getLogger('test_bright_ocr'),
                                   use_npu=False, use_openvino=True)

    def make_bright_image(self, text):
        Image = self.Image
        base = Image.new('RGB', (1100, 140), (220, 215, 190))
        draw = self.ImageDraw.Draw(base)
        for x in range(0, 1100, 40):
            draw.rectangle((x, 0, x + 20, 140), fill=(238, 232, 208))
        overlay = Image.new('RGBA', base.size, (0, 0, 0, 0))
        self.ImageDraw.Draw(overlay).text((30, 28), text, font=self.ImageFont.truetype(str(self.font_path), 64),
                                     fill=(255, 255, 250, 100))
        return np.array(Image.alpha_composite(base.convert('RGBA'), overlay).convert('RGB')
                        .filter(self.ImageFilter.GaussianBlur(1)))

    def ocr_image(self, image):
        result = self.engine.ocr(image, det=True, rec=True, cls=False)
        entries = result[0] if result else []
        return [SimpleNamespace(name=entry[1][0]) for entry in entries]

    def test_real_ocr_recovers_known_boss_on_bright_background(self):
        task = make_boss_task()
        image = self.make_bright_image('Lv.90 伪作的神王')
        normal = self.ocr_image(image)
        inverted = self.ocr_image(invert_for_ocr(image))
        self.assertFalse(any('伪作的神王' in box.name for box in normal))
        self.assertTrue(any('伪作的神王' in box.name for box in inverted))
        task.ocr = lambda **kwargs: self.ocr_image(
            invert_for_ocr(image) if kwargs.get('frame_processor') is invert_for_ocr else image)

        texts = task.ocr_boss_name(box='boss')

        self.assertTrue(any('伪作的神王' in box.name for box in texts))

    def test_real_ocr_negative_control_does_not_match_unrelated_text(self):
        task = make_boss_task()
        image = self.make_bright_image('Lv.90 无关文字很长很长很长')
        task.ocr = lambda **kwargs: self.ocr_image(
            invert_for_ocr(image) if kwargs.get('frame_processor') is invert_for_ocr else image)

        texts = task.ocr_boss_name(box='boss')

        self.assertTrue(texts)
        self.assertEqual(0, task._boss_name_matches(texts))


if __name__ == '__main__':
    unittest.main()
