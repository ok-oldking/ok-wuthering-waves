"""挑战详情页上的准备工作：选难度、自动配装。需要混入 ok-ww 的任务类使用。"""
import re
import time
from collections import Counter

import cv2

from src.task.square_up.chain import ROW
from src.task.square_up.emblems import EMBLEMS
from src.task.square_up.loadout import full_name, recommend, with_tier
from src.task.square_up.texts import both

DETAILS = (0, .02, .2, .1)
TABS = {'简单': 'Easy', '困难': 'Hard', '对决': 'Duel'}       # 画面上的难度按钮，中文和英文客户端
MANUAL = 'Manual Start'
# 设置里的选项 -> 画面上的难度。「对决」输了会扣旧瓶盖，只在困难对决连打里打
DIFFICULTIES = {'Easy': '简单', 'Hard': '困难'}
COLUMNS = (.0797, .1477, .2156, .2844)
MAIN_BUTTON = (.55, .75, .92, .92)
DONE = MAIN_BUTTON, '完成调整'
PICKING = (.1, .08, .3, .15), '选择残象徽记'
DICE_TAB, CURIO_TAB, EMBLEM = (.115, .14), (.25, .14), (.93, .42)
TAB_CORNER = {DICE_TAB: .06, CURIO_TAB: .3}      # 标签页上没有图案的位置，选中时是白色


class SetupError(RuntimeError):
    pass


