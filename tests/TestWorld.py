import unittest
from config import config
from ok.test.TaskTestCase import TaskTestCase
from src.task.DailyTask import DailyTask
from src.task.FiveToOneTask import FiveToOneTask

config['debug'] = True


class TestWorld(TaskTestCase):
    task_class = DailyTask
    config = config

    def test_in_world(self):
        self.task.do_reset_to_false()
        self.set_image('tests/images/all_cd_1080p.png')
        self.assertFalse(bool(self.task.in_realm()))
        in_world = self.task.in_world()
        self.logger.info(f'in_world = {in_world}')
        self.assertIsNotNone(in_world)
        self.assertFalse(self.task.battle_pass_open())

    def test_battle_pass_terminal_caption(self):
        self.set_image('ok_templates/14.png')
        entry = self.task._terminal_battle_pass()
        self.assertIsNotNone(entry)
        self.assertAlmostEqual(0.746, entry.center()[0] / self.task.width, delta=0.02)

    def test_monthly_card(self):
        self.set_image('ok_templates/monthly_card.png')
        self.assertTrue(bool(self.task.find_monthly_card()))

        in_world = self.task.in_world()
        self.logger.info(f'in_world = {in_world}')
        self.assertFalse(in_world)


if __name__ == '__main__':
    unittest.main()
