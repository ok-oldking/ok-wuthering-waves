import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from src.task.ForgeryTask import ForgeryTask


class TestForgeryTravel(unittest.TestCase):
    def task(self, *lines, team=False, gray=True, red=0.48, language='zh_CN'):
        task = Mock(total_number=20, game_lang=language)
        task.click_on_book_target.return_value = team
        task.find_one.return_value = gray
        task.calculate_color_percentage.return_value = red
        task.ocr.return_value = [SimpleNamespace(name=line) for line in lines]
        task.tr.side_effect = str
        return task

    def test_inaccessible_beacon_stops_before_map_input(self):
        for lang, lines in [('zh_CN', ['附近信标无法快速到达']), ('zh_CN', ['附近信标', '无法 快速到达']),
                            ('zh_TW', ['附近信標無法快速到達'])]:
            with self.subTest(lines=lines):
                task = self.task(*lines, language=lang)
                with self.assertRaisesRegex(RuntimeError, 'fast travel'):
                    ForgeryTask.teleport_into_domain(task, 1)
                task.find_one.assert_called_once_with('gray_teleport')
                task.click.assert_not_called()
                task.click_team_challenge.assert_not_called()
                task.wait_in_team_and_world.assert_not_called()

    def test_ordinary_maps_do_not_run_ocr(self):
        for options in [{'gray': False}, {'red': 0}, {'language': 'en_US'}, {'language': 'unknown_lang'}]:
            with self.subTest(options=options):
                task = self.task('附近信标无法快速到达', **options)
                ForgeryTask.teleport_into_domain(task, 1)
                task.ocr.assert_not_called()
                task.click.assert_called_once()
                task.click_team_challenge.assert_called_once()

    def test_other_map_text_keeps_travel_path(self):
        for lines in [(), ('前往', '追踪'), ('附近信标',)]:
            with self.subTest(lines=lines):
                task = self.task(*lines)
                ForgeryTask.teleport_into_domain(task, 1)
                task.ocr.assert_called_once()
                task.click.assert_called_once()
                task.click_team_challenge.assert_called_once()
                task.wait_in_team_and_world.assert_called_once()

    def test_team_screen_skips_map_probe(self):
        task = self.task(team=True)
        ForgeryTask.teleport_into_domain(task, 1)
        task.find_one.assert_not_called()
        task.ocr.assert_not_called()
        task.click.assert_not_called()
        task.click_team_challenge.assert_called_once()


if __name__ == '__main__':
    unittest.main()
