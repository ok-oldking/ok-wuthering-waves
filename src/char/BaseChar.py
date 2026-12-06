import time  # noqa
from enum import IntEnum, StrEnum  # noqa
from typing import Any  # noqa

import cv2  # noqa
import numpy as np  # noqa

from ok import Config, Logger  # noqa
from src import text_white_color  # noqa

SKILL_TIME_OUT = 15
RESONANCE_STILL_READY_TIME_OUT = 2  # stop pressing E once it has stayed ready this long after the first press


class CharType(StrEnum):
    """定义角色定位枚举。"""
    MAIN_DPS = 'MainDps'  # 主输出
    SUB_DPS = 'SubDps'  # 副输出
    HEALER = 'Healer'  # 治疗者


class SwitchPriority(IntEnum):
    NO = 0
    LOW = 100
    NORMAL = 200
    HIGH = 300
    MUST = 400


class Elements(IntEnum):
    SPECTRO = 0
    ELECTRIC = 1
    FIRE = 2
    ICE = 3
    WIND = 4
    HAVOC = 5


Role = CharType
role_values = [role for role in CharType]  # 角色定位枚举值的列表

DEFAULT_BUFF_TIME_BY_TYPE = {
    CharType.MAIN_DPS: 14,
    CharType.SUB_DPS: 14,
    CharType.HEALER: 28,
}


def get_default_buff_time(char_type=CharType.MAIN_DPS):
    return DEFAULT_BUFF_TIME_BY_TYPE.get(CharType(char_type or CharType.MAIN_DPS), 0)


