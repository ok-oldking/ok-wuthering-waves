"""曼弗雷德徽记连打：依次带每个徽记击败他，完成「命运挑战」里的六项。"""
import re
import time

from src.task.square_up.emblems import DEFAULT

BOSS = '曼弗雷德'
CHAIN = (DEFAULT, '灵药徽记', '热焰徽记', '不夜徽记', '聚响徽记', '共舞徽记')
MAX_LOSSES = 6              # 同一个徽记连输这么多次就停下


class ChainMixin:
    def _reset_chain(self):
        self._chain_until = 0       # 正在回去找他，最迟到什么时候
        self._chain_steps = 0
        self._chain_losses = 0

    def _chain_next(self):
        """下一个还没完成的徽记；没开连打或都打完了则返回空。"""
        if not self.config.get('曼弗雷德徽记连打'):
            return ''
        done = self.config.get('_已完成徽记') or []
        return next((e for e in CHAIN if e not in done), '')

    def _wanted_emblem(self):
        return (self._facing_boss and self._chain_next()) or self.config.get('徽记') or DEFAULT

    def _chain_check_opponent(self, name):
        """打开挑战详情时调用；连打途中点到了别人就退出来。返回是否可以继续。"""
        self._facing_boss = BOSS in name
        if not name and self._chain_next():
            self._stop_chain('没认出对手的名字')
            return False
        if self._chain_until and not self._facing_boss:
            self._stop_chain(f'找到的是「{name}」，不是{BOSS}')
            self.send_key('esc', after_sleep=1)
            return False
        self._chain_until = 0
        return True

    def _chain_result(self, won, started):
        """结算时调用，started 为本任务开始这一局时的难度。返回输了之后要不要再打。"""
        emblem = self._chain_next()
        if not emblem or not self._facing_boss:
            return False
        if not started:                     # 带的不一定是这个徽记，不能计入
            self._stop_chain('这一局不是自动开始的，没有计入')
            return False
        if not won and started == '对决':
            self._stop_chain('对决要付旧瓶盖，输了不会自动重打')
            return False
        if not won:
            self._chain_losses += 1
            if self._chain_losses >= MAX_LOSSES:
                self._stop_chain(f'带{emblem}连输了 {MAX_LOSSES} 次')
                return False
            return True
        self._chain_losses = 0
        self.config['_已完成徽记'] = [*(self.config.get('_已完成徽记') or []), emblem]
        following = self._chain_next()
        if following:
            self.log_info(f'{BOSS}连打：{emblem}完成，下一个{following}')
            self._chain_until, self._chain_steps = time.time() + 120, 0
        else:
            self.config['曼弗雷德徽记连打'], self.config['_已完成徽记'] = False, []
            self.log_info(f'{BOSS}连打：六个徽记全部完成', notify=True)
        return False

    def _stop_chain(self, reason):
        self._chain_until = self._chain_losses = 0
        self.log_warning(f'{BOSS}连打停下了：{reason}。走到他面前打开挑战详情可以继续。', notify=True)

    def _chain_return(self):
        """打完回到大世界后，重新打开他的挑战详情。返回是否做了操作。"""
        if not self._chain_until:
            return False
        if not self.config.get('曼弗雷德徽记连打'):     # 玩家中途关掉了
            self._chain_until = 0
            return False
        if time.time() > self._chain_until or self._chain_steps > 16:
            self._stop_chain('没能重新找到他')
            return False
        if self._has((.6, .4, .95, .7), '挑战'):
            self.send_key('f', after_sleep=1.5)
        elif self.in_team_and_world():
            self._chain_steps += 1
            self.send_key('w', down_time=.25, after_sleep=.6)
        elif self.ocr(.3, .72, .7, .88, match=re.compile('.')) and not self._has((0, .72, .1, .82), '.'):
            self.send_key('f', after_sleep=.8)          # 对话中（加载页的文字在左边，不会误按）
        else:
            return False
        return True
