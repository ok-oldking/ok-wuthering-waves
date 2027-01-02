import re
import cv2
from dataclasses import dataclass

from ok import Logger
from ok.task.exceptions import WaitFailedException
from src.task import guide_targets as guide
from src.task.BaseCombatTask import BaseCombatTask, CharRevivedException
from src.task.BaseWWTask import TEAM_SCREEN_FEATURES
from src.task.WWOneTimeTask import WWOneTimeTask
from src.task.task_icons import task_icon

logger = Logger.get_logger(__name__)
TRAVEL_FEATURES = ['fast_travel_custom', 'gray_teleport', 'remove_custom']
CONFIRM_FEATURES = ['confirm_btn_hcenter_vcenter', 'confirm_btn_highlight_hcenter_vcenter']


@dataclass
class NestTarget:
    box: object
    cache_key: str


class NightmareNestTask(WWOneTimeTask, BaseCombatTask):
    _use_named_nests = False
    max_nest_deaths = 3
    max_entry_interactions = 5
    max_zero_progress_visits = 3
    max_pickup_teleports = 3
    # Allow a separate fight for every enemy in the largest supported nest.
    max_combat_rounds = 48

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.default_config = {'_enabled': True, guide.TARGETS: {}}
        self.trigger_interval = 0.1
        self.target_enemy_time_out = 10
        self.name = "🌙 Nightmare Nest Task"
        self.icon = task_icon('nightmare')
        self.group_name = 'Daily Activities'
        self.group_icon = task_icon('category-daily')
        self.description = "Auto Farm all Nightmare Nest"
        self.support_schedule_task = True
        self.count_re = re.compile(r"(\d{1,2})/(\d{1,2})")
        self.queues = []
        self._capture_success = False
        self._capture_mode = False
        self._unreachable_nests = set()
        self._nest_deaths = {}
        self._nest_tab_of_current_nest = 'go_nest'
        self.default_config.update({'Which to Farm': ['Nightmare Purification', 'Tacet Discord Nest']})
        self.config_type['Which to Farm'] = {'type': "multi_selection",
                                             'options': ['Nightmare Purification', 'Tacet Discord Nest']}

    def post_init(self):
        super().post_init()
        guide.install_target_editor(self)

    def run(self):
        self._capture_mode = False
        self._capture_success = False
        self._unreachable_nests.clear()
        self._nest_deaths.clear()
        WWOneTimeTask.run(self)
        self.ensure_main(time_out=30)
        self._init_queue()
        self.log_info(self.tr('opened gray_book_boss'))
        while nest := self.get_nest_to_go():
            self.combat_nest(nest)
        self.ensure_main(time_out=30)

    def run_capture_mode(self):
        self._capture_mode = True
        self._capture_success = False
        self._unreachable_nests.clear()
        self._nest_deaths.clear()
        WWOneTimeTask.run(self)
        self.ensure_main(time_out=30)
        self._init_queue()
        self.log_info(self.tr('opened gray_book_boss'))
        while nest := self.get_nest_to_go():
            self.combat_nest(nest)
            if self._capture_success:
                break
        self.ensure_main(time_out=30)

    def on_combat_check(self):
        if self._capture_mode:
            self.pick_f(handle_claim=False)
            if self.has_echo_notification():
                return self.reset_to_false(reason='echo captured')
        return True

    def has_echo_notification(self):
        if self.find_best_match_in_box(self.box_of_screen(0.078, 0.488, 0.094, 0.514),
                                       ['char_1_text', 'char_3_text'], 0.6,
                                       frame_processor=convert_image_to_negative):
            self._capture_success = True
        return self._capture_success

    def combat_nest(self, nest):
        if not self._use_named_nests:
            return self._combat_nest(nest)
        try:
            return self._combat_nest(nest)
        except WaitFailedException:
            if not isinstance(nest, NestTarget) or nest.cache_key in self._unreachable_nests:
                raise
            text = guide.map_text(self)
            if guide.locked(text):
                return guide.skip_locked_nest(self, nest)
            if '切换地图' in text:
                guide.return_to_world(self, '仅识别到地图，未确认聚落是否开放')
                return
            raise

    def _combat_nest(self, nest):
        target_box = nest.box if isinstance(nest, NestTarget) else nest
        self.click(target_box, after_sleep=2)
        feature = self.wait_feature(['fast_travel_custom', 'gray_teleport', 'remove_custom', *TEAM_SCREEN_FEATURES],
                                    time_out=10, settle_time=0.5, raise_if_not_found=True)
        is_team = feature.name in TEAM_SCREEN_FEATURES
        if self._use_named_nests and feature.name == 'team_close':
            # The world map also has an X in this corner.
            is_team = bool(self.find_one('team_start_challenge'))
        if is_team:
            self.click_team_challenge()
            self.wait_in_team_and_world(time_out=120)
        else:
            if not self._travel_to_nest_or_skip(nest):
                return
            self.sleep(1)
            for _ in range(self.max_entry_interactions):
                if not self.find_f_with_text():
                    break
                self.send_key('f', after_sleep=1)
                self.wait_in_team_and_world(time_out=40, raise_if_not_found=False)
            else:
                if self.find_f_with_text():
                    self._skip_stalled_nest(nest)
                    return
            self.sleep(2)
            self.run_until(self.in_combat, 'w', time_out=10, running=False, target=True)
        wait_combat_time = 10
        pickup_teleports = 0
        for _ in range(self.max_combat_rounds):
            try:
                need_find = self.combat_once(wait_combat_time=wait_combat_time, target=True,
                                             raise_if_not_found=False)
            except CharRevivedException:
                if isinstance(nest, NestTarget):
                    deaths = self._nest_deaths.get(nest.cache_key, 0) + 1
                    self._nest_deaths[nest.cache_key] = deaths
                    if deaths >= self.max_nest_deaths:
                        self._unreachable_nests.add(nest.cache_key)
                        self.log_info(self.tr('nightmare nest: died {deaths} times, skip this run: {cache_key}').format(deaths=deaths, cache_key=nest.cache_key),
                                      notify=True)
                        return
                self.log_info(self.tr('nightmare nest: death recovered, re-enter from F2 book'))
                return
            captured_early = False
            if self._capture_mode:
                if self._capture_success or self.wait_until(self.has_echo_notification, time_out=3):
                    self.log_info(self.tr('Captured echo during combat, skipping search.'))
                    captured_early = True
            if not captured_early:
                self.sleep(3)
                if need_find and not self.walk_find_echo(time_out=5, backward_time=2.5):
                    dropped = self.yolo_find_echo(turn=True, use_color=False, time_out=30)[0]
                    logger.info(f'farm echo yolo find {dropped}')
                    if not dropped and not is_team:
                        if pickup_teleports >= self.max_pickup_teleports:
                            self._skip_stalled_nest(nest)
                            return
                        pickup_teleports += 1
                        # 保底：没有收取到声骸时，重新打开图鉴传送回当前聚落（传送点面朝金色声骸群），再搜索一次
                        self.log_info(self.tr('no echo collected, re-teleport to current nest as fallback'))
                        self.ensure_main(time_out=30)
                        self.openF2Book("gray_book_boss")
                        getattr(self, self._nest_tab_of_current_nest)()
                        self.sleep(1)
                        self.click(target_box, after_sleep=2)
                        if self.wait_feature(TRAVEL_FEATURES, time_out=5, settle_time=0.5,
                                            raise_if_not_found=False) and self._travel_to_nest_or_skip(nest):
                            self.sleep(2)
                            self.run_until(lambda: False, 'w', time_out=2, running=True)
                            if not self.walk_find_echo(time_out=5, backward_time=2.5):
                                dropped = self.yolo_find_echo(turn=True, use_color=False, time_out=30)[0]
                                logger.info(f'farm echo yolo find after re-teleport {dropped}')
                            else:
                                dropped = True
                                self.log_info(self.tr('farm echo walk find true after re-teleport'))
                else:
                    dropped = True
                    self.log_info(self.tr('farm echo walk find true'))
                self._capture_success = dropped
            if not self._should_continue_combat_after_pickup():
                break
            self.log_info(self.tr('nightmare nest: combat detected after pickup'))
            wait_combat_time = 1
        else:
            self._skip_stalled_nest(nest)
        # 与刷全部一致：退本后再结束 combat_nest，避免还在巢穴内回 Daily/开书
        if is_team:
            self.esc_world_confirm()
        self.sleep(1)

    def _skip_stalled_nest(self, nest):
        if isinstance(nest, NestTarget):
            self._unreachable_nests.add(nest.cache_key)
        self.log_info(self.tr('Nightmare Nest retry limit reached. Skipping this nest for this run.'), notify=True)

    def _should_continue_combat_after_pickup(self):
        return not self._capture_mode and self.wait_combat(
            target=True, time_out=3, raise_if_not_found=False)

    def _travel_to_nest_or_skip(self, nest):
        if self._use_named_nests and guide.locked(guide.map_text(self)):
            return guide.skip_locked_nest(self, nest)
        travel = self.wait_until(self._find_travel_button, raise_if_not_found=False, time_out=1)
        if travel:
            self.click(travel, after_sleep=1)
            if confirm := self._find_first_feature(CONFIRM_FEATURES, threshold=0.6):
                self.click(confirm, after_sleep=1)

        button_still_visible = travel and self.find_one(travel.name, threshold=0.7)
        if travel and not button_still_visible and self.wait_in_team_and_world(
                time_out=120, raise_if_not_found=False):
            return True

        if isinstance(nest, NestTarget):
            self._unreachable_nests.add(nest.cache_key)
            self.log_info(self.tr('nightmare nest unreachable, skip this run: {cache_key}').format(cache_key=nest.cache_key))
        else:
            self.log_info(self.tr('nightmare nest unreachable, skip this run'))
        self.back(after_sleep=1)
        if self._use_named_nests:
            if isinstance(nest, NestTarget) and self._nest_visits.get(nest.cache_key) == 1:
                self._unreachable_nests.discard(nest.cache_key)
            guide.return_to_world(self, '聚落传送未确认')
        return False

    def _find_travel_button(self):
        return self._find_first_feature(TRAVEL_FEATURES, threshold=0.7)

    def _find_first_feature(self, feature_names, threshold):
        for feature_name in feature_names:
            if feature := self.find_one(feature_name, threshold=threshold):
                return feature

    def get_nest_to_go(self):
        self.openF2Book("gray_book_boss")

        while self.queues:
            self.queues[0]()
            if nest := self.find_nest():
                self._nest_tab_of_current_nest = self.queues[0].__name__
                return nest
            self.queues.pop(0)
            if not self.queues and self._use_named_nests:
                self._recheck_pending_nests()

    def _recheck_pending_nests(self):
        # Only revisit selected groups once, preserving locked maps and retry limits.
        pending = []
        for group, actions in self._nest_pages.items():
            numbers = self.config[guide.TARGETS].get(group, range(1, len(guide.NAMES[group]) + 1))
            for number in range(1, len(guide.NAMES[group]) + 1):
                if number not in numbers:
                    continue
                key = f'{group}:{number}'
                progress = self._nest_progress.get(key)
                if key in self._unreachable_nests or (progress and progress[0] == progress[1]):
                    continue
                if not self._nest_rechecked:
                    self.queues.extend(actions)
                    break
                pending.append(guide.label(group, number))
        self._nest_rechecked = True
        if pending:
            self.log_warning('本轮未核实完成：' + '、'.join(pending))

    def _init_queue(self):
        self._nest_visits = {}
        self._nest_progress = {}
        self._use_named_nests = (guide.TARGETS in self.config and self.game_lang == 'zh_CN'
                                 and abs(self.width / max(1, self.height) - 16/9) <= .02)
        if self.config.get(guide.TARGETS) and not self._use_named_nests:
            self.log_warning('Selected nests require the Simplified Chinese 16:9 guidebook')
            self.queues = []
            return
        quests = self.config.get(guide.FARM) or [guide.NIGHT, guide.NEST]
        self._nest_rechecked = False
        self._nest_pages = {}
        if guide.NEST in quests:
            self._nest_pages[guide.NEST] = (self.go_nest, self.go_nest_scroll)
        if guide.NIGHT in quests:
            self._nest_pages[guide.NIGHT] = (self.go_nightmare, self.go_nightmare_scroll)
        self.queues = [action for actions in self._nest_pages.values() for action in actions]

    def go_nightmare(self):
        self.open_boss_book('mengyan')
        self.log_info(self.tr('go nightmare'))

    def go_nightmare_scroll(self):
        self.open_boss_book('mengyan')
        self.click(3737 / 3840, 0.54, after_sleep=1)
        self.log_info(self.tr('go nightmare scroll'))

    def go_nest(self):
        self.open_boss_book('canxiang')

    def go_nest_scroll(self):
        self.open_boss_book('canxiang')
        self.click(0.9730, 0.8806, after_sleep=1)

    def wait_book(self, feature='gray_book_all_monsters', time_out=3):
        if self._use_named_nests and feature == 'gray_book_boss':
            return self.wait_feature(feature, box='box_gray_book', threshold=0.65,
                                     time_out=time_out, settle_time=1)
        return super().wait_book(feature, time_out)

    def find_nest(self):
        if self._use_named_nests and self.queues:
            action = self.queues[0].__name__
            if action in ('go_nest', 'go_nest_scroll'):
                return guide.find_selected_nest(self, guide.NEST, NestTarget)
            if action in ('go_nightmare', 'go_nightmare_scroll'):
                return guide.find_selected_nest(self, guide.NIGHT, NestTarget)
        counts = self.ocr(0.35, 0.25, 1, 0.96, match=self.count_re)
        for count_box in counts:
            for match in re.finditer(self.count_re, count_box.name):
                numerator = match.group(1)
                denominator = match.group(2)
                if numerator != denominator and denominator in ['24', '36', '48', '41'] and numerator == '0':
                    cache_key = self._make_nest_cache_key(count_box, denominator)
                    if cache_key in self._unreachable_nests:
                        self.log_info(self.tr('skip cached unreachable nightmare nest: {cache_key}').format(cache_key=cache_key))
                        continue
                    # A missed fight can return to the book with the same 0/N row
                    # still eligible and fresh combat/pickup retries.
                    visits = self._nest_visits.get(cache_key, 0)
                    if visits >= self.max_zero_progress_visits:
                        self._skip_stalled_nest(NestTarget(count_box, cache_key))
                        continue
                    self._nest_visits[cache_key] = visits + 1
                    self.log_info(self.tr('{count_box} is not complete').format(count_box=count_box))
                    count_box.x = self.width_of_screen(0.9)
                    count_box.y -= count_box.height * 0.9
                    count_box.height = 1
                    count_box.width = 1
                    return NestTarget(count_box, cache_key)

    def _make_nest_cache_key(self, count_box, denominator):
        action_name = self.queues[0].__name__ if self.queues else 'unknown'
        screen_height = max(self.height_of_screen(1), 1)
        row_y = (count_box.y + count_box.height / 2) / screen_height
        row_slot = round(row_y / 0.02)
        # 使用粗粒度行槽位，避免 OCR 坐标轻微抖动导致同一目标被重复点击。
        return f'{action_name}:{denominator}:{row_slot}'


def convert_image_to_negative(img):
    to_gray = False
    _mat = img
    if len(_mat.shape) == 3:
        to_gray = True
        _mat = cv2.cvtColor(_mat, cv2.COLOR_BGR2GRAY)
    _, _mat = cv2.threshold(_mat, 80, 255, cv2.THRESH_BINARY)
    _mat = cv2.bitwise_not(_mat)
    if to_gray:
        _mat = cv2.cvtColor(_mat, cv2.COLOR_GRAY2BGR)
    return _mat


from ok import run_task
from config import config

if __name__ == "__main__":
    run_task(config, task=NightmareNestTask, debug=True)
