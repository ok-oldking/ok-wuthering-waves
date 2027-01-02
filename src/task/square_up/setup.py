"""Preparation on the challenge page: difficulty and loadout. To be mixed into an ok-ww task class."""
import re
import time
from collections import Counter

import cv2

from src.task.square_up.chain import ROW, _plain
from src.task.square_up.emblems import EMBLEMS
from src.task.square_up.loadout import english_name, full_name, recommend, with_tier
from src.task.square_up.texts import both, label

DETAILS = (0, .02, .2, .1)
TABS = {'简单': 'Easy', '困难': 'Hard', '对决': 'Duel'}       # Difficulty tabs on screen, in the Chinese and English clients
MANUAL = 'Manual Start'
# Option in the settings -> difficulty on screen
DIFFICULTIES = {'Easy': '简单', 'Hard': '困难', 'Duel': '对决'}
COLUMNS = (.0797, .1477, .2156, .2844)
MAIN_BUTTON = (.55, .75, .92, .92)
DONE = MAIN_BUTTON, '完成调整'
PICKING = (.1, .08, .3, .15), '选择残象徽记'
DICE_TAB, CURIO_TAB, EMBLEM = (.115, .14), (.25, .14), (.93, .42)
TAB_CORNER = {DICE_TAB: .06, CURIO_TAB: .3}      # A spot on each tab without artwork; white when selected


class SetupError(RuntimeError):
    pass


