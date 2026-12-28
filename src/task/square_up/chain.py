"""两种连打：曼弗雷德徽记连打（依次带每个徽记击败他，完成「命运挑战」里的六项），以及困难对决连打。"""
import re
import time
from difflib import SequenceMatcher

from src.task.square_up.emblems import DEFAULT, EMBLEMS

BOSS = '曼弗雷德', 'Manfred'
CHAIN = (DEFAULT, '灵药徽记', '热焰徽记', '不夜徽记', '聚响徽记', '共舞徽记')
ROW = 'Hard then Duel'      # 困难对决连打的设置名
ARRIVE = 20                 # 打完人就在面前，回到大世界后原地等提示出现，最多等几秒；绝不自己走动
MAX_LOSSES = 6              # 同一个徽记连输这么多次就停下


def _plain(name):
    return re.sub(r'\W', '', name).lower()


def _same(one, other):
    """是不是同一个对手；长名字可能被截断，也可能认错一两个字母。"""
    one, other = sorted((_plain(one), _plain(other)), key=len)
    if len(one) < 2:
        return one == other
    return other.startswith(one) or SequenceMatcher(None, one, other).ratio() >= .9


class ChainMixin:
    def _reset_chain(self):
        self._chain_until = 0       # 正在回去找他，最迟到什么时候
        self._chain_arrived = 0     # 什么时候回到大世界的
        self._chain_losses = 0
        self._row_name = self._opponent = ''    # 困难打赢后要回去对决的对手，以及眼前的对手
        self._returning = False     # 这次是连打自己回来的

    def _row_next(self):
        """困难对决连打：眼前的对手接下来打哪个难度；都打过了则返回空。"""
        tabs = self._tabs()
        if not tabs:
            return '困难'                     # 排位对手没有难度，直接打；读不出来的话选难度时会报错
        for difficulty in ('困难', '对决'):
            if difficulty == '对决' and any(_same(self._opponent, won) for won in self.config.get('_duels_won') or []):
                continue                    # 自己也记一份，绝不重复押注
            if difficulty in tabs and not self._beaten(difficulty):
                return difficulty
        self.log_info(self.tr('{name} is already beaten on Hard and in a Duel').format(name=self._opponent))
        return ''

    def _row_result(self, won, started):
        """困难对决连打的结算，返回要不要点再次挑战。对决要押旧瓶盖，输了不自动重打。"""
        name, self._row_name = self._opponent, self._opponent
        if won and started == '困难':
            self._chain_losses = 0
            self._chain_until, self._chain_arrived = time.time() + 120, 0
        elif won:
            self._row_name = ''
            self.config['_duels_won'] = sorted({*(self.config.get('_duels_won') or []), _plain(name)})
            self.log_info(self.tr('{name} is beaten on Hard and in a Duel').format(name=name), notify=True)
        elif started == '困难':
            self._chain_losses += 1
            if self._chain_losses < MAX_LOSSES:
                return True
            self._stop_chain(self.tr('lost {count} times in a row').format(count=MAX_LOSSES))
        else:
            self._stop_chain(self.tr('lost the Duel, which is not replayed because it costs Old Bottle Caps'))
        return False

    def _chain_next(self):
        """下一个还没完成的徽记；没开连打或都打完了则返回空。"""
        if not self.config.get('Manfred Emblem Chain'):
            return ''
        done = self.config.get('_chain_done') or []
        return next((e for e in CHAIN if e not in done), '')

    def _wanted_emblem(self):
        if self._facing_boss and (emblem := self._chain_next()):
            return emblem
        chosen = self.config.get('Emblem')
        return next((name for name, option in EMBLEMS.items() if option == chosen), DEFAULT)

    def _chain_check_opponent(self, name):
        """打开挑战详情时调用；连打途中点到了别人就退出来。返回是否可以继续。"""
        self._facing_boss = any(boss in name for boss in BOSS)
        if not _same(name, self._opponent):
            self._chain_losses = 0
        self._opponent, self._returning = name, False
        if self._row_name and self._chain_until:
            wanted = self._row_name
            if not _same(name, wanted):
                self._stop_chain(self.tr('found {name} instead of {wanted}').format(name=name or '?', wanted=wanted))
                self.send_key('esc', after_sleep=1)
                return False
            self._row_name, self._chain_until, self._returning = '', 0, True
            return True
        self._row_name = ''
        if not name and self._chain_next():
            self._stop_chain(self.tr("could not read the opponent's name"))
            return False
        if self._chain_until and not self._facing_boss:
            self._stop_chain(self.tr('found {name} instead of Manfred').format(name=name))
            self.send_key('esc', after_sleep=1)
            return False
        self._chain_until = 0
        return True

    def _chain_result(self, won, started):
        """结算时调用，started 为本任务开始这一局时的难度。返回输了之后要不要再打。"""
        emblem = self._chain_next()
        if not emblem or not self._facing_boss:
            return self._row_result(won, started) if self.config.get(ROW) and started in ('困难', '对决') else False
        if not started:                     # 带的不一定是这个徽记，不能计入
            self._stop_chain(self.tr('this match was not started by the task and does not count'))
            return False
        if not won:
            self._chain_losses += 1
            if self._chain_losses >= MAX_LOSSES:
                self._stop_chain(self.tr('lost {count} times in a row with {emblem}').format(
                    count=MAX_LOSSES, emblem=self.tr(EMBLEMS[emblem])))
                return False
            return True
        self._chain_losses = 0
        self.config['_chain_done'] = [*(self.config.get('_chain_done') or []), emblem]
        following = self._chain_next()
        if following:
            self.log_info(self.tr('Manfred Emblem Chain: {emblem} done, next is {following}').format(
                emblem=self.tr(EMBLEMS[emblem]), following=self.tr(EMBLEMS[following])))
            self._chain_until, self._chain_arrived = time.time() + 120, 0
        else:
            self.config['Manfred Emblem Chain'], self.config['_chain_done'] = False, []
            self.log_info(self.tr('Manfred Emblem Chain: all six emblems done'), notify=True)
        return False

    def _stop_chain(self, reason):
        message = self.tr('Hard then Duel stopped: {reason}. Open the challenge page to continue.') if self._row_name else \
            self.tr('Manfred Emblem Chain stopped: {reason}. Open his challenge page to continue.')
        self._row_name, self._chain_until, self._chain_losses = '', 0, 0
        self.log_warning(message.format(reason=reason), notify=True)

    def _chain_return(self):
        """连打时，打完回到大世界后重新打开对手的挑战详情。返回是否做了操作。"""
        if not self._chain_until:
            return False
        if not self.config.get(ROW if self._row_name else 'Manfred Emblem Chain'):     # 玩家中途关掉了
            self._row_name, self._chain_until = '', 0
            return False
        if time.time() > self._chain_until or self._chain_arrived and time.time() - self._chain_arrived > ARRIVE:
            self._stop_chain(self.tr('could not find him again'))
            return False
        if button := self._has((.6, .3, .95, .75), '挑战'):
            # 旁边站着别人时，他的名字会排在「挑战」上面，先滚到「挑战」再按
            above = [box for box in self.ocr(.68, .3, .95, .75, match=re.compile(r'[一-龥]{2}|[A-Za-z]{3}')) if box.y < button.y - 10]
            if above and self.in_team_and_world():
                self.scroll(round(.5 * self.width), round(.5 * self.height), -1)
                self.sleep(.5)
            self.send_key('f', after_sleep=1.5)
            self._chain_arrived = 0         # 正在和他说话，不算没找到
        elif self.in_team_and_world():
            self._chain_arrived = self._chain_arrived or time.time()
            return False
        elif self.ocr(.3, .72, .7, .88, match=re.compile('.')) and not self._has((0, .72, .1, .82), '.'):
            self.send_key('f', after_sleep=.8)          # 对话中（加载页的文字在左边，不会误按）
        else:
            return False
        return True
