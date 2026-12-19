# EnhanceEchoTask.py
import re
import time
import os

from ok import FindFeature, Logger
from ok.feature.Box import get_bounding_box
from ok.util.file import clear_folder
from src.scene.WWScene import WWScene
from src.task.BaseWWTask import BaseWWTask
from src.task.task_icons import task_icon

logger = Logger.get_logger(__name__)

number_pattern = re.compile(r"^[\d.%％ ]+$")
property_pattern = re.compile(r"[\u4e00-\u9fff]{2,}")


class EnhanceEchoTask(BaseWWTask, FindFeature):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "⬆️ 批量强化声骸(游戏与okww语言必须为简体/繁体中文)"
        self.icon = task_icon('echo-upgrade')
        self.group_name = 'Echo Management'
        self.group_icon = task_icon('category-echo')
        self.description = "点击B进入背包, 在过滤器中选择需要强化的声骸, 并按照等级从0排序后开始."
        self.fail_reason = ""
        self.supported_languages = ["zh_CN", "zh_TW"]
        self.default_config.update({
            '必须有双爆': True,
            '双爆出现之前必须全有效词条': True,
            '双爆总计>=': 13.8,
            '首条双爆>=': 6.9,
            '有效词条>=': 3,
            '第一条必须为有效词条': True,
            '有效词条': ['暴击', '暴击伤害', '攻击百分比'],
            'Alternate Substats': [],
            'Pause after Success': True,
        })
        self.config_type["有效词条"] = {'type': "multi_selection",
                                        'options': ['暴击伤害', '暴击', '攻击百分比', '生命百分比', '防御百分比',
                                                    '攻击', '生命', '防御',
                                                    '共鸣效率', '普攻伤害加成',
                                                    '重击伤害加成', '共鸣解放伤害加成',
                                                    '共鸣技能伤害加成']}
        self.config_type['Alternate Substats'] = {
            'type': 'multi_selection', 'options': list(self.config_type['有效词条']['options']),
        }
        self.config_description = {
            'Alternate Substats': 'Optional second group. Either group must meet the same rules on its own.',
            '必须有双爆': '如果开启，声骸最终必须同时拥有暴击和暴击伤害。如果剩余孔位不足以凑齐双爆，则丢弃',
            '双爆出现之前必须全有效词条': '开启后，在暴击或暴击伤害词条出现之前，前面的所有词条必须都在有效词条列表中',
            '双爆总计>=': '当声骸同时存在暴击和爆伤时，需要满足 暴击 + (爆伤/2) >= 此数值',
            '首条双爆>=': '仅检查第一条出现的暴击或暴击伤害是否满足条件, 爆伤/2',
            '有效词条>=': '声骸满级时需达到的有效词条数量，若剩余孔位无法凑齐该数量，则停止强化并丢弃',
            '第一条必须为有效词条': '如果开启，第一个副词条必须在有效词条列表中且符合数值要求，否则直接丢弃',
            '有效词条': '定义哪些属性被视为有效',
            'Pause after Success': 'When a success occurs, send notification and pause task',
        }

    def find_echo_enhance(self):
        return self.ocr(0.82, 0.86, 0.97, 0.96, match='培养')

    def is_0_level(self):
        return self.ocr(0.65, 0.35, 1, 0.57, match=re.compile('声骸技能'))

    def select_0_level_echo(self):
        # 3.7 起从培养界面返回后, 背包选中并滚动到刚强化的声骸, 不再停在第一格
        self.click(0.13, 0.21, after_sleep=0.5)  # 第一格
        if self.is_0_level():
            return True
        for _ in range(2):  # 升降序切换两次, 列表回到顶部
            self.click(0.35, 0.917, after_sleep=0.5)
        self.click(0.13, 0.21, after_sleep=0.5)
        return self.is_0_level()

    def run(self):
        self.info_set('成功声骸数量', 0)
        self.info_set('失败声骸数量', 0)
        clear_folder('screenshots')
        while True:
            enhance = self.find_echo_enhance()
            if not enhance:
                raise Exception(self.tr("Start after filtering Echoes on the bag's Echo screen!"))
            if not self.select_0_level_echo():
                total = self.info_get('成功声骸数量') + self.info_get('失败声骸数量')
                if self.debug:
                    self.screenshot('无可强化声骸')
                self.log_info(self.tr('No more Echoes to enhance. Finished! Enhanced: {total}, matching: {matching}').format(total=total, matching=self.info_get('成功声骸数量')),
                              notify=True)
                if self.info_get('成功声骸数量') >= 1:
                    try:
                        os.startfile(os.path.abspath("screenshots"))
                    except Exception as e:
                        self.log_error(self.tr('Cannot open screenshot folder: {e}').format(e=e))
                return
            start = time.time()
            while time.time() - start < 5:
                if enhance:
                    self.click(enhance, after_sleep=0.5)
                enhance = self.find_echo_enhance()
                if not enhance:
                    break

            while True:
                start_wait = time.time()
                have_add_mat = False
                while time.time() - start_wait < 5:
                    add_mat = self.find_add_mat()
                    if add_mat:
                        have_add_mat = True
                        self.click(add_mat, after_sleep=0.3)
                    else:
                        self.next_frame()
                        if have_add_mat:
                            break
                if not have_add_mat:
                    raise Exception(self.tr('Enable staged material insertion in enhancement settings!'))

                if not self.wait_click_ocr(0.1, 0.88, 0.29, 0.96, match=['强化并调谐'],
                                           settle_time=0.1,
                                           after_sleep=1.5):
                    if self.ocr(0.17, 0.88, 0.29, 0.96, match=['强化']):
                        raise Exception(self.tr('Enable simultaneous tuning in enhancement settings!'))
                    else:
                        raise Exception(self.tr('Cannot find Enhance and Tune!'))
                while handle := self.wait_ocr(0.24, 0.18, 0.75, 0.98,
                                              match=[re.compile('不再提示'), '调谐成功', re.compile('点击任')],
                                              time_out=2):
                    if handle[0].name in ['本次登录不再提示', '本次登入不再提示']:
                        self.click_skip_dialog_confirm()
                    elif handle[0].name in ['点击任意位置返回', '调谐成功']:
                        self.click(handle, after_sleep=1)
                    else:
                        self.sleep(0.5)
                self.sleep(0.1)
                texts = self.ocr(0.09, 0.3, 0.40, 0.53)
                self.log_info(self.tr('ocr values: {texts}').format(texts=texts))
                properties = [p for p in self.find_boxes(texts, match=property_pattern) if '辅音' not in p.name]
                for p in properties:
                    match = property_pattern.search(p.name)
                    if match:
                        p.name = match.group()
                values = self.find_boxes(texts, match=number_pattern)
                self.info_set('属性', properties)
                self.info_set('值', values)

                if not self.check_echo_stats(properties, values):
                    self.trash_and_esc()
                    break

                if len(properties) >= 5:
                    self.lock_and_esc()
                    break

    def find_confirm(self):
        button_box = self.box_of_screen(0.60, 0.65, 0.82, 0.82)
        if confirm := self.find_one('echo_enhance_confirm', box=button_box, threshold=0.7):
            return [confirm]
        return self.ocr(box=button_box, match='确认')

    def check_echo_stats(self, properties, values):
        self.fail_reason = ""
        paired_stats = []
        unmatched_values = values.copy()
        alternate = self.config.get('Alternate Substats')
        # Recheck the first slot on every upgrade so a previously rejected group
        # cannot become eligible when a later stat is revealed.
        if alternate:
            properties = sorted(properties, key=lambda prop: prop.y)
        for prop in properties:
            matched_val_text = "0"
            if unmatched_values:
                closest_val = min(unmatched_values, key=lambda v: abs(prop.y - v.y))
                matched_val_text = closest_val.name
                unmatched_values.remove(closest_val)
            paired_stats.append((prop.name, matched_val_text))

        groups = [self.config.get('有效词条') or []]
        if alternate:
            groups.append(alternate)
        for group in groups:
            failure = self._stat_group_failure(paired_stats, group, bool(alternate))
            if failure is None:
                return True
        self.fail_reason, message = failure
        self.log_info(message)
        return False

    def _stat_group_failure(self, paired_stats, valid_stats, recheck_first):
        invalid_count = 0
        total_count = len(paired_stats)

        crit_rate_val = 0
        crit_dmg_val = 0
        has_crit_rate = False
        has_crit_dmg = False

        checked_first_crit = False
        has_encountered_crit = False

        for index, (p_raw, v_str) in enumerate(paired_stats):
            p = p_raw
            if '暴击伤害' in p:
                p = '暴击伤害'
            elif '暴击' in p:
                p = '暴击'
            elif '攻击' in p:
                p = '攻击' + ('百分比' if '%' in v_str or '％' in v_str else '')
            elif '生命' in p:
                p = '生命' + ('百分比' if '%' in v_str or '％' in v_str else '')
            elif '防御' in p:
                p = '防御' + ('百分比' if '%' in v_str or '％' in v_str else '')
            elif '效率' in p:
                p = '共鸣效率'
            elif '普攻' in p:
                p = '普攻伤害加成'
            elif '重击' in p:
                p = '重击伤害加成'
            elif '解放' in p:
                p = '共鸣解放伤害加成'
            elif '技能' in p:
                p = '共鸣技能伤害加成'

            v = parse_number(v_str)

            is_valid_prop = True
            is_crit_stat = p in ['暴击', '暴击伤害']

            if self.config.get(
                    '双爆出现之前必须全有效词条') and '暴击' in valid_stats and '暴击伤害' in valid_stats and not has_encountered_crit:
                if not is_crit_stat:
                    if p not in valid_stats:
                        return (f'双爆前含无效_{p}',
                                self.tr('Invalid substat {p} before both CRIT stats; discarding').format(p=p))
                else:
                    has_encountered_crit = True

            if is_valid_prop and p not in valid_stats:
                is_valid_prop = False
                self.log_debug(f'非有效词条, {p} 不符合条件')

            if p == '暴击':
                has_crit_rate = True
                crit_rate_val += v
                if '暴击' in valid_stats and not checked_first_crit:
                    checked_first_crit = True
                    if v < self.config.get('首条双爆>='):
                        return (f'首条暴击不足_{v}',
                                self.tr('First CRIT Rate {v} < {minimum}; discarding').format(v=v, minimum=self.config.get('首条双爆>=')))

            elif p == '暴击伤害':
                has_crit_dmg = True
                crit_dmg_val += v
                if '暴击伤害' in valid_stats and not checked_first_crit:
                    checked_first_crit = True
                    if v / 2 < self.config.get('首条双爆>='):
                        return (f'首条爆伤不足_{v}',
                                self.tr('First CRIT DMG {v} < {minimum}; discarding').format(v=v, minimum=self.config.get('首条双爆>=')))

            if not is_valid_prop:
                if recheck_first and index == 0 and self.config.get('第一条必须为有效词条'):
                    return '首条无效', self.tr('The first substat must be valid; discarding')
                invalid_count += 1

        self.info_set('不符合条件属性', invalid_count)

        if self.config.get('必须有双爆'):
            missing_crit = (0 if has_crit_rate else 1) + (0 if has_crit_dmg else 1)
            remaining_slots = 5 - total_count
            if remaining_slots < missing_crit:
                return (f'无法凑齐双爆_缺{missing_crit}',
                        self.tr('Cannot obtain both CRIT stats ({missing_crit} missing, {remaining_slots} slots left); discarding').format(missing_crit=missing_crit, remaining_slots=remaining_slots))

        if has_crit_rate and has_crit_dmg:
            total_score = crit_rate_val + (crit_dmg_val / 2)
            if total_score < self.config.get('双爆总计>='):
                return (f'双爆总计不足_{total_score:.1f}',
                        self.tr('Combined CRIT score {total_score:.1f} < {minimum}; discarding').format(total_score=total_score, minimum=self.config.get('双爆总计>=')))

        if total_count == 1 and self.config.get('第一条必须为有效词条') and invalid_count == 1:
            return ('首条无效',
                    self.tr('The first substat must be valid; discarding'))

        valid_count = total_count - invalid_count
        remaining_slots = 5 - total_count
        if (valid_count + remaining_slots) < self.config.get('有效词条>='):
            return (f'有效词条不足_上限{valid_count + remaining_slots}',
                    self.tr('Not enough remaining slots for the required valid substats; discarding'))

        return None

    def find_add_mat(self):
        return self.wait_ocr(0.09, 0.6, 0.38, 0.86, match=['阶段放入'], time_out=1)

    def esc(self):
        start = time.time()
        while not self.find_echo_enhance() and time.time() - start < 10:
            self.send_key('esc', interval=4, after_sleep=0.2)
        self.sleep(0.1)

    def trash_and_esc(self):
        self.info_incr('失败声骸数量')
        start = time.time()
        success = False
        drop_status_box = get_bounding_box([
            self.get_box_by_name('echo_dropped'),
            self.get_box_by_name('echo_not_dropped'),
        ]).scale(1.05)
        while time.time() - start < 5:
            drop_status = self.find_best_match_in_box(drop_status_box,
                                                      ['echo_dropped', 'echo_not_dropped'], threshold=0.7)
            if not drop_status:
                raise Exception(self.tr("Cannot determine the Echo's discard state!"))
            if drop_status.name == 'echo_not_dropped':
                self.send_key('z', after_sleep=1)
            else:
                self.log_info(self.tr('Discarded successfully!'))
                success = True
                break
        if not success:
            raise Exception(self.tr('Failed to discard!'))
        safe_reason = re.sub(r'[<>:"/\\|?*]', '', self.fail_reason)
        self.screenshot_echo(f'failed/{self.info_get("失败声骸数量")}_{safe_reason}')
        self.esc()
        self.log_info(self.tr('Does not meet the requirements; discarding'))
        self.wait_ocr(0.82, 0.86, 0.97, 0.96, match='培养', settle_time=0.1)

    def screenshot_echo(self, name):
        echo = self.box_of_screen(0.09, 0.09, 0.37, 0.55).crop_frame(self.frame)
        self.screenshot(name=name, frame=echo)

    def lock_and_esc(self):
        self.info_incr('成功声骸数量')
        start = time.time()
        success = False
        lock_status_box = get_bounding_box([
            self.get_box_by_name('echo_locked'),
            self.get_box_by_name('echo_not_locked'),
        ]).scale(1.05)
        while time.time() - start < 5:
            drop_status = self.find_best_match_in_box(lock_status_box,
                                                      ['echo_locked', 'echo_not_locked'], threshold=0.7)
            if not drop_status:
                raise Exception(self.tr("Cannot determine the Echo's lock state!"))
            if drop_status.name == 'echo_not_locked':
                self.send_key('c', after_sleep=1)
            else:
                self.log_info(self.tr('Locked successfully!'))
                success = True
                break
        if not success:
            raise Exception(self.tr('Failed to lock!'))
        self.screenshot_echo(f'success/{self.info_get("成功声骸数量")}')
        self.log_info(self.tr('Succeeded and locked'))
        if self.config.get('Pause after Success'):
            self.log_info(self.tr('Matching Echo found; task paused'), notify=True)
            self.pause()
        self.esc()
        self.wait_ocr(0.82, 0.86, 0.97, 0.96, match='培养', settle_time=0.1)


def parse_number(text):
    try:
        return float(text.replace('％', '%').split('%')[0])
    except (ValueError, IndexError):
        return 0.0
