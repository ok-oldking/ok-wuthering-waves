import unittest

from src.task.RahaiBlocksTask import RahaiBlocksTask


class FakeTask:
    """Drives RahaiBlocksTask._close_reward with a scripted popup that ignores early clicks."""

    def __init__(self, clicks_needed, reward_stays=True):
        self.clicks = 0
        self.clicks_needed = clicks_needed
        self.reward_stays = reward_stays

    def click(self, *args, **kwargs):
        self.clicks += 1

    def _stage_details(self):
        return self.clicks >= self.clicks_needed

    def _reward(self):
        return self.reward_stays and not self._stage_details()

    def wait_until(self, condition, time_out=0):
        return condition()

    def next_frame(self):
        pass

    _close_reward = RahaiBlocksTask._close_reward


class TestRahaiCloseReward(unittest.TestCase):
    def test_single_click_is_enough_when_popup_closes(self):
        task = FakeTask(clicks_needed=1)
        task._close_reward()
        self.assertEqual(task.clicks, 1)

    def test_clicks_again_while_reward_popup_still_shows(self):
        task = FakeTask(clicks_needed=3)
        task._close_reward()
        self.assertEqual(task.clicks, 3)

    def test_gives_up_after_bounded_retries(self):
        task = FakeTask(clicks_needed=99)
        with self.assertRaises(RuntimeError):
            task._close_reward()
        self.assertEqual(task.clicks, 4)

    def test_stops_clicking_once_popup_is_gone(self):
        task = FakeTask(clicks_needed=99, reward_stays=False)
        with self.assertRaises(RuntimeError):
            task._close_reward()
        self.assertEqual(task.clicks, 1)


if __name__ == '__main__':
    unittest.main()
