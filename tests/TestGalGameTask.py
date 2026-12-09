import unittest

from src.task.GalGameTask import GalGameTask


class _Box:
    def __init__(self, name, x, y, width=100, height=40):
        self.name = name
        self.x = x
        self.y = y
        self.width = width
        self.height = height

    def center(self):
        return (self.x + self.width // 2, self.y + self.height // 2)


class _StubGalGameTask(GalGameTask):
    @property
    def width(self):
        return 1920

    @property
    def height(self):
        return 1080

    def __init__(self, frames):
        self._frames = list(frames)
        self._claim_log = {"限时奖励": "14/14", "常驻奖励": "13/15"}
        self._starting_semester = False
        self.clicks = []

    def _read(self):
        if len(self._frames) > 1:
            return self._frames.pop(0)
        return self._frames[0]

    def ocr(self, *args, **kwargs):
        return []

    def click(self, target, after_sleep=0):
        self.clicks.append(getattr(target, "name", target))

    def wait_until(self, condition, time_out=0):
        return bool(condition())


def _lobby_boxes():
    return [
        _Box("开始新学期", 1500, 740),
        _Box("继续旅程", 1500, 910),
    ]


def _journey_boxes():
    return [_Box("03/15周一", 100, 50)]


class TestGalGameTask(unittest.TestCase):
    def test_enter_journey_retries_when_first_click_stays_on_lobby(self):
        # First click's wait_until sees lobby -> retry reads lobby -> second click's wait_until sees journey
        task = _StubGalGameTask([_lobby_boxes(), _lobby_boxes(), _journey_boxes()])

        task._enter_journey(_lobby_boxes(), allow_resume=True)

        self.assertEqual(task.clicks, ["继续旅程", "继续旅程"])
        self.assertFalse(task._starting_semester)

    def test_enter_journey_raises_after_three_failed_clicks(self):
        task = _StubGalGameTask([_lobby_boxes()])

        with self.assertRaisesRegex(RuntimeError, "无法进入活动旅程"):
            task._enter_journey(_lobby_boxes(), allow_resume=True)

        self.assertEqual(task.clicks, ["继续旅程", "继续旅程", "继续旅程"])


if __name__ == "__main__":
    unittest.main()
