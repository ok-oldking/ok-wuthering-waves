import re

from src.Labels import Labels
from src.task.BaseWWTask import BaseWWTask
from src.task.task_icons import task_icon

FULL_BATCH_PATTERN = re.compile(r"100\s*/\s*100")
ESC_DATA_BANK_FEATURE = 'esc_data_bank'
DATA_BANK_MERGE_TAB_FEATURE = 'data_bank_merge_tab'


class MergeEchoTask(BaseWWTask):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "♻️ Merge Unlocked Echoes"
        self.icon = task_icon('synthesis')
        self.group_name = 'Echo Management'
        self.group_icon = task_icon('category-echo')
        self.description = (
            "Merge all unlocked Echoes in full batches of 100 via Data Bank Standard Merge. "
            "Lock Echoes you want to keep first!"
        )
        self.notify_if_not_enough = True

    def run(self):
        self.ensure_main()
        if not self.open_data_bank():
            return
        self.open_merge_page()
        self.merge_echoes()

    def open_esc_menu_for_data_bank(self):
        if self.find_one(Labels.esc_setting):
            return True
        self.send_key('esc', after_sleep=1)
        if self.wait_feature(Labels.esc_setting, time_out=5, raise_if_not_found=False):
            return True
        self.open_esc_menu()
        return bool(self.wait_feature(Labels.esc_setting, time_out=5, raise_if_not_found=False))

    def open_data_bank(self):
        if not self.open_esc_menu_for_data_bank():
            self.log_error(self.tr('Failed to open ESC menu'), notify=True)
            self.ensure_main()
            return False
        if not self.wait_click_feature(
            ESC_DATA_BANK_FEATURE,
            box=self.box_of_screen(0.40, 0.10, 0.95, 0.85),
            time_out=5,
            raise_if_not_found=False,
            after_sleep=1.5,
        ):
            self.log_error(self.tr('Failed to open Data Bank'), notify=True)
            self.ensure_main()
            return False
        if not self.wait_click_feature(
            DATA_BANK_MERGE_TAB_FEATURE,
            box=self.box_of_screen(0.0, 0.35, 0.12, 0.75),
            time_out=5,
            raise_if_not_found=False,
            after_sleep=1.5,
        ):
            self.log_error(self.tr('Failed to open Data Merge tab'), notify=True)
            self.ensure_main()
            return False
        return True

    def open_merge_page(self):
        self.click_relative(0.602, 0.124, after_sleep=0.5, hcenter=True)
        self.click_relative(0.520, 0.904, after_sleep=2, hcenter=True)

    def merge_echoes(self):
        while self.merge_full_batch():
            pass
        self.ensure_main()

    def confirm_merge_dialog(self):
        if self.wait_click_skip_dialog_confirm(time_out=1.5):
            return True
        return bool(self.wait_click_feature(
            [Labels.confirm_btn_hcenter_vcenter, Labels.confirm_btn_highlight_hcenter_vcenter],
            horizontal_variance=0.1,
            vertical_variance=0.1,
            time_out=1,
            raise_if_not_found=False,
            after_sleep=0.5,
        ))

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
            self.log_info(self.tr('All full batches of unlocked Echoes have been merged.'))
            return False

        self.click_relative(0.782, 0.910)
        if self.confirm_merge_dialog():
            self.sleep(0.5)
            self.click_relative(0.782, 0.910)
        self.sleep(3)
        self.click_relative(0.496, 0.972, after_sleep=1, hcenter=True)
        return True
