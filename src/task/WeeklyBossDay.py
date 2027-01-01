"""Weekly Challenge override for Daily Task.

On selected weekdays, skip the normal stamina/daily-activity farm and clear the
configured Weekly Challenge boss three times, claiming each reward. The override
lives in Daily Task's config, so Multi-account per-account configuration can set
different days, bosses, runs and difficulty for each account.
"""

import re
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta

from ok import TaskDisabledException
from src.task import boss_picker
from src.task.BaseCombatTask import CharDeadException, CharRevivedException
from src.task.account.RuntimeTaskConfig import RuntimeTaskConfig
from src.task.WWOneTimeTask import WWOneTimeTask

WEEKLY_OVERRIDE_ENABLED = 'Weekly Boss Day Override'
WEEKLY_OVERRIDE_DAYS = 'Weekly Boss Override Days'
WEEKLY_OVERRIDE_BOSS = 'Weekly Boss Override Boss'
WEEKLY_OVERRIDE_RUNS = 'Weekly Boss Override Runs'
WEEKLY_OVERRIDE_LEVEL = 'Weekly Boss Override Boss Level'

WEEKDAY_NAMES = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')
WEEKDAYS = ('周一', '周二', '周三', '周四', '周五', '周六', '周日')
_WEEKDAY_ALIASES = {
    'monday': 0, 'mon': 0, '周一': 0, '星期一': 0, '礼拜一': 0,
    'tuesday': 1, 'tue': 1, '周二': 1, '星期二': 1, '礼拜二': 1,
    'wednesday': 2, 'wed': 2, '周三': 2, '星期三': 2, '礼拜三': 2,
    'thursday': 3, 'thu': 3, '周四': 3, '星期四': 3, '礼拜四': 3,
    'friday': 4, 'fri': 4, '周五': 4, '星期五': 4, '礼拜五': 4,
    'saturday': 5, 'sat': 5, '周六': 5, '星期六': 5, '礼拜六': 5,
    'sunday': 6, 'sun': 6, '周日': 6, '周天': 6, '星期日': 6, '星期天': 6, '礼拜天': 6,
}

SERVER_RESET_HOUR = 4
COST = 60
CLAIM_COST_PATTERN = re.compile(r'领取奖励需消耗\s*(\d+)\s*点结晶波片')
RESULT_BUTTON_REGIONS = ((0.25, 0.78, 0.76, 0.90), (0.15, 0.68, 0.85, 0.97))
EXIT_TEXT = ('退出副本', '退出挑战', '退出挑戰', '退出', 'Exit', 'Leave')
RETRY_TEXT = ('重新挑战', '重新挑戰', '再次挑战', '再次挑戰', 'Rechallenge')


def compact_text(text):
    return re.sub(r'\s+', '', str(text or ''))


def as_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in ('1', 'true', 'yes', 'on', '是', '开启', '启用')
    return bool(value)


def weekly_boss_names():
    return list(boss_picker.NAMES[boss_picker.WEEKLY])


@dataclass(frozen=True)
class WeeklyBossDayResult:
    completed: int
    claimed: int
    runs: int

    @property
    def complete(self):
        return self.completed >= self.runs and self.claimed >= self.runs


def current_weekday_index(now=None):
    """Return 0 for Monday through 6 for Sunday using the 04:00 game reset day."""
    now = now or datetime.now()
    # Daily/weekly reset is 04:00 server time; 00:00-03:59 still belongs to the previous day.
    return (now - timedelta(hours=SERVER_RESET_HOUR)).weekday()


def weekday_label(index):
    return WEEKDAYS[int(index) % 7]


def selected_weekday_indexes(value):
    if value is None:
        return set()
    if isinstance(value, str):
        items = [value]
    elif isinstance(value, (list, tuple, set)):
        items = list(value)
    else:
        items = [value]
    result = set()
    for item in items:
        key = str(item or '').strip().lower()
        if not key:
            continue
        if key in _WEEKDAY_ALIASES:
            result.add(_WEEKDAY_ALIASES[key])
        elif key.isdigit() and 1 <= int(key) <= 7:
            # Also accept stored numbers (1=Monday ... 7=Sunday).
            result.add(int(key) - 1)
    return result


def is_override_day(config, now=None):
    config = config or {}
    if not as_bool(config.get(WEEKLY_OVERRIDE_ENABLED, False)):
        return False
    days = selected_weekday_indexes(config.get(WEEKLY_OVERRIDE_DAYS))
    return current_weekday_index(now) in days


def resolve_weekly_boss_index(value):
    names = weekly_boss_names()
    if isinstance(value, int):
        index = value
    else:
        text = str(value or '').strip()
        if text in names:
            index = names.index(text) + 1
        elif text.isdigit():
            index = int(text)
        else:
            raise ValueError(f'未知的战歌重奏 Boss：{text or "未选择"}')
    if not 1 <= index <= len(names):
        raise ValueError(f'战歌重奏 Boss 序号超出范围：{index}（当前共有 {len(names)} 个）')
    return index


