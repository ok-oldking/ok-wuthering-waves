import re
import time

from ok import Logger, TaskDisabledException
from src.Labels import Labels
from src.task.BaseWWTask import BaseWWTask
from src.task.WWOneTimeTask import WWOneTimeTask
from src.task.redeem_codes import CODES, REDEEM_COOLDOWN_SECONDS, codes_active, is_recorded, save_record, wait_before_code
from src.task.task_icons import task_icon

logger = Logger.get_logger(__name__)

UID_PATTERN = re.compile(r'(\d{6,})')
CODE_ROW = re.compile(r'^(兑换码|兌換碼|Redemption Code|Redeem Code)$', re.IGNORECASE)


class RedeemCodeTask(WWOneTimeTask, BaseWWTask):
    """Redeem the hard-coded livestream codes in Terminal > Settings > Other Settings > Account."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "🎁 4.0 Livestream Code Redemption"
        self.icon = task_icon('settings')
        self.group_name = 'Daily Activities'
        self.group_icon = task_icon('category-daily')
        self.description = ('Redeem the 4.0 livestream codes NEWFEDERATION, CHAPTEROFTHEYEAR and MECHREADY '
                            'and claim the mail rewards. The Daily Task also runs this once per account '
                            'until the codes expire.')

    def run(self):
        WWOneTimeTask.run(self)
        self.ensure_main(time_out=180)
        self.redeem_all(claim_mail=True)

    def redeem_if_needed(self, claim_mail=False):
        """Daily and per-account multi-account runs: redeem once per account (UID), then record it."""
        if not codes_active():
            return False
        uid = self.read_uid()
        if uid and is_recorded(uid):
            self.log_info(f'redeem codes already run for UID {uid}')
            return False
        try:
            self.redeem_all(claim_mail=claim_mail)
        except TaskDisabledException:
            raise
        except Exception as e:
            self.log_error(self.tr('Code redemption failed'), e)
            self.screenshot('redeem_code_failed')
            self.ensure_main(time_out=60)
            return False
        if uid:
            save_record(uid)
        else:
            self.log_info('UID not readable, redemption not recorded')
        return True

    def read_uid(self):
        self.ensure_main(time_out=60)
        boxes = self.ocr(0.82, 0.95, 1, 1, match=UID_PATTERN)
        for box in boxes:
            if match := UID_PATTERN.search(box.name):
                self.info_set('UID', match.group(1))
                return match.group(1)
        return None

    def redeem_all(self, claim_mail=True):
        self.info_set('current task', 'redeem codes')
        if not codes_active():
            self.log_info(self.tr('Redemption codes have expired'), notify=True)
            return {}
        self.open_redeem_row()
        results = {}
        for index, code in enumerate(CODES):
            # The server rate-limits back-to-back redemption: without a pause only the
            # first code is accepted. Cool down before every code after the first one.
            if wait_before_code(index):
                cooldown = getattr(self, 'redeem_cooldown', REDEEM_COOLDOWN_SECONDS)
                self.log_info(f'waiting {cooldown:g}s before redeeming {code} (server cooldown)')
                self.sleep(cooldown)
            results[code] = self.redeem(code)
        self.log_info(self.tr('Redeem codes: {results}').format(
            results=', '.join(f'{code} {result}' for code, result in results.items())), notify=True)
        self.ensure_main(time_out=30)
        if claim_mail:
            self.claim_mail()
        return results

    def open_redeem_row(self):
        self.ensure_main()
        self.send_key('esc', after_sleep=1)
        # Settings gear in the Terminal bottom bar.
        self.wait_click_feature(Labels.esc_setting, time_out=10, raise_if_not_found=True,
                                settle_time=0.5, after_sleep=2)
        # The Other Settings tab (wrench) moves with the tab list scroll: try its top and bottom positions.
        for tab_y in (0.8019, 0.7000):
            self.click(0.0396, tab_y, after_sleep=1.5)
            # The game scrolls the panel under its last mouse position, which is still the tab list.
            self.move(int(self.width * 0.5), int(self.height * 0.6))
            self.sleep(0.2)
            for _ in range(3):  # Account > Redemption Code is the second last row
                self.scroll_relative(0.5, 0.6, -10)
                self.sleep(0.8)
            if self.find_redeem_row():
                return
        self.log_info('Redemption Code row not found by text, using its position')

    def find_redeem_row(self):
        rows = self.ocr(0.08, 0.1, 0.5, 1, match=CODE_ROW)
        return rows[0] if rows else None

    def find_redeem_button_y(self):
        row = self.find_redeem_row()
        return row.center()[1] / self.height if row else 0.7407

    def dialog_buttons(self):
        """Return (cancel, confirm) presence for the centered dialog, by button text position."""
        texts = self.ocr(0.25, 0.57, 0.75, 0.68)
        cancel = any(box.center()[0] < self.width * 0.45 for box in texts)
        confirm = any(box.center()[0] > self.width * 0.55 for box in texts)
        return cancel, confirm

    def redeem(self, code):
        self.click(0.7198, self.find_redeem_button_y(), after_sleep=1)  # Redeem button opens the dialog
        if not self.wait_until(lambda: self.dialog_buttons() == (True, True), time_out=5):
            self.screenshot('redeem_dialog_not_open')
            raise Exception(self.tr('Redemption code dialog did not open'))
        self.click(0.45, 0.4722, after_sleep=0.8)  # input field
        self.input_text(code)
        self.sleep(0.5)
        self.click(0.6563, 0.6287, after_sleep=0.5)  # Confirm

        result = 'no response'
        start = time.time()
        while time.time() - start < 8:
            cancel, confirm = self.dialog_buttons()
            if cancel:
                # A rejected code keeps the input dialog open with an error line above the field.
                errors = self.ocr(0.25, 0.36, 0.75, 0.455)
                if errors:
                    result = errors[0].name
                    break
            elif confirm:
                # The result popup replaced the input dialog: only a Confirm button.
                result = 'success'
                break
            self.sleep(0.5)
        self.log_info(f'redeem {code}: {result}')
        if result == 'success':
            self.click(0.6375, 0.6046, after_sleep=1)  # Confirm on the result popup
        else:
            self.click(0.3167, 0.6046, after_sleep=1)  # Cancel the input dialog
        return result
