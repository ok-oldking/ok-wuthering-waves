import cv2
import numpy as np

from ok import Logger, find_color_rectangles
from src.task import guide_targets as guide
from src.task.DomainTask import DomainTask
from src.task.task_icons import task_icon

logger = Logger.get_logger(__name__)
FORGERY_REGIONS = 5
ROWS_PER_REGION = 5


class ForgeryTask(DomainTask):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = '⚒️ Forgery Challenge'
        self.icon = task_icon('forgery')
        self.group_name = 'Daily Activities'
        self.group_icon = task_icon('category-daily')
        self.description = 'Farms the selected Forgery Challenge. Must be able to teleport (F2).'
        self.support_schedule_task = True
        self.default_config = {
            'Which Forgery Challenge to Farm': 1,  # starts with 1
        }
        self.config_description = {
            'Which Forgery Challenge to Farm': 'The Forgery Challenge number in the F2 list.',
        }
        self.stamina_once = 40
        # New Federation, Mengzhou, Lahai-Roi, Rinascita and Jinzhou in F2 order.
        self.structure = [ROWS_PER_REGION] * FORGERY_REGIONS
        self.total_number = sum(self.structure)
        self.material_mat = None

    def run(self):
        super().run()
        self.make_sure_in_world()
        self.farm_forgery()

    def farm_forgery(self, daily=False, used_stamina=0, config=None):
        if daily:
            must_use = 180 - used_stamina
        else:
            must_use = 0
        if config is None:
            config = self.config
        serial = config.get('Which Forgery Challenge to Farm', 1)

        def teleport_once():
            self.teleport_into_domain(serial, daily)

        self.farm_domain_with_recovery_loop(must_use, teleport_once)

    def purification_material(self):
        self.send_key("esc")
        self.sleep(1)
        self.click_relative(0.62, 0.7)
        self.sleep(1)
        box = self.box_of_screen(243 / 2560, 162 / 1440, 928 / 2560, 559 / 1440, name='ascension_materials')
        self.draw_boxes(box.name, box)
        self.wait_book()
        if self.material_mat is not None and \
            (target := self.wait_until(lambda: self.find_one(template=self.material_mat, box=box, threshold=0.7), time_out=1)):
            self.click_box(target, after_sleep=1)
        self.click_relative(0.75, 0.90, after_sleep=1)
        self.ensure_main()

    def teleport_into_domain(self, serial_number, daily=False):
        if type(serial_number) is not int or not 1 <= serial_number <= self.total_number:
            raise IndexError(self.tr('Index out of range, max is {total_number}').format(total_number=self.total_number))
        self.open_boss_book('ningsu')
        self.info_set('Teleport to Forgery Challenge', serial_number)
        self.click_on_book_target(serial_number, self.total_number, self.structure)
        self.click(0.891, 0.910, after_sleep=1)
        self.click_team_challenge()
        self.wait_in_team_and_world(time_out=self.teleport_timeout)

    def click_on_book_target(self, serial_number, total_number, structure=None):
        # Only Forgery uses this layout. Never fall back to the last visible button.
        if total_number != self.total_number or structure != self.structure or not 1 <= serial_number <= total_number:
            raise guide.TargetNotFound(self.tr("can't find boss_proceed after scroll"))
        self.sleep(.5)
        frame = self.frame
        for attempt in range(3):
            page = _forgery_page(frame, serial_number)
            if page is None:
                break
            x, y, title = page
            if title is None:
                if attempt == 2:
                    break
                self.click(x, y, move=True, after_sleep=.6)
                frame = self.next_frame()
                continue
            fresh = self.next_frame()
            checked = _forgery_page(fresh, serial_number)
            if not checked or checked[2] is None or fresh.shape != frame.shape:
                break
            if (abs(x - checked[0]) > 3 or abs(y - checked[1]) > 3
                    or guide.similarity(checked[2], title) < .85):
                break
            self.click(checked[0], checked[1], after_sleep=1)
            return self._wait_book_destination(serial_number, structure)
        raise guide.TargetNotFound(self.tr("can't find boss_proceed after scroll"))

    def get_material_mat(self):
        min_width = self.width_of_screen(80 / 2560)
        min_height = self.height_of_screen(80 / 1440)
        box = self.box_of_screen(2205 / 2560, 566 / 1440, 2357 / 2560, 984 / 1440)
        self.draw_boxes(box.name, box)
        material_boxes = find_color_rectangles(self.frame, material_box_color, min_width, min_height,
                                               box=box, threshold=0.6)
        if material_boxes:
            box_start = self.width_of_screen(20 / 2560)
            box_len = self.width_of_screen(90 / 2560)
            target = min(material_boxes, key=lambda box: box.y)
            logger.info(f"Found {len(material_boxes)} material boxes, selected target at y={target.y}")
            mat_box = target.copy(box_start, box_start, box_len - target.width, box_len - target.height, 'material_mat')
            self.draw_boxes(mat_box.name, mat_box)
            self.material_mat = cv2.resize(mat_box.crop_frame(self.frame), None,
                                           fx=1.1, fy=1.1, interpolation=cv2.INTER_LINEAR)