def parse_runs(value, default=3):
    try:
        runs = int(str(value).strip())
    except (TypeError, ValueError):
        return default
    return max(1, min(9, runs))


def parse_level(value):
    text = str(value or '').strip()
    return text if text in ('50', '60', '70', '80', '90') else '80'


def parse_max_retries(value, default=10):
    try:
        return max(0, int(str(value).strip()))
    except (TypeError, ValueError):
        return default


@contextmanager
def weekly_challenge_config(actor, boss_index, level, runs, max_recovery_retries):
    original = actor.config
    prior_portrait = getattr(actor, '_portrait_target', None)
    values = {
        'Teleport to Boss': 'Weekly Challenge',
        'Which Weekly Boss to Teleport': int(boss_index),
        'Boss Level': str(level),
        'Boss': 'Other',
        'Repeat Farm Count': int(runs),
        'Combat Wait Time': 0,
        'Use Liberation': True,
        'Switch to Healer before and after Combat': True,
        'Max Recovery Retries': max_recovery_retries,
        # Force selection by number instead of the saved portrait choice.
        '_weekly_portrait': 0,
    }
    actor.config = RuntimeTaskConfig(values, actor.default_config)
    actor._portrait_target = None
    try:
        yield actor.config
    finally:
        actor.config = original
        actor._portrait_target = prior_portrait


def _claim_cost(actor):
    try:
        boxes = actor.ocr(0.25, 0.4, 0.75, 0.55, match=CLAIM_COST_PATTERN) or []
    except TaskDisabledException:
        raise
    except Exception:
        boxes = []
    for box in boxes:
        match = CLAIM_COST_PATTERN.search(compact_text(getattr(box, 'name', '')))
        if match:
            return int(match.group(1))
    return None


def _claim_dialog_open(actor):
    if _result_buttons(actor):
        return False
    try:
        if actor.find_one('claim_stamina_sign'):
            return True
    except TaskDisabledException:
        raise
    except Exception:
        pass
    try:
        if actor.find_one('claim_cancel_button_hcenter_vcenter',
                          horizontal_variance=0.05, vertical_variance=0.1,
                          threshold=0.8):
            return True
    except TaskDisabledException:
        raise
    except Exception:
        pass
    return _claim_cost(actor) is not None


def _result_buttons(actor):
    for region in RESULT_BUTTON_REGIONS:
        try:
            boxes = actor.ocr(*region) or []
        except TaskDisabledException:
            raise
        except Exception:
            continue
        exit_box = None
        retry_box = None
        for box in boxes:
            text = compact_text(getattr(box, 'name', ''))
            if exit_box is None and any(word in text for word in EXIT_TEXT):
                exit_box = box
            if retry_box is None and any(word in text for word in RETRY_TEXT):
                retry_box = box
        if exit_box is not None and retry_box is not None:
            return {'exit': exit_box, 'retry': retry_box}
    return None


def _claim_weekly_reward(actor):
    """Find the reward interaction after combat and confirm a single claim."""
    actor.sleep(1)
    for _ in range(3):
        if _claim_dialog_open(actor):
            break
        # Already on the result screen: this run was claimed before recovery.
        if _result_buttons(actor):
            return False
        try:
            actor.walk_to_treasure(send_f=True, raise_if_not_found=False)
        except TaskDisabledException:
            raise
        except Exception as error:
            actor.log_debug(f'Weekly boss day: walk to reward failed: {error}')
        if _claim_dialog_open(actor):
            break
        try:
            actor.pick_f(handle_claim=False)
        except TaskDisabledException:
            raise
        except Exception as error:
            actor.log_debug(f'Weekly boss day: press F for reward failed: {error}')
        if actor.wait_until(lambda: _claim_dialog_open(actor), time_out=2,
                            raise_if_not_found=False):
            break
        actor.sleep(0.8)
    if not _claim_dialog_open(actor):
        if _result_buttons(actor):
            return False
        raise RuntimeError('未出现战歌重奏奖励领取弹窗，无法确认奖励已领取')
    actor.sleep(0.8)
    cost = _claim_cost(actor)
    if cost is None:
        # A dialog with a double-claim option: left button is the single claim.
        actor.click_dialog_left_button()
    elif cost == COST:
        actor.click_dialog_right_button()
    else:
        raise RuntimeError(f'战歌重奏领奖消耗 {cost} 结晶波片，与预期 {COST} 不符，已停止避免误扣')
    if not actor.wait_until(lambda: _result_buttons(actor) is not None, time_out=30,
                            raise_if_not_found=False):
        raise RuntimeError('已提交战歌重奏奖励领取，但未检测到结算页（退出副本/重新挑战）')
    return True


def _restart_weekly_challenge(actor):
    buttons = _result_buttons(actor)
    if buttons is None:
        raise RuntimeError('未找到「重新挑战」结算按钮')
    actor.log_info('战歌重奏日替：点击「重新挑战」进入下一轮')
    actor.click(buttons['retry'], after_sleep=1)
    try:
        actor.wait_click_skip_dialog_confirm(time_out=3)
    except TaskDisabledException:
        raise
    except Exception as error:
        actor.log_debug(f'战歌重奏日替：重新挑战确认弹窗跳过: {error}')
    actor.wait_in_team_and_world(time_out=120)