class SetupMixin:
    def _shot(self):
        frame = self.next_frame()
        if frame is None:
            raise SetupError(self.tr('Could not capture the game'))
        return frame

    def _tap(self, region, pattern, seconds=6, after=.5):
        """等文字出现再点它。"""
        button = self.wait_until(lambda: self.next_frame() is not None and self._has(region, pattern), time_out=seconds)
        if not button:
            raise SetupError(self.tr('Could not find {text}').format(text=pattern))
        self.click(button, after_sleep=after)
        return button

    def _go(self, click, region, pattern, after=.6):
        """点击换页：没翻过去就再点。click 为坐标，或 (区域, 文字)。"""
        for _ in range(4):
            if isinstance(click[0], tuple):
                self._tap(*click, after=.3)
            else:
                self.click(*click, after_sleep=.3)
            if self.wait_until(lambda: self.next_frame() is not None and self._has(region, pattern), time_out=4):
                self.sleep(after)
                return
        raise SetupError(self.tr('{text} did not appear').format(text=pattern))

    # ---- 选难度 ----
    def _tabs(self):
        """难度按钮 -> (点击位置 x, 是否选中)。有的对手没有「困难」，按钮位置会变，所以按文字定位。"""
        frame = self._shot()
        h, w = frame.shape[:2]
        tabs = {}
        for box in self.ocr(.28, .66, .75, .71):
            name = next((d for d, english in TABS.items() if d in box.name or english in box.name), None)
            if not name:
                continue
            right = (box.x + box.width) / w
            x = right - .077                # 按钮左侧没有字的地方，选中时是红色
            b, g, r = frame[round(.682 * h):round(.69 * h), round((x - .003) * w):round((x + .003) * w), :3
                            ].reshape(-1, 3).mean(axis=0)
            tabs[name] = right - .02, bool(r > 130 and r - max(b, g) > 60)
        return tabs

    def _has_tab_bar(self):
        """页面上有没有难度按钮（红色或米白色的长条）。只看颜色，不受文字识别失败影响。"""
        frame = self._shot()
        h, w = frame.shape[:2]
        b, g, r = frame[round(.678 * h):round(.694 * h), round(.3 * w):round(.7 * w), :3].reshape(-1, 3).T.astype(int)
        return ((r > 200) & (g > 200) & (b > 190) | (r > 150) & (g < 90) & (b < 110)).mean() > .3

    def _select_difficulty(self, difficulty):
        """选中指定难度；排位对手没有难度可选，返回是不是排位。"""
        self.sleep(.5)
        if not any(self._has_tab_bar() for _ in range(3)) and not self._tabs():
            return True
        for _ in range(5):
            tabs = self._tabs()
            if [name for name, (_, on) in tabs.items() if on] == [difficulty]:
                return False
            if difficulty in tabs:
                self.click(tabs[difficulty][0], .686, after_sleep=.7)
            else:
                self.sleep(.3)
        raise SetupError(self.tr(
            'Could not select {difficulty}; this opponent may not have it or it is still locked').format(
            difficulty=difficulty))

    def _beaten(self, difficulty):
        """难度按钮右端有没有绿色的勾；选中后底是红的，勾会偏黄，但绿色始终明显比蓝色高。"""
        frame, tab = self._shot(), self._tabs().get(difficulty)
        if not tab:
            return False
        h, w = frame.shape[:2]
        end = frame[round(.676 * h):round(.696 * h), round((tab[0] + .045) * w):round((tab[0] + .08) * w), :3]
        b, g, r = end.reshape(-1, 3).astype(int).T
        return bool(((g > b + 35) & (g > .6 * r)).mean() > .15)

    def _read_effect(self):
        """点开当前难度的特殊效果说明，读出原文；没有特殊效果则返回空。"""
        if not self._has((.66, .06, .8, .115), '.'):        # 图标下面有效果的名字
            return ''
        for _ in range(3):
            self.click(.731, .04, after_sleep=.8)
            if self.wait_until(self._effect_shown, time_out=2):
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
        return self._shot() is not None and self._has((.36, .02, .64, .1), '特殊效果') and self._has((.4, .88, .6, .96), '继续')

    def _effect_text(self):
        lines = sorted(self.ocr(.1, .69, .9, .86), key=lambda box: (round(box.y / self.height / .03), box.x))
        return ' '.join(box.name for box in lines)

    def _set_wager(self):
        """对决的押注：按设置选最低或最高，核对过数字才返回。对手没有旧瓶盖时不用押。"""
        most = self.config.get('Duel Wager') == 'Maximum'
        for _ in range(4):
            self._shot()
            limit = self._number((.64, .78, .68, .82) if most else (.325, .78, .345, .82))
            if limit is None and not self._has((.43, .74, .57, .79), r'\d'):
                return
            shown = self._has((.43, .74, .57, .79), r'\d+\D*$')
            if shown and limit is not None and int(re.findall(r'\d+', shown.name)[-1]) == limit:
                return
            self.click(*((.742, .801) if most else (.355, .801)), after_sleep=.8)
        raise SetupError(self.tr('Could not set the duel wager'))

    def _start_match(self, difficulty):
        """确认选中了指定难度才开始。"""
        ranked = self._select_difficulty(difficulty)
        if not ranked and difficulty == '对决':
            self._set_wager()
        for _ in range(3):
            self._tap((.4, .86, .6, .96), '^开始挑战$', after=1.5)
            self._shot()
            if self._has((.35, .43, .65, .52), '槽位|开始挑战'):        # 栏位没装满时的确认框
                self._tap((.58, .59, .77, .68), '^确定$', after=1)
            if self.wait_until(lambda: self._shot() is not None and not self._has(DETAILS, '挑战详情'), time_out=4):
                self._auto_started = '排位' if ranked else difficulty
                return
        raise SetupError(self.tr('The match did not start'))

    # ---- 配装 ----
    def _cells(self):
        """编辑页左侧的物品格：[(名字, x, y, 是否已装备)]，从左到右、从上到下。"""
        frame = self._shot()
        h, w = frame.shape[:2]
        cells = []
        for box in self.ocr(.03, .28, .34, .86):
            cx, name_y = box.center()[0] / w, box.center()[1] / h
            column = min(COLUMNS, key=lambda c: abs(c - cx))
            row = name_y - .066             # 翻页后不一定对齐，直接用文字的位置推算
            # 方块上的点数会被认成“000”之类，新物品上还有“New”标签；物品名一定有汉字或更长的单词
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
        """物品格底边的颜色是不是紫色；name_y 为名字的高度，底边就在它上方。"""
        h, w = frame.shape[:2]
        strip = frame[round((name_y - .022) * h):round((name_y - .008) * h),
                      round((column - .02) * w):round((column + .02) * w), :3]
        if not strip.size:
            return False
        rows = strip.reshape(strip.shape[0], -1, 3).mean(axis=1)
        b, g, r = rows[rows.sum(axis=1).argmax()]
        return bool(b > r > g + 40)

    def _scroll_grid(self, direction, amount=4):
        # 后台滚轮会落到真实鼠标所在处；先按住列表再滚才有效。按在两列之间的空隙，避免点到物品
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
        """滚动一次，返回列表有没有动。只滚了半行时看不到新名字，所以比较画面。"""
        before = self._grid_view()
        self._scroll_grid(direction, amount)
        return bool((abs(self._grid_view() - before).max(axis=2) > 30).mean() > .03)

    def _scroll_to_top(self):
        still = 0
        for _ in range(12):
            still = 0 if self._scroll_moved(1, 20) else still + 1
            if still == 2:                  # 滚动偶尔会丢，连续两次没动才算到顶
                return

    def _unequip(self):
        """卸下这一页已装备的，返回这一页的物品格。点击偶尔会丢，卸完要核对。"""
        cells = self._cells()
        for _ in range(3):
            worn = [cell for cell in cells if cell[3]]
            for _, x, y, _ in worn:
                self.click(x + .0265, y - .056, after_sleep=.4)     # 右上角的“－”
            if not worn:
                break
            self.sleep(.2)
            cells = self._cells()
        return cells

    def _replace(self, choose):
        """卸下已装备的，换成 choose(全部名字) 选出的，返回 (全部名字, 实际装上的)。"""
        seen, pages, still, moved = Counter(), 0, 0, True
        for _ in range(24):                 # 逐页卸下并记录名字，直到翻不动；一次大约翻一行
            page = [full_name(c[0]) for c in self._unequip()]
            # 同名的挨在一起，取单页里最多的个数；按顺序拼接的话，漏认一个就会重复计数
            merged = seen | Counter(page)
            if not pages and len(page) < 14:    # 第一页就没满（一屏 16 个，留出漏认的余地）；滚到半行时也会不满，不能算到底
                seen = merged
                break
            still = 0 if moved or merged != seen else still + 1
            if still == 2:                  # 滚动偶尔会丢，连续两次没动才算到底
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
        """切到方块或收藏品页，确认真的切过去了再返回。"""
        def selected():
            frame = self._shot()
            h, w = frame.shape[:2]
            x, y = TAB_CORNER[tab], tab[1]
            return frame[round((y - .01) * h):round((y + .01) * h),
                              round((x - .004) * w):round((x + .004) * w), :3].mean() > 180
        for _ in range(4):
            if selected():
                self.sleep(.5)              # 等列表刷新
                return
            self.click(*tab, after_sleep=.8)
        if not selected():
            raise SetupError(self.tr('Could not switch the loadout tab'))

    def _fill(self, tab, choose):
        """换装；没装满就再来一次。返回 (全部名字, 实际装上的)。"""
        for attempt in range(2):
            self._open_tab(tab)
            if attempt:                     # 上一次可能停在列表底部
                self._scroll_to_top()
            names, worn = self._replace(choose)
            if sorted(worn) == sorted(choose(names)):
                break
        return names, worn

    def _wear(self, wanted):
        """装上当前这一页里需要的，返回实际装上的。"""
        start = [full_name(c[0]) for c in self._cells() if c[3]]
        worn, stuck = start, 0
        while stuck < 2:                    # 点击偶尔会丢，按实际装上的补齐；栏位没解锁时会一直装不上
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
        """徽记选择页：选指定的徽记，没解锁就用命运徽记；顺便读出等级。"""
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
        raise SetupError(self.tr('Could not find {text}').format(text=wanted))

    def _current_slot(self):
        """方案列表里「当前使用」那一套的编号，认不出则返回空。"""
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
        """进入自己建的方案的编辑页；没有就新建，绝不改玩家自己的方案。新建时返回玩家原来那套的编号。"""
        self._go((.085, .64), MAIN_BUTTON, '编辑', after=1)      # 等方案列表滑动停下
        current = self._current_slot()
        if not current:
            raise SetupError(self.tr('Could not read which preset is in use'))
        # 编号和方块都对得上才是我们建的；只比方块的话，可能和玩家自己的方案一模一样
        last, slot = self.config.get('_auto_build'), self.config.get('_auto_slot')
        if last and slot == current:
            self._go((MAIN_BUTTON, '编辑'), *DONE, after=1)
            if sorted(full_name(c[0]) for c in self._cells() if c[3]) == sorted(last):
                self._go(EMBLEM, *PICKING)
                return ''
            self.send_key('esc', after_sleep=1.8)       # 当前用的不是我们建的那套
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
        """保存并启用编辑好的方案，返回它的编号。previous 为玩家原来那套的编号，启用后必须不同。"""
        self._go((MAIN_BUTTON, '完成调整'), MAIN_BUTTON, '编辑', after=1)
        for _ in range(4):                  # 启用之后「使用方案」会消失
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
        dice, worn = self._fill(DICE_TAB, lambda names: recommend(names, effect=effect, emblem=emblem)['方块'])
        wanted, equipped = recommend(dice, effect=effect, emblem=emblem)['方块'], sorted(worn)
        if equipped != sorted(wanted) or len(equipped) != 6:
            raise SetupError(self.tr('Wrong dice equipped: wanted {wanted}, got {equipped}').format(
                wanted=wanted, equipped=equipped))
        # 收藏品栏位和徽记等级一起解锁；多点会把先装上的换掉
        curios, chosen = self._fill(
            CURIO_TAB, lambda names: recommend((), names, effect=effect, emblem=emblem, slots=level)['收藏品'])
        self.config['_auto_slot'] = self._use_build(previous)
        self.config['_auto_emblem'], self.config['Emblem Level'] = [wished, emblem], level
        self.config['_auto_build'], self.config['_owned_dice'] = equipped, sorted(dice)
        self.config['_auto_curios'], self.config['_owned_curios'] = sorted(chosen), sorted(curios)
        self.log_info(self.tr('Equipped {emblem} level {level}, dice {dice}, curios {curios}').format(
            emblem=self.tr(EMBLEMS[emblem]), level=level, dice=wanted, curios=chosen))

    def _needs_equip(self, effect):
        """上次配的仍是最优、也没有新装备时，就不用再进编辑页。"""
        last, owned = self.config.get('_auto_build'), self.config.get('_owned_dice')
        if not last or not owned:
            return True
        # “已解锁新装备”或“有空槽位”；困难赢了接着打对决时先不管，重扫一遍要一分多钟，留到下一个对手
        if not self._returning and self._has((.17, .61, .33, .67), '.'):
            return True
        wished, emblem = self.config.get('_auto_emblem') or ('', '')
        if wished != self._wanted_emblem():
            return True
        worn, curios = self.config.get('_auto_curios') or [], self.config.get('_owned_curios') or []
        best = recommend(owned, curios, effect=effect, emblem=emblem, slots=len(worn))
        return sorted(best['方块']) != sorted(last) or sorted(best['收藏品']) != sorted(worn)

    def _back_to_details(self):
        for _ in range(5):
            self.next_frame()
            if self._has(DETAILS, '挑战详情'):
                return
            self.send_key('esc', after_sleep=1.8)
        raise SetupError(self.tr('Could not return to the challenge page'))

    def _prepare(self):
        """在挑战详情页调用；每次打开只处理一次。返回是否做了操作。"""
        now = time.time()
        if self._prepared:                  # 打过一局或回过大世界才算重新打开；中途去调装备不算
            return False
        if now - self._details_seen > 3:
            self._details_since = now
        self._details_seen = now
        if now - self._details_since < 1.2 or not self._has((.02, .6, .18, .68), '装备调整'):
            return False
        self._prepared = True
        difficulty = DIFFICULTIES.get(self.config.get('Difficulty'))        # 手动开始则为空
        ranked = False
        name = self.wait_until(lambda: self.next_frame() is not None and self._opponent_name(), time_out=2) or ''
        if not self._chain_check_opponent(name):
            return True
        try:
            chained = self._facing_boss and self._chain_next()
            if self.config.get(ROW) and not chained:
                difficulty = self._row_next()
            if difficulty or chained:       # 不同难度的对手不一样，先选好再看特殊效果
                ranked = self._select_difficulty(difficulty or '简单')
            elif self.config.get(ROW):
                return True
            if self.config.get('Auto Loadout') or chained:
                effect = self._read_effect()
                if self._needs_equip(effect):
                    self._equip(effect)
                    self._back_to_details()
            if difficulty or chained:
                self._start_match(difficulty or '简单')
        except SetupError as error:
            self.screenshot('square_up_setup')
            self.log_warning(self.tr('{problem}. Please finish the setup and start the match yourself.').format(
                problem=error), notify=True)
        return True

    def _opponent_name(self):
        boxes = [b for b in self.ocr(.63, .455, .855, .505) if b.center()[1] < .5 * self.height]       # 下面是装饰
        return ' '.join(b.name for b in sorted(boxes, key=lambda b: b.x))
