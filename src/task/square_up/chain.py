"""Two chains: Manfred Emblem Chain (beat him with each emblem for the six Fate Challenges) and Hard then Duel."""
import re
import time
from difflib import SequenceMatcher

from src.task.square_up.emblems import DEFAULT, EMBLEMS

BOSS = '曼弗雷德', 'Manfred'
CHAIN = (DEFAULT, '灵药徽记', '热焰徽记', '不夜徽记', '聚响徽记', '共舞徽记')
ROW = 'Hard then Duel'      # Setting name
ARRIVE = 20                 # Seconds to wait in place for the prompt after returning to the world; the character is never moved
MAX_PRESSES = 20            # Stop pressing F if this many did not open the opponent's page
MAX_LOSSES = 6              # Stop after this many losses in a row


def _plain(name):
    return re.sub(r'\W', '', name).lower()


def _same(one, other):
    """Whether two names are the same opponent. Long names may be cut off, or have a letter or two misread."""
    one, other = sorted((_plain(one), _plain(other)), key=len)
    if len(one) < 2:
        return one == other
    return other.startswith(one) or SequenceMatcher(None, one, other).ratio() >= .9


class ChainMixin:
    def _reset_chain(self):
        self._chain_until = 0       # Deadline for reopening the opponent's page
        self._chain_arrived = 0     # When we got back to the world
        self._chain_losses = 0
        self._row_name = self._opponent = ''    # Opponent to duel after winning on Hard, and the one in front of us
        self._returning = False     # The chain reopened this page by itself
        self._chain_presses = 0     # How often F was pressed to get there

    def _row_next(self):
        """Hard then Duel: the next difficulty for this opponent, or an empty string if both are won."""
        tabs = self._all_tabs()
        if not tabs:
            return '困难'                     # Ranked opponents have no difficulty and are started directly
        for difficulty in ('困难', '对决'):
            if difficulty == '困难' and self._returning:
                continue                    # Just won, even if its check is not recognised
            if difficulty == '对决' and any(_same(self._opponent, won) for won in self.config.get('_duels_won') or []):
                continue                    # Keep our own record too, so that a won Duel is never wagered on again
            if difficulty in tabs and not tabs[difficulty][2]:
                if difficulty == '对决' and self._forget_duel():
                    self.log_warning(self.tr('The last Duel against {name} was lost or interrupted. Open the challenge page '
                                             'again to wager once more.').format(name=self._opponent), notify=True)
                    return ''
                return difficulty
        self.log_info(self.tr('{name} is already beaten on Hard and in a Duel').format(name=self._opponent))
        return ''

    def _remember_duel(self):
        """Note a Duel before starting it, so that a lost or interrupted one is not wagered on again without asking, even
        after a restart. Removed by a win."""
        if self._opponent:
            self.config['_duels_open'] = sorted({*(self.config.get('_duels_open') or []), _plain(self._opponent)})

    def _forget_duel(self):
        """Remove the note about this opponent. Returns whether there was one."""
        noted = self.config.get('_duels_open') or []
        others = [name for name in noted if not _same(self._opponent, name)]
        if len(others) == len(noted):
            return False
        self.config['_duels_open'] = others
        return True

    def _row_result(self, won, started):
        """Result of a Hard then Duel match. Returns whether to click Challenge Again. A Duel costs Old Bottle Caps, so it
        is never replayed."""
        name, self._row_name = self._opponent, self._opponent
        if won and started == '困难':
            self._chain_losses = 0
            self._chain_until, self._chain_arrived, self._chain_presses = time.time() + 120, 0, 0
        elif won:
            self._row_name = ''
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
        """The next emblem to win with; empty if the chain is off or finished."""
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
        """Called when the challenge page opens; backs out if the chain opened someone else. Returns whether to go on."""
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
        if not name and (self._chain_next() or self.config.get(ROW)):       # Could be anyone, even someone already beaten
            self._stop_chain(self.tr("could not read the opponent's name"))
            return False
        if self._chain_until and not self._facing_boss:
            self._stop_chain(self.tr('found {name} instead of Manfred').format(name=name))
            self.send_key('esc', after_sleep=1)
            return False
        self._chain_until = 0
        return True

    def _chain_result(self, won, started):
        """Called on the results screen; started is the difficulty this task started with. Returns whether to replay after
        a loss."""
        if won and started == '对决':
            self._forget_duel()
        if won and started == '对决' and self._opponent:       # Hard then Duel skips them later on
            self.config['_duels_won'] = sorted({*(self.config.get('_duels_won') or []), _plain(self._opponent)})
        emblem = self._chain_next()
        if not emblem or not self._facing_boss:
            return self._row_result(won, started) if self.config.get(ROW) and started in ('困难', '对决') else False
        if not started:                     # The emblem worn may not be the right one, so it does not count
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
            self._chain_until, self._chain_arrived, self._chain_presses = time.time() + 120, 0, 0
        else:
            self.config['Manfred Emblem Chain'], self.config['_chain_done'] = False, []
            self.log_info(self.tr('Manfred Emblem Chain: all six emblems done'), notify=True)
        return False

    def _stop_chain(self, reason):
        message = self.tr('Hard then Duel stopped: {reason}. Open the challenge page to continue.') if self._row_name or not self._chain_next() else \
            self.tr('Manfred Emblem Chain stopped: {reason}. Open his challenge page to continue.')
        self._row_name, self._chain_until, self._chain_losses = '', 0, 0
        self.log_warning(message.format(reason=reason), notify=True)

    def _chain_return(self):
        """Reopen the opponent's challenge page once back in the world. Returns whether anything was done."""
        if not self._chain_until:
            return False
        if not self.config.get(ROW if self._row_name else 'Manfred Emblem Chain'):     # Turned off by the player meanwhile
            self._row_name, self._chain_until = '', 0
            return False
        if time.time() > self._chain_until or self._chain_arrived and time.time() - self._chain_arrived > ARRIVE:
            self._stop_chain(self.tr('could not find him again'))
            return False
        world = self.in_team_and_world()
        if not world and not self._chain_presses:       # Still loading, or some page the player opened
            return False
        if self._chain_presses >= MAX_PRESSES:
            self._stop_chain(self.tr('could not find him again'))
            return False
        if button := self._has((.6, .3, .95, .75), '挑战'):
            # People standing nearby are listed above the challenge prompt, so scroll down to it first
            above = [box for box in self.ocr(.68, .3, .95, .75, match=re.compile(r'[一-龥]{2}|[A-Za-z]{3}'))
                     if box.y < button.y - 10 and abs(box.x - button.x) < .03 * self.width]
            for _ in above if world else ():
                self.scroll(round(.5 * self.width), round(.5 * self.height), -1)
                self.sleep(.5)
            self._chain_presses += 1
            self.send_key('f', after_sleep=1.5)
            self._chain_arrived = 0         # Talking to the opponent now, so not lost
        elif world:
            self._chain_arrived = self._chain_arrived or time.time()
            return False
        elif self.ocr(.3, .72, .7, .88, match=re.compile('.')) and not self._has((0, .72, .1, .82), '.'):
            # In a dialogue (text on the loading screen is further left, so it is not mistaken for one)
            self._chain_presses += 1
            self.send_key('f', after_sleep=.8)
        else:
            return False
        return True