class BaseChar:
    """角色基类，定义了游戏角色的通用属性和行为。

    AI editing guide:
    - Character subclasses usually override ``do_perform`` for the on-field rotation.
    - Use helper methods such as ``click_resonance``, ``click_liberation``,
      ``click_echo``, ``heavy_attack``, ``continues_normal_attack``, and
      ``switch_next_char`` instead of sending raw keys directly.
    - Keep loops bounded by timeouts and call ``self.task.next_frame()`` or
      ``self.sleep(...)`` while waiting for UI state changes.
    - ``char_type`` and ``buff_time`` are configured by CharFactory; custom code
      should not hard-code team role unless the character's mechanics require it.
    """

    HEALER_FULL_CON_SWITCH_LOCKOUT = 16.0

    def __init__(self, task, index, char_name=None, confidence=1, ring_index=-1, char_type=CharType.MAIN_DPS,
                 buff_time=None):
        """初始化角色基础属性。

        Args:
            task (BaseCombatTask): 所属的战斗任务对象。
            index (int): 角色在队伍中的索引 (0, 1, 2)。
            char_name (str, optional): 角色名称。默认为 None。
        """
        self.white_off_threshold = 0.01
        self.task = task
        self.sleep_adjust = 0
        self.char_name = char_name
        self.index = index
        self.ring_index = ring_index  # for con check
        self.last_switch_time = -1
        self.last_switch_in_time = -1
        self.last_full_con_switch_time = -1
        self.last_res = -1
        self.last_echo = -1
        self.last_liberation = -1
        self.has_intro = False
        self.has_sub_dps_intro = False
        self.is_current_char = False
        self._liberation_available = False
        self._resonance_available = False
        self._echo_available = False
        self.full_ring_area = 0
        self.last_perform = 0
        self.current_con = 0
        self.has_tool_box = False
        self.intro_motion_freeze_duration = 0.9
        self.last_outro_time = -1
        self.confidence = confidence
        self._buff_time = 0
        self._buff_time_configured = False
        self.set_char_type(char_type)
        self.set_buff_time(buff_time)
        self.last_buff_time = -1
        self.logger = Logger.get_logger(self.name)
        self.check_f_on_switch = not self.is_healer
        self.cycle_start_time = 0.0
        self.cycle_time_out = 1.1
        self.cycle_intro_time = 1.2
        self.target_box_short_combat_check = False

    def set_char_type(self, char_type=CharType.MAIN_DPS):
        """设置角色定位，默认为主输出。"""
        self._char_type = CharType(char_type or CharType.MAIN_DPS)
        if not self._buff_time_configured:
            self._buff_time = get_default_buff_time(self.char_type)

    def get_char_type(self):
        return self._char_type

    @property
    def char_type(self):
        return self.get_char_type()

    def set_buff_time(self, buff_time=None):
        self._buff_time_configured = buff_time is not None
        self._buff_time = get_default_buff_time(self.char_type) if buff_time is None else float(buff_time)

    @property
    def type(self):
        return self.char_type

    @property
    def is_healer(self):
        return self.char_type == CharType.HEALER

    @property
    def is_main_dps(self):
        return self.char_type == CharType.MAIN_DPS

    @property
    def is_sub_dps(self):
        return self.char_type == CharType.SUB_DPS

    def get_buff_time(self):
        return self._buff_time

    @property
    def buff_time(self):
        return self.get_buff_time()

    def has_buff(self):
        return self.buff_time > 0 and self.last_buff_time > 0 and (
                self.time_elapsed_accounting_for_freeze(self.last_buff_time) < self.buff_time)

    def has_all_buff(self):
        """Return whether an intro arrives with both teammates' timed buffs active."""
        if not self.has_intro:
            return False
        other_chars = [char for char in getattr(self.task, 'chars', []) if char and char is not self]
        return len(other_chars) == 2 and all(char.buff_time > 0 and char.has_buff() for char in other_chars)

    def cycle(self):
        self.cycle_start()
        while self.time_elapsed_accounting_for_freeze(
                self.cycle_start_time) < self.cycle_time_out + self.cycle_intro_time:
            if self.do_cycle():
                self.cycle_sleep()
                continue
            else:
                break
        self.switch_next_char()

    def do_cycle(self):
        return

    def cycle_start(self):
        self.cycle_start_time = time.time()

    def cycle_sleep(self, duration=0.1):
        to_sleep = duration - (time.time() - self.cycle_start_time)
        self.task.check_f_break()
        self.sleep(to_sleep)

    def flying_based_on_resonance(self):
        if not self.has_cd('resonance') and not self.task.box_highlighted('resonance'):
            return True

    def skip_combat_check(self):
        """是否在某些操作中跳过战斗状态检查。

        Returns:
            bool: 如果跳过则返回 True。
        """
        return False

    def use_tool_box(self):
        """如果角色装备了探索工具箱, 则使用它。"""
        if self.has_tool_box:
            self.task.send_key(self.task.key_config['Tool Key'])
            self.has_tool_box = False

    @property
    def name(self):
        """获取角色类名作为其名称。

        Returns:
            str: 角色类名字符串。
        """
        return f"{self.__class__.__name__}"

    def __eq__(self, other):
        """比较两个角色对象是否相同 (基于名称和索引)。"""
        if isinstance(other, BaseChar):
            return self.name == other.name and self.index == other.index
        return False

    def perform(self):
        """执行当前角色的主要战斗行动序列。

        ``perform`` is called by AutoCombatTask when this character is current.
        Subclasses should normally customize ``do_perform`` and leave this wrapper
        intact so timing/logging behavior remains consistent.
        """
        self.last_perform = time.time()
        self.do_perform()
        self.logger.debug(f'set current char false {self.index}')

    def wait_down(self, click=True):
        """等待角色从空中落下到地面。"""
        if not self.task.has_lavitator and self.has_intro:
            if click:
                self.continues_normal_attack(self.intro_motion_freeze_duration)
            else:
                self.sleep(self.intro_motion_freeze_duration)
        else:
            start = time.time()
            while self.flying() and time.time() - start < 2.5:
                if click:
                    self.task.click(interval=0.2)
                else:
                    self.sleep(0.2)
                self.task.next_frame()
                # self.logger.debug('wait_down')

    def wait_intro(self, time_out=1.2, click=True):
        """等待角色入场动画结束。

        Args:
            time_out (float, optional): 等待超时时间 (秒)。默认为 1.2。
            click (bool, optional): 等待期间是否持续点击。默认为 True。
        """
        if self.has_intro:
            self.task.wait_until(self.down, post_action=self.click_with_interval if click else None, time_out=time_out)

    def down(self):
        """判断角色是否已落地 (通过技能是否可用判断)。

        Returns:
            bool: 如果已落地则返回 True。
        """
        return (self.current_resonance() > 0 and not self.has_cd('resonance')) or (
                self.current_liberation() > 0 and not self.has_cd('liberation'))

    def click_with_interval(self, interval=0.1):
        """以指定间隔执行点击操作。

        Args:
            interval (float, optional): 点击间隔。默认为 0.1。
        """
        self.click(interval=interval)

    def click(self, *args: Any, **kwargs: Any):
        """执行一次点击操作 (代理到 task.click)。"""
        kwargs['down_time'] = 0.01
        self.task.click(*args, **kwargs)

    def do_perform(self):
        """执行角色的标准战斗行动。

        This default rotation is intentionally conservative: wait for intro,
        use echo/liberation/resonance when available, consume forte with heavy
        attack if needed, then switch. Character-specific files replace this
        method with their own bounded rotation logic.
        """
        self.wait_intro(1.2)
        self.click_echo(time_out=0)
        self.click_liberation()
        if not self.click_resonance()[0]:
            self.heavy_click_forte(self.is_mouse_forte_full)
        self.switch_next_char()

    def has_cd(self, box_name):
        """检查指定技能是否在冷却中 (代理到 task.has_cd)。

        Args:
            box_name (str): 技能UI区域名称。

        Returns:
            bool: 如果在冷却则返回 True。
        """
        return self.task.has_cd(box_name)

    def is_available(self, percent, box_name):
        """判断技能是否可用 (基于UI百分比和冷却状态)。

        Args:
            percent (float): 技能UI白色像素百分比。
            box_name (str): 技能UI区域名称。

        Returns:
            bool: 如果可用则返回 True。
        """
        return percent == 0 or not self.has_cd(box_name)

    def switch_out(self, con_full=False):
        """角色被切换下场时的状态更新。"""
        self.last_switch_time = time.time()
        switched_with_full_con = con_full or self.current_con == 1
        if self.is_healer and switched_with_full_con:
            self.last_full_con_switch_time = self.last_switch_time
        self.is_current_char = False
        self.has_intro = False
        self.has_sub_dps_intro = False
        if switched_with_full_con:
            if self.buff_time > 0:
                self.last_buff_time = self.last_switch_time
            self.logger.info(f'switch_out at full con set current_con to 0')
            self.current_con = 0

    def __repr__(self):
        """返回角色类名作为其字符串表示。"""
        return self.__class__.__name__

    def switch_next_char(self, post_action=None, free_intro=False, target_low_con=False):
        """切换到下一个角色 (代理到 task.switch_next_char)。

        Args:
            post_action (callable, optional): 切换后执行的动作。默认为 None。
            free_intro (bool, optional): 是否强制认为拥有入场技。默认为 False。
            target_low_con (bool, optional): 是否优先切换到低协奏值角色。默认为 False。

        Notes:
            Call this when the character has finished its useful field time.
            It snapshots availability, handles toolbox state, and lets the task
            choose the best teammate according to role, intro, and priority.
        """
        self.is_forte_full()
        self.has_intro = False
        self.has_sub_dps_intro = False
        self._liberation_available = self.liberation_available()
        self.use_tool_box()
        self.task.switch_next_char(self, post_action=post_action, free_intro=free_intro,
                                   target_low_con=target_low_con)

    def sleep(self, sec, check_combat=True):
        previous_skip_combat_check = getattr(self.task, 'skip_combat_check', False)
        if not check_combat:
            self.task.skip_combat_check = True
        try:
            self.task.sleep(sec)
        finally:
            self.task.skip_combat_check = previous_skip_combat_check

    def alert_skill_failed(self):
        self.task.log_error(self.task.tr('Click skill failed, check if the keybinding is correct in ok-ww settings!'),
                            notify=True)
        self.task.screenshot('click_resonance too long, breaking')

    def click_resonance(self, post_sleep=0, has_animation=False, send_click=True, animation_min_duration=0,
                        check_cd=False, time_out=0, click_f=True):
        """尝试点击并释放共鸣技能。

        Args:
            post_sleep (float, optional): 释放技能后的休眠时间。默认为 0。
            has_animation (bool, optional): 技能是否有释放动画。默认为 False。
            send_click (bool, optional): 在释放技能前是否发送普通点击。默认为 True。
            animation_min_duration (float, optional): 动画的最短持续时间。默认为 0。
            check_cd (bool, optional): 是否严格检查冷却时间。默认为 False。
            click_f (bool, optional): 进入动画且达到最短动画时长后，是否每 0.1 秒发送 F。默认为 True。

        Returns:
            tuple: (是否成功点击 (bool), 技能持续时间 (float), 是否检测到动画 (bool))。
        """
        clicked = False
        self.logger.debug(f'click_resonance start')
        last_click = 0
        last_op = 'click'
        resonance_click_time = 0
        start = time.time()
        animation_start = 0
        last_f_click = 0
        if time_out == 0:
            the_time_out = SKILL_TIME_OUT
        else:
            the_time_out = time_out
        while True:
            if time.time() - start > the_time_out:
                self.task.in_liberation = False
                if the_time_out == 0:
                    self.alert_skill_failed()
                break
            elif self.task.in_liberation and time.time() - start > 6:
                self.task.in_liberation = False
                break
            if has_animation:
                if not self.task.in_team()[0]:
                    self.task.in_liberation = True
                    now = time.time()
                    if animation_start == 0:
                        animation_start = now
                    the_time_out = SKILL_TIME_OUT
                    if now - resonance_click_time > 6:
                        self.task.in_liberation = False
                        self.logger.error(f'resonance animation too long, breaking')
                    if (click_f and now - animation_start >= animation_min_duration
                            and now - last_f_click >= 0.1):
                        self.task.send_key('f')
                        last_f_click = now
                    self.task.next_frame()
                    self.check_combat()
                    continue
                elif self.task.in_liberation:
                    self.task.in_liberation = False
                    self.logger.debug(f'click_resonance animated break')
                    break

            self.check_combat()
            now = time.time()
            if not self.resonance_available() and (
                    not has_animation or now - start > animation_min_duration):
                self.logger.debug(f'click_resonance not available break')
                break
            if (time_out == 0 and not has_animation and resonance_click_time != 0
                    and now - resonance_click_time > RESONANCE_STILL_READY_TIME_OUT):
                # The icon still reads as ready after pressing (a skill with charges, a
                # follow-up form, or a press the game ignored). Waiting out
                # SKILL_TIME_OUT here kept characters on field for 15s+.
                self.logger.info(f'click_resonance still available '
                                 f'{now - resonance_click_time:.1f}s after first press, stop')
                break
            self.logger.debug(f'click_resonance resonance_available click')

            if now - last_click > 0.1:
                if send_click and last_op == 'resonance':
                    self.task.click()
                    last_op = 'click'
                    continue
                if self.resonance_available():
                    if resonance_click_time == 0:
                        clicked = True
                        resonance_click_time = now
                        self.record_resonance_use()
                    last_op = 'resonance'
                    self.send_resonance_key()
                    if has_animation:  # sleep if there will be an animation like Jinhsi
                        self.sleep(0.2, check_combat=False)
                last_click = now
            self.task.next_frame()
        self.task.in_liberation = False
        if clicked:
            self.sleep(post_sleep)
        duration = time.time() - resonance_click_time if resonance_click_time != 0 else 0
        if animation_start > 0:
            self.add_freeze_duration(resonance_click_time, time.time() - animation_start)
        self.logger.debug(f'click_resonance end clicked {clicked} duration {duration} animated {animation_start > 0}')
        return clicked, duration, animation_start > 0

    def send_resonance_key(self, post_sleep=0, interval=-1, down_time=0.01):
        """发送共鸣技能按键。

        Args:
            post_sleep (float, optional): 发送后的休眠时间。默认为 0。
            interval (float, optional): 按键按下和释放的间隔。默认为 -1 (使用默认值)。
            down_time (float, optional): 按键按下的持续时间。默认为 0.01。
        """
        self._resonance_available = False
        self.task.send_key(self.get_resonance_key(), interval=interval, down_time=down_time, after_sleep=post_sleep)

    def send_echo_key(self, after_sleep=0, interval=-1, down_time=0.01):
        """发送声骸技能按键。

        Args:
            after_sleep (float, optional): 发送后的休眠时间。默认为 0。
            interval (float, optional): 按键按下和释放的间隔。默认为 -1 (使用默认值)。
            down_time (float, optional): 按键按下的持续时间。默认为 0.01。
        """
        self._echo_available = False
        self.task.send_key(self.get_echo_key(), interval=interval, down_time=down_time, after_sleep=after_sleep)

    def heavy_click_forte(self, check_fun=None):
        """ 如果回路可用, 重击点击回路直到不可用
        """
        if check_fun is None:
            check_fun = self.is_forte_full
        if check_fun():
            self.task.mouse_down()
            success = self.task.wait_until(lambda: not check_fun(), time_out=2)
            self.task.mouse_up()
            self.sleep(0.05)
            return success

    def send_liberation_key(self, after_sleep=0, interval=-1, down_time=0.01):
        """发送共鸣解放按键。

        Args:
            after_sleep (float, optional): 发送后的休眠时间。默认为 0。
            interval (float, optional): 按键按下和释放的间隔。默认为 -1 (使用默认值)。
            down_time (float, optional): 按键按下的持续时间。默认为 0.01。
        """
        self._liberation_available = False
        self.task.send_key(self.get_liberation_key(), interval=interval, down_time=down_time, after_sleep=after_sleep)

    def record_resonance_use(self):
        """更新共鸣技能的最后使用时间。"""
        self.last_res = time.time()

    def record_liberation_use(self):
        """更新共鸣解放的最后使用时间。"""
        self.last_liberation = time.time()

    def record_echo_use(self):
        """更新声骸技能的最后使用时间。"""
        self.last_echo = time.time()

    def click_echo(self, duration=0, sleep_time=0, time_out=1):
        """尝试点击并释放声骸技能。

        Args:
            duration (float, optional): 技能期望的持续按键时间 (用于持续型声骸)。默认为 0。
            sleep_time (float, optional): 释放后的休眠时间 (似乎未使用)。默认为 0。
            time_out (float, optional): 操作超时时间，召唤型声骸可设为 0。默认为 1。

        Returns:
            bool: 如果成功点击则返回 True。
        """
        if time_out == 0 and self.echo_available():
            self.send_echo_key()
            self.record_echo_use()
            self.logger.debug('click echo')
            return True
        if self.task.is_open_world_auto_combat() and self.ring_index == Elements.FIRE:
            self.logger.debug(f'open world do not use motorcycle echo')
            return False
        self.logger.debug(f'click_echo start duration: {duration}')
        if self.has_cd('echo'):
            self.logger.debug('click_echo has cd return ')
            return False
        clicked = False
        start = time.time()
        last_click = 0
        time_out += duration
        while True:
            if time.time() - start > time_out:
                self.logger.info("click_echo time out")
                return False
            if not self.echo_available() and (duration == 0 or not clicked):
                break
            now = time.time()
            if duration > 0 and start != 0:
                if now - start > duration:
                    break
            if now - last_click > 0.1:
                if not clicked:
                    self.record_echo_use()
                    clicked = True
                self.send_echo_key()
                last_click = now
            if now - start > SKILL_TIME_OUT:
                self.logger.error(f'click_echo too long {clicked}')
                self.alert_skill_failed()
                break
            self.task.next_frame()
        self.logger.debug(f'click_echo end {clicked}')
        return clicked

    def is_open_world_auto_combat(self):
        return self.task.is_open_world_auto_combat()

    def check_combat(self):
        """检查战斗状态 (代理到 task.check_combat)。"""
        self.task.check_combat()

    def reset_state(self):
        """重置角色的战斗相关状态 (如入场技标记)。

        BaseCombatTask calls this after loading the team. Do not store long-term
        combat decisions only in these fields; they are refreshed whenever the
        team is re-read from the screen.
        """
        self.has_intro = False
        self.has_sub_dps_intro = False
        self.current_con = 0
        self.last_full_con_switch_time = -1
        self.has_tool_box = False
        self._liberation_available = False
        self._echo_available = False
        self._resonance_available = False

    def click_liberation(self, con_less_than=-1, send_click=False, wait_if_cd_ready=0.1,
                         animation_min_duration=0, click_f=True):
        """尝试点击并释放共鸣解放。

        Args:
            con_less_than (float, optional): 仅当协奏值小于此值时释放。默认为 -1 (不检查)。
            send_click (bool, optional): 进入动画后是否发送普通点击。默认为 False。
            wait_if_cd_ready (float, optional): 如果技能冷却即将完成, 等待多少秒。默认为 0。
            animation_min_duration (float, optional): 动画的最短持续时间。默认为 0。
            click_f (bool, optional): 进入动画且达到最短动画时长后，是否每 0.1 秒发送 F。默认为 True。

        Returns:
            bool: 如果成功释放则返回 True。
        """
        if not self.task.use_liberation:
            return False
        if con_less_than > 0:
            if self.get_current_con() > con_less_than:
                return False
        self.logger.debug(f'click_liberation start')
        start = time.time()
        last_click = 0
        clicked = False
        if not self.task.in_liberation:
            while self.liberation_available():  # clicked and still in team wait for animation
                self.logger.debug(f'click_liberation liberation_available click')
                if send_click:
                    self.click(interval=0.1)
                now = time.time()
                if now - last_click > 0.1:
                    self.send_liberation_key()
                    if not clicked:
                        clicked = True
                    last_click = now
                if time.time() - start > SKILL_TIME_OUT:
                    self.alert_skill_failed()
                    self.task.raise_not_in_combat('too long clicking a liberation')
                self.task.next_frame()
            if clicked:
                if self.task.wait_until(lambda: not self.task.in_team()[0], time_out=0.4,
                                        post_action=self.click_with_interval if send_click else None):
                    self.task.in_liberation = True
                    self.logger.debug(f'not in_team successfully casted liberation')
                else:
                    self.task.in_liberation = False
                    self.logger.warning(f'clicked liberation but no effect')
                    return False
            else:
                start = time.time()
                while not self.has_cd('liberation') and time.time() - start < wait_if_cd_ready:
                    self.send_liberation_key(after_sleep=0.05)
                    if self.task.wait_until(lambda: not self.task.in_team()[0], time_out=0.1):
                        self.task.in_liberation = True
                        self.logger.debug(f'not in_team successfully casted liberation')
                if not self.task.in_liberation:
                    return False
        start = time.time()
        last_f_click = 0
        while not self.task.in_team()[0]:
            self.task.in_liberation = True
            if not clicked:
                clicked = True
            if send_click:
                self.click(interval=0.1)
            now = time.time()
            if (click_f and now - start >= animation_min_duration
                    and now - last_f_click >= 0.1):
                self.task.send_key('f')
                last_f_click = now
            if now - start > 7:
                self.task.in_liberation = False
                self.task.raise_not_in_combat('too long a liberation, the boss was killed by the liberation')
            self.task.next_frame()
        duration = time.time() - start
        self.add_freeze_duration(start, duration)
        self.record_liberation_use()
        self.task.in_liberation = False
        self._liberation_available = False
        if clicked:
            self.logger.info(f'click_liberation end {duration}')
        return clicked

    def on_combat_end(self, chars):
        """当战斗结束时, 角色可能需要执行的特定清理逻辑。

        Args:
            chars (list[BaseChar]): 队伍中所有角色的列表。
        """
        pass

    def add_freeze_duration(self, start, duration=-1.0, freeze_time=0.1):
        """添加冻结持续时间 (代理到 task.add_freeze_duration)。"""
        self.task.add_freeze_duration(start, duration, freeze_time)

    def time_elapsed_accounting_for_freeze(self, start, intro_motion_freeze=False):
        """计算扣除冻结时间后经过的时间 (代理到 task.time_elapsed_accounting_for_freeze)。"""
        return self.task.time_elapsed_accounting_for_freeze(start, intro_motion_freeze)

    def get_liberation_key(self):
        """获取共鸣解放按键 (代理到 task.get_liberation_key)。"""
        return self.task.get_liberation_key()

    def get_echo_key(self):
        """获取声骸技能按键 (代理到 task.get_echo_key)。"""
        return self.task.get_echo_key()

    def get_resonance_key(self):
        """获取共鸣技能按键 (代理到 task.get_resonance_key)。"""
        return self.task.get_resonance_key()

    def get_switch_priority(self, current_char=None, has_intro=False, target_low_con=False):
        """Return whether this character is a normal, required, or blocked switch target.

        Override this for special team logic. Higher integer values are selected
        first; the named priority bands are spaced by 100 so callers can return
        values such as ``SwitchPriority.HIGH + 1``.
        """
        # The selector applies the shared healer lockout separately so its
        # deadlock fallback can still respect character-specific NO priorities.
        return SwitchPriority.NORMAL

    def healer_full_con_switch_locked(self):
        return (
            self.is_healer
            and self.last_full_con_switch_time >= 0
            and self.time_elapsed_accounting_for_freeze(self.last_full_con_switch_time)
            < self.HEALER_FULL_CON_SWITCH_LOCKOUT
        )

    def resonance_available(self):
        """判断共鸣技能是否可用。

        Args:
            current (float, optional): 可选的, 当前共鸣技能UI白色像素百分比。默认为 None。
            check_ready (bool, optional): 是否检查技能UI是否完全点亮。默认为 False。
            check_cd (bool, optional): 是否严格检查冷却时间。默认为 False。

        Returns:
            bool: 如果可用则返回 True。
        """
        return self.available('resonance', check_color=False)

    def available(self, box, check_color=True, check_cd=True):
        if self.is_current_char:
            return self.task.available(box, check_color=check_color, check_cd=check_cd)
        else:
            return not self.task.has_cd(box, self.index)

    def echo_available(self):
        """判断声骸技能是否可用。

        Args:
            current (float, optional): 可选的, 当前声骸技能UI白色像素百分比。默认为 None。

        Returns:
            bool: 如果可用则返回 True。
        """
        return self.available('echo', check_color=False)

    def extra_action_available(self):
        """判断最左边的额外技能是否可用。

        Args:
            current (float, optional): 可选的, 当前声骸技能UI白色像素百分比。默认为 None。

        Returns:
            bool: 如果可用则返回 True。
        """
        return self.available('extra_action', check_color=True, check_cd=False)

    def is_con_full(self):
        if self.current_con == 1:
            return True
        """判断当前协奏值是否已满 (代理到 task.is_con_full)。"""
        return self.task.is_con_full()

    def get_current_con(self):
        if self.current_con == 1:
            return 1
        """获取当前协奏值百分比 (代理到 task.get_current_con)。"""
        self.current_con = self.task.get_current_con()
        return self.current_con

    def is_mouse_forte_full(self):
        """判断使用重击角色的forte是否满, 使用找图更加精确
            Returns:
                bool: 如果充满/可用则返回 True。
        """
        return self.task.find_mouse_forte()

    def is_e_forte_full(self):
        return self.task.find_e_forte()

    def is_forte_full(self):
        """判断共鸣回路是否已充满/可用。

        Returns:
            bool: 如果充满/可用则返回 True。
        """
        box = self.task.box_of_screen_scaled(3840, 2160, 2251, 1993, 2311, 2016, name='forte_full', hcenter=True)
        white_percent = self.task.calculate_color_percentage(forte_white_color, box)
        # num_labels, stats = get_connected_area_by_color(box.crop_frame(self.task.frame), forte_white_color,
        #                                                 connectivity=8)
        # total_area = 0
        # for i in range(1, num_labels):
        #     # Check if the connected co  mponent touches the border
        #     left, top, width, height, area = stats[i]
        #     total_area += area
        # white_percent = total_area / box.width / box.height
        # if self.task.debug:
        #     self.task.screenshot(f'{self}_forte_{white_percent}')
        # self.logger.debug(f'is_forte_full {white_percent}')
        box.confidence = white_percent
        self.task.draw_boxes('forte_full', box)
        return white_percent > 0.08

    def liberation_available(self, check_color=True):
        """判断共鸣解放是否可用。

        Returns:
            bool: 如果可用则返回 True。
        """
        return self.available('liberation', check_color=check_color)

    def __str__(self):
        """返回角色类名作为其字符串表示。"""
        return self.__repr__()

    def normal_attack_until_can_switch(self):
        """普通攻击直到可以切人。"""
        self.task.click()
        while self.time_elapsed_accounting_for_freeze(self.last_perform) < 1.1:
            self.task.click(interval=0.1)

    def need_fast_perform(self):
        current_char = self.task.get_current_char(raise_exception=False) if hasattr(self.task,
                                                                                    'get_current_char') else self
        for char in getattr(self.task, 'chars', []):
            if char is None or char == current_char:
                continue
            if char.get_switch_priority(current_char=current_char, has_intro=False,
                                        target_low_con=False) >= SwitchPriority.MUST:
                self.logger.info(f'In lock with {char}')
                return True
        return False

    def wait_switch_cd(self):
        since_last_switch = self.time_elapsed_accounting_for_freeze(self.last_perform)
        if since_last_switch <= 1:
            self.logger.debug(f'wait_switch_cd {since_last_switch}')
            self.continues_normal_attack(1 - since_last_switch)

    def continues_normal_attack(self, duration, interval=0.1, after_sleep=0, click_resonance_if_ready_and_return=False,
                                until_con_full=False):
        """持续进行普通攻击一段时间。

        Args:
            duration (float): 持续时间 (秒)。
            interval (float, optional): 每次攻击的间隔时间。默认为 0.1。
            click_resonance_if_ready_and_return (bool, optional): 如果共鸣技能可用, 是否立即释放并返回。默认为 False。
            until_con_full (bool, optional): 是否持续攻击直到协奏值满。默认为 False。
        """
        start = time.time()
        while time.time() - start < duration:
            if click_resonance_if_ready_and_return and self.resonance_available():
                return self.click_resonance()
            if until_con_full and self.is_con_full():
                return
            self.task.click()
            self.sleep(interval)
        self.sleep(after_sleep)

    def continues_click_until(self, condition, time_out, interval=0.1):
        """Left-click until condition() is truthy or time_out seconds elapse.

        Checks the condition before clicking and refreshes the frame on each
        retry. Returns True when the condition is met, or False on timeout.
        A non-positive timeout checks the condition once without clicking.
        """
        if time_out <= 0:
            return bool(condition())
        return bool(self.task.wait_until(
            condition, time_out=time_out, settle_time=0,
            pre_action=self.check_combat,
            post_action=lambda: self.click(interval=interval),
        ))

    def continues_click(self, key, duration, interval=0.1):
        """持续发送指定按键一段时间。

        Args:
            key (str): 要发送的按键。
            duration (float): 持续时间 (秒)。
            interval (float, optional): 每次发送按键的间隔。默认为 0.1。
        """
        start = time.time()
        while time.time() - start < duration:
            self.task.send_key(key, interval=interval)

    def continues_right_click(self, duration, interval=0.1, direction_key=None):
        """持续进行鼠标右键点击操作一段时间，可选同时按住方向键。

        Args:
            duration (float): 持续时间 (秒)。
            interval (float, optional): 每次发送按键的间隔。默认为 0.1。
            direction_key (str, optional): 如果指定，则在点击期间同时按下此键（如 'w'、'a'、's'、'd'）。
        """
        if direction_key is not None:
            self.task.send_key_down(direction_key)
            self.task.next_frame()
        start = time.time()
        while time.time() - start < duration:
            self.task.click(interval=interval, key="right")
        if direction_key is not None:
            self.task.send_key_up(direction_key)

    def normal_attack(self):
        """执行一次普通攻击。"""
        self.logger.debug('normal attack')
        self.check_combat()
        self.task.click()

    def heavy_attack(self, duration=0.6):
        """执行一次重攻击。

        Args:
            duration (float, optional): 重攻击按键按下的持续时间。默认为 0.6。
        """
        self.check_combat()
        self.logger.debug('heavy attack start')
        self.task.mouse_down()
        self.sleep(duration)
        self.task.mouse_up()
        self.sleep(0.01)
        self.logger.debug('heavy attack end')

    def current_resonance(self):
        """获取当前共鸣技能UI白色像素百分比。"""
        return self.task.calculate_color_percentage(text_white_color,
                                                    self.task.get_box_by_name('box_resonance'))

    def current_echo(self):
        """获取当前声骸技能UI白色像素百分比。"""
        return self.task.calculate_color_percentage(text_white_color,
                                                    self.task.get_box_by_name('box_echo'))

    def current_liberation(self):
        """获取当前共鸣解放UI白色像素百分比。"""
        return self.task.calculate_color_percentage(text_white_color, self.task.get_box_by_name('box_liberation'))

    def flying(self):
        """通过控物判断是否在空中"""
        if not self.task.has_lavitator:
            return False
        percent = self.task.calculate_color_percentage(text_white_color, self.task.get_box_by_name('edge_levitator'))
        return percent < 0.1

    def check_outro(self):
        """协奏入场时判断延奏来源

        Returns:
            string:非协奏入场返回'null'，否则范围角色名如'char_sanhua'
        """
        if not self.has_intro:
            return 'null'
        time = 0
        outro = 'null'
        for i, char in enumerate(self.task.chars):
            if char == self:
                pass
            elif char.last_switch_time > time:
                time = char.last_switch_time
                outro = char.char_name
        self.logger.info(f'erned outro from {outro}')
        return outro

    def is_first_engage(self):
        """判断角色是否为触发战斗时的登场角色。"""
        result = (0 <= self.last_perform - self.task.combat_start < 0.4)
        if result:
            self.logger.info('first engage')
        return result

    def wait_switch(self):
        """检查是否要暂缓切人。"""
        return False

    def switch_other_char(self, allow_auto_combat=False):
        char_count = len(self.task.chars)
        target_index = None
        for char in self.task.chars:
            if (char and char.is_healer and char.index != self.index
                    and char.get_switch_priority(current_char=self, has_intro=False)
                    > SwitchPriority.NO):
                target_index = char.index
                break
        if target_index is None:
            for offset in range(1, char_count):
                char = self.task.chars[(self.index + offset) % char_count]
                if (char and char.get_switch_priority(current_char=self, has_intro=False)
                        > SwitchPriority.NO):
                    target_index = char.index
                    break
        if target_index is None:
            target_index = (self.index + 1) % char_count
        next_char = str(target_index + 1)

        from src.task.AutoCombatTask import AutoCombatTask
        if isinstance(self.task, AutoCombatTask) and not allow_auto_combat:
            self.logger.debug('AutoCombatTask, skip switch_other_char')
            return
        self.logger.debug(f'{self.char_name} on_combat_end {self.index} switch next char: {next_char}')
        start = time.time()
        while time.time() - start < 6:
            in_team, current_index, count = self.task.in_team()
            if in_team and current_index != self.index:
                for char in self.task.chars:
                    if char:
                        char.is_current_char = (char.index == current_index)
                break
            else:
                self.task.send_key(next_char)
            self.sleep(0.2, False)
        self.logger.debug(f'switch_other_char on_combat_end {self.index} switch end')

    def has_long_action(self):
        """是否有长动作条"""
        return self.task.find_one(self.task.get_target_names()[0], box='box_target_enemy_long', threshold=0.6)

    def has_long_action2(self):
        """是否有长动作条"""
        return self.task.find_one(self.task.get_target_names()[0], box='target_box_long2', threshold=0.6)

    def has_short_action(self):
        """是否有短动作条"""
        if hasattr(self.task, 'has_short_action'):
            return self.task.has_short_action()
        return self.task.find_one(self.task.get_target_names()[0], box='target_box_short', threshold=0.6)

    def f_break(self, check_f_on_switch=False, force=False):
        """使用F进行击破
           若self.check_f_on_switch为False则不在切走前自动按F,须在逻辑中手动添加。
           另外击破动画带全局时停且目前无法识别动画,可能会出现计时问题
        """
        if force:
            self.task.send_key('f', after_sleep=0.05)
        if check_f_on_switch and not self.check_f_on_switch:
            return False
        return self.task.f_break()


forte_white_color = {  # 用于检测共鸣回路UI元素可用状态的白色颜色范围。
    'r': (244, 255),  # Red range
    'g': (246, 255),  # Green range
    'b': (250, 255)  # Blue range
}

dot_color = {  # 用于检测技能冷却CD提示点 (通常在技能图标下方) 的颜色范围。
    'r': (195, 255),  # Red range
    'g': (195, 255),  # Green range
    'b': (195, 255)  # Blue range
}