def _leave_weekly_challenge(actor):
    buttons = _result_buttons(actor)
    if buttons is not None:
        actor.log_info('战歌重奏日替：退出副本返回大世界')
        actor.click(buttons['exit'], after_sleep=1)
        actor.wait_until(actor.in_world, time_out=120, raise_if_not_found=False)
        actor.wait_in_team_and_world(time_out=30, raise_if_not_found=False)
        return
    try:
        actor.ensure_main(time_out=120)
    except TaskDisabledException:
        raise
    except Exception as error:
        actor.log_debug(f'战歌重奏日替：退出副本后回主界面失败: {error}')


def _prepare_actor(actor):
    WWOneTimeTask.run(actor)
    actor.use_liberation = actor.config.get('Use Liberation', True)
    actor.realm_entry_at_heal_point = False
    actor._in_realm = actor.in_realm()
    actor.manage_boss_parameters()
    actor._farm_start_time = time.time()
    actor._has_treasure = False
    actor.is_revived = False
    actor.treat_as_not_in_realm = False
    actor._just_entered_boss_realm = False
    actor._teleport_walk_result = None
    actor.init_parameters()


def _run_weekly_boss_claims(actor, runs, max_recovery_retries):
    previous_end_condition = actor.combat_end_condition

    def weekly_end_condition():
        try:
            return not actor.check_health_bar()
        except TaskDisabledException:
            raise
        except Exception:
            return True

    actor.combat_end_condition = weekly_end_condition
    completed = 0
    claimed_count = 0
    recovery = 0
    try:
        _prepare_actor(actor)
        actor.teleport_to_configured_boss_and_prepare()
        while completed < runs:
            try:
                actor.in_realm_check(60)
                actor.log_info(f'战歌重奏日替：开始第 {completed + 1}/{runs} 次挑战')
                actor.sleep(actor.combat_wait_time)
                actor.combat_once(wait_combat_time=20, raise_if_not_found=False, target=True)
                claimed = _claim_weekly_reward(actor)
                completed += 1
                if claimed:
                    claimed_count += 1
                actor.log_info(
                    f'战歌重奏日替：第 {completed}/{runs} 次完成'
                    f'{"并领取奖励" if claimed else "（已在结算页）"}')
                if completed < runs:
                    _restart_weekly_challenge(actor)
                else:
                    try:
                        _leave_weekly_challenge(actor)
                    except TaskDisabledException:
                        raise
                    except Exception as error:
                        # All rewards are claimed; leave the final cleanup to DailyTask.
                        actor.log_warning(f'战歌重奏日替：退出副本未确认，继续收尾：{error}')
            except TaskDisabledException:
                raise
            except CharRevivedException:
                recovery += 1
                if recovery >= max_recovery_retries:
                    actor.log_info(
                        f'战歌重奏日替：超过阵亡恢复上限 ({max_recovery_retries})，停止，已完成 {completed}/{runs} 次',
                        notify=True)
                    break
                actor.log_info(
                    f'战歌重奏日替：角色阵亡，已恢复并重新传送（{recovery}/{max_recovery_retries}）')
                actor.realm_entry_at_heal_point = False
                actor.is_revived = False
                try:
                    actor.ensure_main(time_out=120)
                except TaskDisabledException:
                    raise
                except Exception as error:
                    actor.log_debug(f'战歌重奏日替：阵亡后回主界面失败: {error}')
                actor.teleport_to_configured_boss_and_prepare()
                continue
            except CharDeadException:
                raise
            except Exception as error:
                if type(error).__name__ == 'RealmRestartError':
                    raise
                if recovery >= max_recovery_retries:
                    raise
                recovery += 1
                actor.log_warning(
                    f'战歌重奏日替：挑战异常，重新传送重试（{recovery}/{max_recovery_retries}）：{error}')
                try:
                    actor.ensure_main(time_out=120)
                except TaskDisabledException:
                    raise
                except Exception as inner:
                    actor.log_debug(f'战歌重奏日替：异常后回主界面失败: {inner}')
                actor.teleport_to_configured_boss_and_prepare()
                continue
        return WeeklyBossDayResult(completed=completed, claimed=claimed_count, runs=runs)
    finally:
        actor.combat_end_condition = previous_end_condition


def run_weekly_boss_day(actor, boss_index, runs=3, level='80', max_recovery_retries=10):
    """Run and claim the configured Weekly Challenge boss on actor (FarmEchoTask)."""
    runs = parse_runs(runs)
    level = parse_level(level)
    max_recovery_retries = parse_max_retries(max_recovery_retries)
    with weekly_challenge_config(actor, boss_index, level, runs, max_recovery_retries):
        return _run_weekly_boss_claims(actor, runs, max_recovery_retries)
