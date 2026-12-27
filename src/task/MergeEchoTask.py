import re

from src.Labels import Labels
from src.task.BaseWWTask import BaseWWTask
from src.task.task_icons import task_icon
from src.task.standard_fusion import StandardFusion

MANUAL_STANDARD_FUSION = "Manual standard fusion (Simplified Chinese, all Echoes to keep are locked)"

FULL_BATCH_PATTERN = re.compile(r"100\s*/\s*100")


class MergeEchoTask(BaseWWTask):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "♻️ Merge Discarded Echoes"
        self.icon = task_icon('synthesis')
        self.group_name = 'Echo Management'
        self.group_icon = task_icon('category-echo')
        self.description = (
            "Must have 1000 discarded Echo to Run, "
            "Merge discarded Echoes in full batches of 100."
        )
        self.notify_if_not_enough = True
        self.default_config[MANUAL_STANDARD_FUSION] = False
        self.config_description[MANUAL_STANDARD_FUSION] = (
            "Manual runs only. Fuse in the Data Bank until fewer than 5 materials remain. "
            "Only known quality and rarity warnings are confirmed automatically. "
            "Discarded first changes the sort order only. Lock all Echoes to keep, "
            "as unlocked Echoes may be consumed even if not discarded."
        )

    def run(self):
        # DailyTask suppresses this notification and keeps its existing bag threshold.
        if self.notify_if_not_enough and self.config.get(MANUAL_STANDARD_FUSION, False):
            if self.game_lang != 'zh_CN':
                raise RuntimeError('Standard fusion requires a Simplified Chinese game client')
            return StandardFusion.run(self)
        self.ensure_main()
        hotkey = self.key_config.get("Bag Key", "b")
        self.send_key(hotkey)
        if not self.wait_until(
                lambda: not self.in_team_and_world(),
                time_out=5,
                raise_if_not_found=False,
        ):
            self.log_error(
                self.tr('can not open bag with hotkey {hotkey}').format(hotkey=hotkey),
                notify=True,
            )
            return
        self.sleep(3)

        if self.has_discard_merge_dialog():
            self.click_dialog_left_button()
            self.sleep(2)
            self.click_relative(0.034, 0.293, after_sleep=1)
            self.click_relative(0.580, 0.911, after_sleep=4)
        else:
            if self.notify_if_not_enough:
                self.log_error(
                    self.tr('Must have 1000 discarded Echo to Run'),
                    notify=True,
                )
            self.ensure_main()
            return

        self.merge_echoes()

    def has_discard_merge_dialog(self):
        return bool(self.find_one([
            Labels.cancel_button_hcenter_vcenter,
            Labels.cancel_button_highlight_hcenter_vcenter,
        ]))

    def merge_echoes(self):
        self.open_merge_page()
        while self.merge_full_batch():
            pass

        self.ensure_main()

    def open_merge_page(self):
        self.click_relative(0.602, 0.124, after_sleep=0.5, hcenter=True)
        self.click_relative(0.520, 0.904, after_sleep=2, hcenter=True)
        self.click_relative(0.041, 0.918, after_sleep=1)
        self.click_relative(0.826, 0.840, after_sleep=0.5)
        self.click_relative(0.717, 0.204, after_sleep=0.5)
        self.click_relative(0.041, 0.918, after_sleep=0.5)

    def merge_full_batch(self):
        self.click_relative(0.310, 0.915, after_sleep=0.5)
        self.wait_click_feature(Labels.echo_select_all, horizontal_variance=0.3, after_sleep=1)
        full_batch = self.ocr(
            0.670,
            0.660,
            0.895,
            0.958,
            match=FULL_BATCH_PATTERN,
        )
        if not full_batch:
            self.log_info(self.tr('All full batches of discarded Echoes have been merged.'))
            return False

        self.click_relative(0.782, 0.910)
        self.wait_click_skip_dialog_confirm()
        self.sleep(3)
        self.click_relative(0.496, 0.972, after_sleep=1, hcenter=True)
        return True
