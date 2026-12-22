from pathlib import Path
from unittest.mock import patch

from ok.test.TaskTestCase import TaskTestCase

from config import config
from src.task.DailyTask import DailyTask


class TestBattlePassReward(TaskTestCase):
    task_class = DailyTask
    config = {**config, 'template_matching': dict(config['template_matching'])}

    def test_free_reward_next_to_paid_unlock(self):
        self.set_image(str(Path(__file__).parent / 'images' / 'battle_pass_reward.png'))
        self.assertFalse(self.task.battle_pass_open())
        button = self.task._battle_pass_reward_confirm()
        self.assertIsNotNone(button)
        self.assertEqual(button.name, '确定')
        x, y = button.center()
        self.assertAlmostEqual(x, 1274, delta=15)
        self.assertAlmostEqual(y, 976, delta=15)

    def test_claimed_page_with_locked_paid_track_needs_no_click(self):
        self.set_image(str(Path(__file__).parent / 'images' / 'battle_pass_claimed.png'))
        with patch.object(self.task, 'click') as click, patch.object(
                self.task, 'wait_until', side_effect=lambda condition, **kwargs: condition()):
            self.assertTrue(self.task._wait_for_battle_pass_rewards())
            click.assert_not_called()