class SetupMixin:
    def _shot(self):
        frame = self.next_frame()
        if frame is None:
            raise SetupError(self.tr('Could not capture the game'))
        return frame

    def _tap(self, region, pattern, seconds=6, after=.5):
        """Wait for a text to appear, then click it."""
        button = self.wait_until(lambda: self.next_frame() is not None and self._has(region, pattern), time_out=seconds)
        if not button:
            raise SetupError(self.tr('Could not find {text}').format(text=label(pattern)))
        self.click(button, after_sleep=after)
        return button

    def _go(self, click, region, pattern, after=.6):
        """Click to change the page, again if it did not change. click is a position, or (region, text)."""
        for _ in range(4):
            if isinstance(click[0], tuple):
                self._tap(*click, after=.3)
            else:
                self.click(*click, after_sleep=.3)
            if self.wait_until(lambda: self.next_frame() is not None and self._has(region, pattern), time_out=4):
                self.sleep(after)
                return
        raise SetupError(self.tr('{text} did not appear').format(text=label(pattern)))

    # ---- Difficulty ----
    def _tabs(self):
        """Difficulty -> (x to click, selected, already won). Some opponents have no Hard and their tabs are placed
        differently, so go by the text."""
        frame = self._shot()
        h, w = frame.shape[:2]
        tabs = {}
        for box in self.ocr(.28, .66, .75, .71):
            name = next((d for d, english in TABS.items() if d in box.name or english in box.name), None)
            if not name:
                continue
            right = (box.x + box.width) / w
            x = right - .077                # A spot left of the text; red when selected
            b, g, r = frame[round(.682 * h):round(.69 * h), round((x - .003) * w):round((x + .003) * w), :3
                            ].reshape(-1, 3).mean(axis=0)
            tabs[name] = right - .02, bool(r > 130 and r - max(b, g) > 60), self._has_check(frame, right)
        return tabs

    def _has_tab_bar(self):
        """Whether the page has difficulty tabs (a long red or off-white bar). Goes by colour, so misread text does not matter."""
        frame = self._shot()
        h, w = frame.shape[:2]
        b, g, r = frame[round(.678 * h):round(.694 * h), round(.3 * w):round(.7 * w), :3].reshape(-1, 3).T.astype(int)
        return ((r > 200) & (g > 200) & (b > 190) | (r > 150) & (g < 90) & (b < 110)).mean() > .3

    def _select_difficulty(self, difficulty):
        """Select a difficulty. Returns whether the opponent is ranked, as those have none."""
        self.sleep(.5)
        if not any(self._has_tab_bar() for _ in range(3)) and not self._tabs():
            return True
        for _ in range(5):
            tabs = self._tabs()
            if [name for name, (_, on, _) in tabs.items() if on] == [difficulty]:
                return False
            if difficulty in tabs:
                self.click(tabs[difficulty][0], .686, after_sleep=.7)
            else:
                self.sleep(.3)
        raise SetupError(self.tr(
            'Could not select {difficulty}; this opponent may not have it or it is still locked').format(
            difficulty=f'{difficulty} / {TABS[difficulty]}'))

    def _all_tabs(self):
        """All difficulty tabs, or an empty dict for a ranked opponent. A tab that was not read must never pass for one the
        opponent does not have, as a Duel would follow, so the tabs must be complete and read the same way twice."""
        if not any(self._has_tab_bar() for _ in range(3)) and not self._tabs():
            return {}
        last = None
        for _ in range(8):
            tabs = self._tabs()
            three = '对决' in tabs and tabs['对决'][0] > .62      # Duel ends at .68 with three tabs and at .60 with two
            if set(tabs) == ({'简单', '困难', '对决'} if three else {'简单', '对决'}):
                state = {name: tab[1:] for name, tab in tabs.items()}
                if last == state:
                    return tabs
                last = state
            self.sleep(.2)
            self._shot()
        raise SetupError(self.tr('Could not read the difficulty tabs'))

    @staticmethod
    def _has_check(frame, right):
        """Whether there is a green check to the right of a tab's text. It turns yellowish on a red selected tab, but green
        stays well above blue."""
        h, w = frame.shape[:2]
        end = frame[round(.676 * h):round(.696 * h), round((right + .025) * w):round((right + .06) * w), :3]
        b, g, r = end.reshape(-1, 3).astype(int).T
        return bool(((g > b + 35) & (g > .6 * r)).mean() > .15)

    def _read_effect(self):
        """Open the special effect of the selected difficulty and return its text, or an empty string if there is none."""
        # The effect's name is shown below its icon
        if not any(self._shot() is not None and self._has((.66, .06, .8, .115), '.') for _ in range(3)):
            return ''
        for _ in range(3):
            self.click(.731, .04, after_sleep=.8)
            if self.wait_until(lambda: self._shot() is not None and self._effect_shown(), time_out=2):
                break
        else:
            raise SetupError(self.tr("Could not read the opponent's special effect"))
        self.sleep(.6)
        self.next_frame()
        effect = self._effect_text()
        for _ in range(3):
            self.click(.5, .95, after_sleep=1)
            self.next_frame()
            if self._has(DETAILS, '挑战详情'):
                return effect
        raise SetupError(self.tr('Could not return to the challenge page'))

    def _effect_shown(self):
        return self._has((.36, .02, .64, .1), '特殊效果') and self._has((.4, .88, .6, .96), '继续')

    def _effect_text(self):
        lines = sorted(self.ocr(.1, .69, .9, .86), key=lambda box: (round(box.y / self.height / .03), box.x))
        return ' '.join(box.name for box in lines)

    def _set_wager(self):
        """Set the Duel wager to the lowest or highest amount and check it. There is nothing to wager once all rewards of a
        beaten opponent are obtained, or if a side has no Old Bottle Caps left. If the amounts are just unreadable, the
        Duel must not start."""
        most, empty = self.config.get('Duel Wager') == 'Maximum', 0
        for _ in range(10):
            self._shot()
            limit = self._number((.64, .78, .68, .82) if most else (.325, .78, .345, .82))
            shown = self._has((.43, .74, .57, .79), r'\d+\D*$')
            if limit is None and not shown:         # The wager may still be about to appear
                if any(self._number(region) == 0 for region in ((.89, .775, .95, .825), (.08, .775, .15, .825))):
                    return
                empty += 1
                if empty >= 5 and self._tabs().get('对决', (0, False, False))[2]:      # Beaten, and really no wager
                    return
                self.sleep(.3)
                continue
            empty = 0
            if shown and limit is not None and int(re.findall(r'\d+', shown.name)[-1]) == limit:
                return
            self.click(*((.742, .801) if most else (.355, .801)), after_sleep=.8)
        raise SetupError(self.tr('Could not set the duel wager'))

    def _start_match(self, difficulty):
        """Start only after the chosen difficulty is selected."""
        ranked = self._select_difficulty(difficulty)
        duel = not ranked and difficulty == '对决'
        if duel:
            self._set_wager()
            self._remember_duel()
        for _ in range(3):
            self._tap((.4, .86, .6, .96), '^开始挑战$', after=1.5)
            self._shot()
            if self._has((.35, .43, .65, .52), '槽位|开始挑战'):        # Confirmation shown when a slot is empty
                self._tap((.58, .59, .77, .68), '^确定$', after=1)
            if self.wait_until(lambda: self._shot() is not None and not self._has(DETAILS, '挑战详情'), time_out=4):
                self._auto_started, self._started_at = 'ranked' if ranked else difficulty, time.time()
                return
        if duel:
            self._forget_duel()             # Still on the challenge page, so nothing was wagered
        raise SetupError(self.tr('The match did not start'))

    # ---- Loadout ----
    def _cells(self):
        """Items on the left of the edit page: [(name, x, y, equipped)], from left to right and top to bottom."""
        frame = self._shot()
        h, w = frame.shape[:2]
        cells = []
        for box in self.ocr(.03, .28, .34, .86):
            cx, name_y = box.center()[0] / w, box.center()[1] / h
            column = min(COLUMNS, key=lambda c: abs(c - cx))
            row = name_y - .066             # Rows may not line up after scrolling, so derive the position from the text
            # Pips may be read as "000" and new items have a "New" tag; real names have Chinese characters or a longer word
            if (len(box.name) < 3 or not re.search('[一-龥]{2}|[A-Za-z]{4}', box.name)
                    or abs(column - cx) > .03 or not .24 < row < .785):
                continue
            edge = frame[round((row - .02) * h):round((row + .02) * h),
                              round((column - .036) * w):round((column - .026) * w), :3].reshape(-1, 3).astype(int)
            b, g, r = edge.T
            yellow = ((r > 190) & (g > 180) & (b < 190) & (r - b > 40)).mean()
            name = with_tier(full_name(box.name), self._is_special(frame, column, name_y))
            cells.append((name, column, row, bool(yellow > .05)))
        return sorted(cells, key=lambda c: (round(c[2] / .15), c[1]))

    @staticmethod
    def _is_special(frame, column, name_y):
        """Whether the strip below an item is purple; name_y is the height of its name, just below the strip."""
        h, w = frame.shape[:2]
        strip = frame[round((name_y - .022) * h):round((name_y - .008) * h),
                      round((column - .02) * w):round((column + .02) * w), :3]
        if not strip.size:
            return False
        rows = strip.reshape(strip.shape[0], -1, 3).mean(axis=1)
        b, g, r = rows[rows.sum(axis=1).argmax()]
        return bool(b > r > g + 40)

    def _scroll_grid(self, direction, amount=4):
        # Background scrolling goes to the real cursor unless the list is held down first. Press between two columns, not on
        # an item
        x, y, interaction = round(.1135 * self.width), round(.5 * self.height), self.executor.interaction
        for _ in range(2):
            interaction.move(x, y)
            self.sleep(.15)
            try:
                interaction.mouse_down(x, y)
                self.sleep(.2)
                self.scroll(x, y, direction * amount)
                self.sleep(.25)
            finally:
                interaction.mouse_up()
            self.sleep(.3)

    def _grid_view(self):
        frame = self._shot()
        h, w = frame.shape[:2]
        crop = frame[round(.24 * h):round(.86 * h), round(.04 * w):round(.32 * w), :3]
        return cv2.resize(crop, (140, 176), interpolation=cv2.INTER_AREA).astype(int)

    def _scroll_moved(self, direction, amount=4):
        """Scroll once and return whether the list moved. Compares the picture, as half a row brings up no new names."""
        before = self._grid_view()
        self._scroll_grid(direction, amount)
        return bool((abs(self._grid_view() - before).max(axis=2) > 30).mean() > .03)

    def _scroll_to_top(self):
        still = 0
        for _ in range(12):
            still = 0 if self._scroll_moved(1, 20) else still + 1
            if still == 2:                  # Scrolls are sometimes lost, so the top is only reached after two without movement
                return

    def _unequip(self):
        """Unequip everything on this page and return its cells. Clicks are sometimes lost, so check afterwards."""
        cells = self._cells()
        for _ in range(3):
            worn = [cell for cell in cells if cell[3]]
            for _, x, y, _ in worn:
                self.click(x + .0265, y - .056, after_sleep=.4)     # The minus sign in the top right corner
            if not worn:
                break
            self.sleep(.2)
            cells = self._cells()
        return cells

    def _replace(self, choose):
        """Unequip everything, then equip choose(all names). Returns (all names, names actually equipped)."""
        seen, pages, still, moved = Counter(), 0, 0, True
        for _ in range(24):                 # Unequip and collect names until the list stops moving; one scroll is about one row
            page = [full_name(c[0]) for c in self._unequip()]
            # Items with the same name are next to each other, so take the most seen on one page; joining pages would count
            # some twice after a misread
            merged = seen | Counter(page)
            # The first page is not full (16 fit, with some room for misreads). Pages scrolled by half a row are not full
            # either, so later ones do not count
            if not pages and len(page) < 14:
                seen = merged
                break
            still = 0 if moved or merged != seen else still + 1
            if still == 2:                  # Scrolls are sometimes lost, so the bottom is only reached after two without movement
                break
            seen = merged
            moved = self._scroll_moved(-1)
            pages += 1
        names = list(seen.elements())
        if pages:
            self._scroll_to_top()
        wanted, worn = choose(names), []
        self.sleep(.4)
        for _ in range(pages + 1):
            worn += self._wear(Counter(wanted) - Counter(worn))
            if len(worn) >= len(wanted):
                break
            self._scroll_grid(-1)
        return names, worn

    def _open_tab(self, tab):
        """Switch to the dice or curio tab, and return once it is really shown."""
        def selected():
            frame = self._shot()
            h, w = frame.shape[:2]
            x, y = TAB_CORNER[tab], tab[1]
            return frame[round((y - .01) * h):round((y + .01) * h),
                              round((x - .004) * w):round((x + .004) * w), :3].mean() > 180
        for _ in range(4):
            if selected():
                self.sleep(.5)              # Wait for the list to refresh
                return
            self.click(*tab, after_sleep=.8)
        if not selected():
            raise SetupError(self.tr('Could not switch the loadout tab'))

    def _fill(self, tab, choose):
        """Change the equipment, and try once more if something is missing. Returns (all names, names actually equipped)."""
        for attempt in range(2):
            self._open_tab(tab)
            if attempt:                     # The last try may have ended at the bottom of the list
                self._scroll_to_top()
            names, worn = self._replace(choose)
            if sorted(worn) == sorted(choose(names)):
                break
        return names, worn

    def _wear(self, wanted):
        """Equip what is wanted on the current page. Returns what was actually equipped."""
        start = [full_name(c[0]) for c in self._cells() if c[3]]
        worn, stuck = start, 0
        # Clicks are sometimes lost, so go by what is equipped; a locked slot can never be filled
        while stuck < 2:
            now = [full_name(c[0]) for c in self._cells() if c[3]]
            stuck = 0 if len(now) > len(worn) else stuck + 1
            worn = now
            missing = wanted - (Counter(worn) - Counter(start))
            clicked = False
            for name, x, y, equipped in self._cells():
                if not equipped and missing[full_name(name)] > 0:
                    missing[full_name(name)] -= 1
                    self.click(x, y, after_sleep=.45)
                    clicked = True
            if not clicked:
                break
            self.sleep(.3)
        return list((Counter(worn) - Counter(start)).elements())

    def _pick_emblem(self, wanted):
        """On the emblem page, choose the wanted emblem, or Emblem of Fate if it is locked. Also reads the level."""
        def shown():
            self.next_frame()
            text = ''.join(b.name for b in self.ocr(.68, .09, .9, .19))
            plain = text.replace(' ', '').lower()
            name = next((e for e, english in EMBLEMS.items() if e in text or english.replace(' ', '').lower() in plain), '')
            level = re.search(both(r'等级.?(\d)'), text)
            return name, int(next(filter(None, level.groups()))) if level else 1

        for key in 'd' * 8 + 'a' * 8:
            name, level = shown()
            if name == wanted or name == '命运徽记' and key == 'a':
                self._go(((.8, .84, .98, .92), '^下一步$'), (.5, .74, .92, .92), '完成调整|预设方案', after=1)
                return name, level
            self.send_key(key, after_sleep=.7)
        raise SetupError(self.tr('Could not find {text}').format(text=self.tr(EMBLEMS[wanted])))

    def _current_slot(self):
        """Number of the preset marked as active, or an empty string if unreadable."""
        for _ in range(4):
            frame = self._shot()
            if tag := self._has((.38, .08, .48, .95), '当前使用'):
                h, w = frame.shape[:2]
                top = tag.y / h
                crop = frame[round((top + .09) * h):round((top + .15) * h), round(.42 * w):round(.48 * w)]
                if crop.size:
                    crop = cv2.resize(crop, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
                    crop = cv2.copyMakeBorder(crop, 40, 40, 40, 40, cv2.BORDER_REPLICATE)
                    for box in self.ocr(frame=crop):
                        if number := re.search(r'\d\d', box.name):
                            return number.group()
            self.sleep(.4)
        return ''

    def _open_own_build(self):
        """Open our own preset for editing, creating one if needed; the player's presets are never changed. Returns the
        number of the player's preset if a new one is created."""
        self._go((.085, .64), MAIN_BUTTON, '编辑', after=1)      # Wait for the preset list to stop moving
        current = self._current_slot()
        if not current:
            raise SetupError(self.tr('Could not read which preset is in use'))
        # Ours only if both the number and the dice match; the player may have a preset with exactly the same dice
        last, slot = self.config.get('_auto_build'), self.config.get('_auto_slot')
        if last and slot == current:
            self._go((MAIN_BUTTON, '编辑'), *DONE, after=1)
            for _ in range(3):              # A single misread name must not make our own preset look like the player's
                if sorted(full_name(c[0]) for c in self._cells() if c[3]) == sorted(last):
                    self._go(EMBLEM, *PICKING)
                    return ''
                self.sleep(.3)
            self.send_key('esc', after_sleep=1.8)       # The active preset is not ours
        for _ in range(6):
            self.next_frame()
            if self._has((.1, .4, .45, .95), '空白方案'):
                break
            self.scroll(round(.25 * self.width), round(.6 * self.height), -3)
            self.sleep(.6)
        self._go(((.1, .4, .45, .95), '空白方案'), MAIN_BUTTON, '新建方案')
        self._go((MAIN_BUTTON, '新建方案'), *PICKING)
        return current

    def _use_build(self, previous):
        """Save and activate the edited preset, and return its number, which must differ from previous, the player's own."""
        self._go((MAIN_BUTTON, '完成调整'), MAIN_BUTTON, '编辑', after=1)
        for _ in range(4):                  # Use Build disappears once the preset is active
            self._shot()
            if not (use := self._has(MAIN_BUTTON, '使用方案')):
                break
            self.click(use, after_sleep=1.2)
        slot = self._current_slot()
        if not slot or slot == previous:
            raise SetupError(self.tr('The new preset was not activated'))
        return slot

    def _equip(self, effect):
        previous = self._open_own_build()
        wished = self._wanted_emblem()
        emblem, level = self._pick_emblem(wished)
        if emblem != wished and self._facing_boss and self._chain_next():
            raise SetupError(self.tr('{emblem} is locked, so the chain cannot continue').format(
                emblem=self.tr(EMBLEMS[wished])))
        dice, worn = self._fill(DICE_TAB, lambda names: recommend(names, effect=effect, emblem=emblem)['dice'])
        wanted, equipped = recommend(dice, effect=effect, emblem=emblem)['dice'], sorted(worn)
        if equipped != sorted(wanted) or len(equipped) != 6:
            raise SetupError(self.tr('Wrong dice equipped: wanted {wanted}, got {equipped}').format(
                wanted=self._item_names(wanted), equipped=self._item_names(equipped)))
        # Curio slots unlock together with the emblem level; extra clicks would replace what is equipped
        curios, chosen = self._fill(
            CURIO_TAB, lambda names: recommend((), names, effect=effect, emblem=emblem, slots=level)['curios'])
        self.config['_auto_slot'] = self._use_build(previous)
        self.config['_auto_emblem'], self.config['Emblem Level'] = [wished, emblem], level
        self.config['_auto_build'], self.config['_owned_dice'] = equipped, sorted(dice)
        self.config['_auto_curios'], self.config['_owned_curios'] = sorted(chosen), sorted(curios)
        self.log_info(self.tr('Equipped {emblem} level {level}, dice {dice}, curios {curios}').format(
            emblem=self.tr(EMBLEMS[emblem]), level=level, dice=self._item_names(wanted),
            curios=self._item_names(chosen)))

    def _item_names(self, names):
        """Names as shown by the player's game client."""
        return [english_name(name) for name in names] if getattr(self, 'game_lang', '') == 'en_US' else list(names)

    def _needs_equip(self, effect):
        """No need to open the edit page if the last loadout is still the best and nothing new was unlocked."""
        last, owned = self.config.get('_auto_build'), self.config.get('_owned_dice')
        if not last or not owned:
            return True
        # "New equipment unlocked" or "empty slot". Ignored when returning for the Duel, as scanning again takes over a
        # minute; done for the next opponent
        if not self._returning and self._has((.17, .61, .33, .67), '.'):
            return True
        wished, emblem = self.config.get('_auto_emblem') or ('', '')
        if wished != self._wanted_emblem():
            return True
        worn, curios = self.config.get('_auto_curios') or [], self.config.get('_owned_curios') or []
        best = recommend(owned, curios, effect=effect, emblem=emblem, slots=len(worn))
        return sorted(best['dice']) != sorted(last) or sorted(best['curios']) != sorted(worn)

    def _back_to_details(self):
        for _ in range(5):
            self.next_frame()
            if self._has(DETAILS, '挑战详情'):
                return
            self.send_key('esc', after_sleep=1.8)
        raise SetupError(self.tr('Could not return to the challenge page'))

    def _prepare(self):
        """Called on the challenge page; acts once each time it is opened. Returns whether anything was done."""
        now = time.time()
        # Only a match or a return to the world counts as reopening the page, not a visit to the loadout
        if self._prepared:
            return False
        if now - self._details_seen > 3:
            self._details_since = now
        self._details_seen = now
        if now - self._details_since < 1.2 or not self._has((.02, .6, .18, .68), '装备调整'):
            return False
        self._prepared, self._known_effect = True, ''
        difficulty = DIFFICULTIES.get(self.config.get('Difficulty'))        # Empty for Manual Start
        name = self.wait_until(lambda: self.next_frame() is not None and self._opponent_name(), time_out=2) or ''
        if not self._chain_check_opponent(name):
            return True
        try:
            chained = self._facing_boss and self._chain_next()
            if self.config.get(ROW) and not chained:
                difficulty = self._row_next()
            if difficulty == '对决':
                # Both direct and chained Duels must stop before changing the loadout or wager.
                if not _plain(name):
                    raise SetupError(self.tr("could not read the opponent's name"))
                if self._forget_duel():
                    self.log_warning(self.tr('The last Duel against {name} was lost or interrupted. Open the challenge page '
                                             'again to wager once more.').format(name=name), notify=True)
                    return True
            if difficulty or chained:       # Opponents differ by difficulty, so select it before reading the special effect
                self._select_difficulty(difficulty or '简单')
            elif self.config.get(ROW):
                return True
            if difficulty or chained or self.config.get('Auto Loadout'):
                try:
                    self._known_effect = self._read_effect()
                except SetupError:
                    if chained or self.config.get('Auto Loadout'):
                        raise
                    self._back_to_details()     # Not needed for the loadout, and it is shown again in the match
            if not chained and not self.config.get('Auto Loadout') and self.config.get('_auto_emblem'):
                self.config['_auto_emblem'] = []        # The player may switch presets now, so equip again next time
            if self.config.get('Auto Loadout') or chained:
                if self._needs_equip(self._known_effect):
                    self._equip(self._known_effect)
                    self._back_to_details()
            if difficulty == '对决' and not self.config.get(ROW) and self.config.get('Difficulty') != 'Duel':
                return True                     # The player changed their mind during the setup; a Duel costs caps
            if difficulty or chained:
                self._start_match(difficulty or '简单')
        except SetupError as error:
            self.screenshot('square_up_setup')
            self.log_warning(self.tr('{problem}. Please finish the setup and start the match yourself.').format(
                problem=error), notify=True)
        return True

    def _opponent_name(self):
        boxes = [b for b in self.ocr(.63, .455, .855, .505) if b.center()[1] < .5 * self.height]       # Decoration below the name
        return ' '.join(b.name for b in sorted(boxes, key=lambda b: b.x))
