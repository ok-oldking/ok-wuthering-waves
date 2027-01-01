import re


from ok import Logger, run_task
from config import config
from src.Labels import Labels
from src.task.BaseWWTask import BaseWWTask
from src.task.WWOneTimeTask import WWOneTimeTask
from src.task.task_icons import task_icon

logger = Logger.get_logger(__name__)


class GardenTask(WWOneTimeTask, BaseWWTask):
    GARDEN_TARGET_POINTS = 6000
    GARDEN_LABEL = re.compile(r'(?:本[周週])?[游遊][历歷]值|Weekly\s*(?:Points|Progress)', re.I)
    GARDEN_CAP = re.compile(r'已[达達]到?上限|Limit\s*Reached', re.I)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "🎡 自动周常乐园"
        self.icon = task_icon('garden')
        self.group_name = 'Daily Activities'
        self.group_icon = task_icon('category-daily')
        self.description = "Detect and click garden actions until the task is stopped."
        self.garden_features = [
            label.value for label in Labels
            if label.value.startswith("garden_")
        ]
        self.garden_priority_features = [
            "garden_get_skip",
            "garden_not_interested_confirm",
        ]

    def run(self):
        WWOneTimeTask.run(self)
        self.ensure_main()
        self.open_garden_weekly_page()
        if self.is_weekly_garden_completed():
            self.log_info(self.tr('Garden task completed; limit reached'), notify=True)
            return
        self.click(0.246, 0.486, after_sleep=1)
        while True:
            self.sleep(0.1)
            target = self.find_best_garden_feature()
            self.sleep(0.2)
            if target:
                self.info_set("current task", target.name)
                if target.name == 'garden_get_skip':
                    self.sleep(1)
                    self.log_info(self.tr('click garden_get_confirm'))
                    if gold := self.find_one('garden_get_gold', horizontal_variance=0.9):
                        self.click(gold, after_sleep=1)
                    elif purple := self.find_one('garden_get_purple', horizontal_variance=0.9):
                        self.click(purple, after_sleep=1)
                    else:
                        self.click(0.5, 0.2, after_sleep=1)
                    self.click(self.get_box_by_name('garden_get_confirm_gray'), after_sleep=1)
                    continue
                elif target.name == 'garden_not_interested':
                    not_interested = self.find_feature('garden_not_interested', vertical_variance=0.4)
                    self.click(not_interested[-1], after_sleep=1)
                    self.click(self.get_box_by_name('garden_not_interested_confirm'), after_sleep=1)
                    continue
                elif target.name == 'garden_start_game':
                    # At Garden Entrance, choose blessing1
                    self._choose_first_blessing()
                self.log_info(self.tr('click {name} {confidence:.3f}').format(name=target.name, confidence=target.confidence))
                self.click(target, after_sleep=1)
            else:
                garden_restart = self.find_one('a_garden_restart')
                garden_back = self.find_one('a_garden_back')
                if garden_restart and garden_back:
                    # 避免因点击太快，导致[挑战失败]页面中点击[返回主页]失败
                    self.sleep(2)
                    texts = self.ocr(0.373, 0.346, 0.859, 0.615)
                    self.log_info(self.tr('Garden finished: {texts}').format(texts=texts))
                    if self.is_garden_done(texts):
                        self.click(garden_back, after_sleep=1)
                        if self.wait_feature('garden_start_game', settle_time=1, time_out=5):
                            self.back(after_sleep=1)
                        if self.wait_book('gray_book_quest', time_out=30):
                            self.click(0.927, 0.893, after_sleep=2)
                            self.click(0.927, 0.893, after_sleep=1)
                        break
                    else:
                        self.click(garden_restart, after_sleep=1)
                self.sleep(0.2)
        self.log_info(self.tr('Garden task completed; limit reached'), notify=True)

    def open_garden_weekly_page(self):
        self.openF2Book('gray_book_quest')
        self.sleep(1)
        self.click(0.343, 0.129, after_sleep=1)
        self.click(0.927, 0.893, after_sleep=3)
        self.click(0.927, 0.893, after_sleep=2)

    def is_weekly_garden_completed(self):
        current = self.ocr(0.102, 0.793, 0.284, 0.956)
        self.log_info(self.tr('Garden current: {current}').format(current=current))
        return self.is_garden_done(current, guide=True)

    def is_garden_done(self, texts, *, guide=False):
        done = self._garden_status(texts, guide=guide)
        if done is None:
            raise RuntimeError(self.tr('Failed to read {label}. Stopped. Check the game screen and retry.').format(
                label=self.tr('Check Weekly Garden')))
        return done

    @staticmethod
    def _garden_pair_matches(a, b, *, stacked, wide):
        if not hasattr(a, 'x') or not hasattr(b, 'x'):
            return True  # Text-only observations have no layout.
        height = max(a.height, b.height)
        overlap = min(a.y + a.height, b.y + b.height) - max(a.y, b.y)
        if overlap >= min(a.height, b.height) / 2:
            return a.x < b.x and (wide or b.x <= a.x + a.width + height)
        # Only the guide puts a label below its value. The two must share a column.
        return (stacked and a.y < b.y <= a.y + a.height + height
                and max(a.x, b.x) < min(a.x + a.width, b.x + b.width))

    @classmethod
    def _garden_status(cls, texts, *, guide=False):
        """Only a confirmed score can authorize a run or restart. This says nothing about claimed rewards."""
        boxes = list(texts or ())
        parts = [str(getattr(box, 'name', box)).strip().replace('／', '/') for box in boxes]
        # Tiny decorative print can be recognized just under the guide's points label.
        # Keep full-size, overlapping or competing readings subject to the usual checks.
        if (guide and len(boxes) == 3 and all(hasattr(b, 'x') for b in boxes)
                and re.fullmatch(r'[0-9]{1,4}', parts[0]) and cls.GARDEN_LABEL.fullmatch(parts[1])):
            score, label, extra = boxes
            gap = extra.y - (label.y + label.height)
            if (score.y + score.height <= label.y and min(score.confidence, label.confidence) >= 0.9
                    and extra.confidence < 0.7 and 0 < extra.height <= label.height / 3
                    and 0 <= gap <= label.height / 4
                    and extra.width >= label.width / 2
                    and label.x <= extra.x < extra.x + extra.width <= label.x + label.width
                    and '/' not in parts[2] and not cls.GARDEN_LABEL.search(parts[2])
                    and not cls.GARDEN_CAP.search(parts[2]) and not re.fullmatch(r'[0-9]{2,}', re.sub(r'[ .,]', '', parts[2]))):
                boxes, parts = boxes[:2], parts[:2]
        # OCR may split the fraction at the slash. Never join numbers across rows.
        for i in range(1, len(parts)):
            split = parts[i - 1].endswith('/') or parts[i].startswith('/')
            if guide or split or cls.GARDEN_LABEL.fullmatch(parts[i - 1].rstrip(' :：')):
                if not cls._garden_pair_matches(boxes[i - 1], boxes[i],
                                                stacked=guide and not split, wide=not guide and not split):
                    return None

        text = re.sub(r'\s*/\s*', '/', ' '.join(parts)).strip()
        fields = cls.GARDEN_LABEL.split(text)
        if len(fields) > 2 or text.count('/') > 1:
            return None
        if len(fields) == 2:
            before, after = (field.strip(' :：') for field in fields)
            # The results screen has other statistics before the weekly points row.
            if before and after and (guide or '/' in before or cls.GARDEN_CAP.search(before)
                                     or re.fullmatch(r'[\d., +\-]+', before)):
                return None
            text = after or before
            if cls.GARDEN_CAP.fullmatch(text):
                return True

        # The guide shows a score above its label. A bare 6000 can be the last reward threshold.
        suffix = rf'/{cls.GARDEN_TARGET_POINTS}'
        if guide and len(fields) == 2:
            suffix = rf'(?:{suffix})?'
        score = re.fullmatch(rf'(0|[1-9][0-9]{{0,3}}){suffix}', text)
        if not score or int(score[1]) > cls.GARDEN_TARGET_POINTS:
            return None
        return int(score[1]) == cls.GARDEN_TARGET_POINTS

    def find_best_garden_feature(self):
        matches = []
        for feature_name in self.garden_features:
            if not self.feature_exists(feature_name):
                continue
            if feature_name == 'garden_get_confirm_gray' or feature_name == 'garden_not_interested_confirm':
                continue
            if feature_name == 'garden_not_interested':
                matches.extend(self.find_feature(feature_name, vertical_variance=0.4))
            else:
                matches.extend(self.find_feature(feature_name))
        for priority_feature in self.garden_priority_features:
            priority_matches = [
                match for match in matches
                if match.name == priority_feature
            ]
            if priority_matches:
                return max(priority_matches, key=lambda box: box.confidence)
        return max(matches, key=lambda box: box.confidence, default=None)

    def _choose_first_blessing(self):
        """At Garden Entrance, choose first blessing"""
        # click blessing botton
        self.click(965 / 1920, 860 / 1080, after_sleep=2)
        # choose blessing1(Add-on)
        self.click(700 / 1920, 666 / 1080, after_sleep=2)
        # confirm
        self.click(1600 / 1920, 900 / 1080, after_sleep=2)


if __name__ == "__main__":
    run_task(config, task=GardenTask, debug=True)