def _forgery_page(frame, number):
    """Return a verified button and title, or a scrollbar click with no title."""
    if frame is None or not frame.size or frame.ndim != 3 or frame.shape[2] < 3:
        return
    h, w = frame.shape[:2]
    scale = min(w / 1920, h / 1080)
    image = cv2.resize(frame[:, :, :3], (round(w / scale), round(h / scale)))
    top, bottom = 212, image.shape[0] - 127
    span = bottom - top
    # In 1080p units each of the five regions has a 68px header and five
    # 153px rows. The thumb excludes its rounded ends (about two pixels).
    pitch, header = 153, 68
    content = FORGERY_REGIONS * (header + ROWS_PER_REGION * pitch)
    if span >= content:
        return
    arrow = cv2.cvtColor(guide.template('boss_proceed'), cv2.COLOR_BGR2GRAY)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    scores = cv2.matchTemplate(gray[top:bottom, 1788:-50], arrow, cv2.TM_CCOEFF_NORMED)
    if scores.max() < .8:
        return
    column = int(scores.max(axis=0).argmax())
    track_x = 1788 + column + 62
    track = image[top:bottom, track_x-2:track_x+2].min(axis=2).mean(axis=1)
    bright = np.flatnonzero(track > 165)
    if (not 0 < bright.size < span or abs(bright.size - (span * span / content - 2)) > 3
            or bright[-1] - bright[0] > bright.size + 2):
        return
    # Measure actual scroll displacement. A wrong filter or a different list
    # must not turn a partially visible row into the requested one.
    ratio = (content - span) / (span - bright.size)
    indices = np.arange(FORGERY_REGIONS * ROWS_PER_REGION)
    centers = top + (indices // ROWS_PER_REGION + 1) * header + (indices + .5) * pitch - bright[0] * ratio
    values = scores[:, max(0, column-3):column+4].max(axis=1)
    rows = _match_forgery_rows(values, top + arrow.shape[0] // 2, centers)
    if not rows or len(rows) < 2:
        return
    expected = centers[number - 1]
    y = rows.get(number - 1)
    if y is not None and top + 54 <= y <= bottom - 36:
        left = track_x - 981
        title = gray[y-54:y-22, left:left+180]
        if title.std() < 8:
            return
        return round((track_x - 46) * scale), round(y * scale), title
    if top + 60 <= expected <= bottom - 60:
        return  # The requested button is missing inside the viewport.
    # A track click aligns the near edge of the thumb with the pointer.
    shift = (expected - (top + bottom) / 2) / ratio
    edge = bright[-1] if shift > 0 else bright[0]
    dest = min(bottom - 3, max(top + 2, round(top + edge + shift)))
    return round(track_x * scale), round(dest * scale), None


def _match_forgery_rows(values, offset, centers):
    peaks = np.flatnonzero(values >= .8)
    rows = {}
    for cluster in np.split(peaks, np.where(np.diff(peaks) > 12)[0] + 1):
        if not cluster.size:
            continue
        y = int(cluster[values[cluster].argmax()]) + offset
        index = int(np.argmin(abs(centers - y)))
        if abs(centers[index] - y) > 24 or index in rows:
            return
        rows[index] = y
    return rows


material_box_color = {
    'r': (45, 75),  # Red range
    'g': (45, 75),  # Green range
    'b': (45, 75)  # Blue range
}
