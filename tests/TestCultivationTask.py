import unittest
from types import SimpleNamespace
from unittest.mock import Mock, PropertyMock, call, patch

from ok import Box
from src.task.BaseCombatTask import NotInCombatException
from src.task.CultivationTask import CultivationError, CultivationTask, MaterialGoal, MaterialRow
from src.task.DomainTask import DomainTask


class TestCultivationTask(unittest.TestCase):

    def setUp(self):
        self.task = CultivationTask.__new__(CultivationTask)
        self.task.tr = str
        self.task._app = None
        self.task.info = {}
        self.task.goals = []
        self.task.config = {'Ascension Materials': True, 'Skill Materials': True}
        self.task._combat_deadline = 0
        self.task._material_claims = 0
        self.task.has_material_rows = Mock(return_value=True)
        self.task.logger = Mock()
        for name in ('next_frame', 'sleep', 'click', 'send_key', 'log_info', 'log_warning',
                     'combat_once', 'reset_combat_state', 'send_key_up', 'walk_to_treasure',
                     'pick_f', 'restart_challenge', 'make_sure_in_world',
                     'open_cultivation', 'enter_challenge'):
            setattr(self.task, name, Mock())
        self.task.pick_echo = Mock(return_value=True)
        self.task.ocr = Mock(return_value=[])
        self.task.wait_until = Mock(side_effect=lambda condition, **kwargs: condition())

    def prepare_farm(self, goals, inventories, claims, remaining):
        self.task.goals = goals
        self.task.claim_reward = Mock(side_effect=claims)
        self.task.read_reward_inventory = Mock(side_effect=inventories)
        self.task.read_remaining_stamina = Mock(side_effect=remaining)

    def prepare_claim(self, stamina=121, results=True):
        self.task.get_stamina = Mock(return_value=(stamina, 600, stamina + 600))
        self.task.has_claim_stamina = Mock(return_value=True)
        self.task.confirm_single_claim = Mock()
        self.task.ocr.return_value = [SimpleNamespace(name='退出副本'),
                                      SimpleNamespace(name='重新挑战')] if results else []

    def prepare_dialog(self, text=None):
        self.task.ocr.return_value = [SimpleNamespace(name=text)] if text else []
        self.task.click_dialog_left_button = Mock()
        self.task.click_dialog_right_button = Mock()

    def test_farm_does_not_restart_after_actual_inventory_meets_goal(self):
        self.prepare_farm([MaterialGoal('材料', 5, 28, '共鸣者突破材料')],
                          [{'材料': 29}], [181], [121])

        self.task.farm(181)

        self.task.combat_once.assert_called_once_with(wait_combat_time=30, target=True)
        self.task.claim_reward.assert_called_once_with()
        self.task.restart_challenge.assert_not_called()
        self.assertEqual(0, self.task.goals[0].missing)
        self.assertEqual(60, self.task.info['used stamina'])
        self.assertEqual('Cultivation materials meet the target', self.task.info['Stop Reason'])

    def test_farm_restarts_once_then_stops_with_insufficient_stamina(self):
        self.prepare_farm([MaterialGoal('材料', 5, 28, '共鸣者突破材料')],
                          [{'材料': 8}, {'材料': 12}], [121, 61], [61, 1])

        self.task.farm(121)

        self.task.restart_challenge.assert_called_once_with()
        self.assertEqual(2, self.task.claim_reward.call_count)
        self.assertEqual(12, self.task.goals[0].owned)
        self.assertEqual(120, self.task.info['used stamina'])
        self.assertEqual('Waveplates below 60', self.task.info['Stop Reason'])

    def test_farm_continues_until_each_material_goal_is_complete(self):
        self.prepare_farm([MaterialGoal('材料甲', 27, 28, '共鸣者突破材料'),
                           MaterialGoal('材料乙', 5, 10, '共鸣者突破材料')],
                          [{'材料甲': 28, '材料乙': 8}, {'材料甲': 29, '材料乙': 10}],
                          [121, 61], [61, 1])

        self.task.farm(121)

        self.task.restart_challenge.assert_called_once_with()
        self.assertEqual(2, self.task.claim_reward.call_count)
        self.assertEqual([0, 0], [goal.missing for goal in self.task.goals])
        self.assertEqual('Cultivation materials meet the target', self.task.info['Stop Reason'])

    def test_farm_stops_before_challenge_when_weekly_claims_are_zero(self):
        self.task.goals = [MaterialGoal('突破甲', 5, 5, '共鸣者突破材料'),
                           MaterialGoal('技能乙', 1, 5, '技能升级材料', 0)]
        self.task.claim_reward = Mock()

        self.task.farm(121)

        self.task.enter_challenge.assert_not_called()
        self.task.claim_reward.assert_not_called()
        self.assertEqual('Skill Materials have 0 weekly claims left', self.task.info['Stop Reason'])

    def test_farm_decrements_weekly_and_ends_row_when_exhausted(self):
        self.prepare_farm([MaterialGoal('技能乙', 1, 5, '技能升级材料', 1)],
                          [{'技能乙': 2}], [121], [61])

        self.task.farm(121)

        self.task.restart_challenge.assert_not_called()
        self.assertEqual(0, self.task.goals[0].weekly_left)
        self.assertEqual('Skill Materials have 0 weekly claims left', self.task.info['Stop Reason'])

    def test_two_failed_fights_stop_without_claiming_reward(self):
        self.prepare_farm([MaterialGoal('材料', 5, 28, '共鸣者突破材料')],
                          [{'材料': 8}], [121], [61])
        self.task.combat_once.side_effect = [NotInCombatException('first fight failed'),
                                             NotInCombatException('retry fight failed')]
        self.task.read_goals = Mock(return_value=[MaterialGoal('材料', 5, 28, '共鸣者突破材料')])
        self.task.read_current_stamina = Mock(return_value=121)

        with self.assertRaisesRegex(CultivationError, 'Challenge failed 2 times in a row'):
            self.task.farm(121)

        self.assertEqual(2, self.task.combat_once.call_count)
        self.task.claim_reward.assert_not_called()
        self.assertEqual(0, self.task._combat_deadline)

    def test_combat_timeout_stops_through_sleep_check(self):
        started = 100
        deadline = started + self.task.COMBAT_TIMEOUT

        def combat_once(**kwargs):
            self.task.sleep_check()
            self.task.sleep_check()

        self.task.combat_once.side_effect = combat_once
        with patch('src.task.CultivationTask.time.monotonic',
                   side_effect=[started, deadline - 1, deadline]), \
                patch.object(DomainTask, 'sleep_check'):
            with self.assertRaisesRegex(CultivationError, 'Combat exceeded 600 seconds'):
                self.task.fight()

        self.assertEqual(0, self.task._combat_deadline)

    def test_update_goals_rejects_inventory_regression(self):
        self.task.goals = [MaterialGoal('材料甲', 5, 28), MaterialGoal('材料乙', 2, 10)]

        with self.assertRaisesRegex(CultivationError, 'Reward inventory is lower than before the claim'):
            self.task.update_goals({'材料甲': 4, '材料乙': 3})

        self.assertEqual([5, 2], [goal.owned for goal in self.task.goals])

    def test_update_goals_accepts_partial_inventory(self):
        self.task.goals = [MaterialGoal('材料甲', 5, 28, '共鸣者突破材料'),
                           MaterialGoal('材料乙', 2, 10, '共鸣者突破材料')]

        self.task.update_goals({'材料甲': 8})

        self.assertEqual([8, 2], [goal.owned for goal in self.task.goals])

    def test_update_goals_rejects_unknown_material(self):
        self.task.goals = [MaterialGoal('材料甲', 5, 28, '共鸣者突破材料')]

        with self.assertRaisesRegex(CultivationError, 'Unknown material in the reward inventory'):
            self.task.update_goals({'材料乙': 9})

    def test_update_goals_rejects_no_progress(self):
        self.task.goals = [MaterialGoal('材料甲', 5, 28), MaterialGoal('材料乙', 2, 10)]

        with self.assertRaisesRegex(CultivationError, 'Target materials did not increase after the claim'):
            self.task.update_goals({'材料甲': 5, '材料乙': 2})

    def test_claim_reward_confirms_single_claim_once(self):
        self.prepare_claim()
        self.task.has_claim_stamina = Mock(side_effect=[False, True, True])

        self.assertEqual(121, self.task.claim_reward())

        self.task.confirm_single_claim.assert_called_once_with()
        self.task.walk_to_treasure.assert_called_once_with()

    def test_claim_reward_stops_after_two_failed_relocations(self):
        self.prepare_claim()
        self.task.has_claim_stamina.return_value = False

        with self.assertRaisesRegex(CultivationError, 'Claim dialog did not open'):
            self.task.claim_reward()

        self.assertEqual([call(), call()], self.task.walk_to_treasure.call_args_list)
        self.task.confirm_single_claim.assert_not_called()

    def test_claim_reward_does_not_claim_when_insufficient(self):
        self.prepare_claim(stamina=59)

        with self.assertRaisesRegex(CultivationError, 'Waveplates below 60'):
            self.task.claim_reward()

        self.task.confirm_single_claim.assert_not_called()
        self.task.send_key.assert_called_once_with('esc', after_sleep=0.5)

    def test_claim_reward_does_not_retry_after_result_timeout(self):
        self.prepare_claim(results=False)

        with self.assertRaisesRegex(CultivationError, 'Claim result not confirmed'):
            self.task.claim_reward()

        self.task.confirm_single_claim.assert_called_once_with()
        self.task.walk_to_treasure.assert_not_called()

    def test_confirm_single_claim_picks_button_by_dialog(self):
        for text, left, right in ((None, 1, 0),
                                  ('领取奖励需消耗60点结晶波片，请确认是否领取?', 0, 1)):
            with self.subTest(text=text):
                self.prepare_dialog(text)

                self.task.confirm_single_claim()

                self.assertEqual(left, self.task.click_dialog_left_button.call_count)
                self.assertEqual(right, self.task.click_dialog_right_button.call_count)

    def test_confirm_single_claim_rejects_unexpected_cost_without_clicking(self):
        self.prepare_dialog('领取奖励需消耗40点结晶波片，请确认是否领取?')

        with self.assertRaisesRegex(CultivationError, 'Claim costs 40 Waveplates'):
            self.task.confirm_single_claim()

        self.task.click_dialog_left_button.assert_not_called()
        self.task.click_dialog_right_button.assert_not_called()

    def test_has_claim_stamina_accepts_text_when_feature_is_missing(self):
        self.task.in_team = Mock(return_value=(False, None))
        self.task.find_one = Mock(return_value=None)
        self.task.ocr.return_value = [
            SimpleNamespace(name='领取奖励需消耗60点结晶波片，请确认是否领取?')]

        self.assertIs(True, self.task.has_claim_stamina())

    def test_enter_challenge_rejects_missing_material_row(self):
        self.task.read_target_row = Mock(return_value=None)

        with self.assertRaisesRegex(CultivationError, 'Ascension Materials row is missing'):
            CultivationTask.enter_challenge(self.task, '共鸣者突破材料')

        self.task.click.assert_not_called()

    def prepare_weekly_entry(self, weekly=3):
        self.task.teleport_timeout = 100
        self.task.read_target_row = Mock(return_value=MaterialRow('技能升级材料', 0.32, [], weekly))
        self.task.find_one = Mock(return_value=None)
        self.task.wait_feature = Mock(return_value=True)
        self.task.click_team_challenge = Mock()
        self.task.wait_in_team_and_world = Mock()
        self.task.claim_reward = Mock()
        self.task.goals = [MaterialGoal('忆中沉金', 12, 26, '技能升级材料', 3)]
        del self.task.enter_challenge
        return Box(1700, 330, 60, 25, name='直接挑战')

    def test_shifted_weekly_row_opens_detail_then_team(self):
        button = self.prepare_weekly_entry()
        solo = Box(1520, 980, 60, 25, name='单人挑战')
        self.task.ocr.side_effect = [[button], [solo]]
        self.task.enter_challenge('技能升级材料')
        _, top, _, bottom = self.task.ocr.call_args_list[0].args
        self.assertLess(top, 0.32)
        self.assertLess(bottom, 0.5)
        self.assertEqual([call(button, after_sleep=1), call(solo, after_sleep=1)], self.task.click.call_args_list)
        self.task.click_team_challenge.assert_called_once()

    def test_detail_without_team_stops_after_one_solo_click(self):
        button = self.prepare_weekly_entry()
        solo = Box(1520, 980, 60, 25, name='单人挑战')
        self.task.ocr.side_effect = [[button], [solo]]
        self.task.wait_feature.return_value = None
        with self.assertRaises(CultivationError):
            self.task.farm(71)
        self.assertEqual([call(button, after_sleep=1), call(solo, after_sleep=1)], self.task.click.call_args_list)
        self.task.click_team_challenge.assert_not_called()
        self.task.claim_reward.assert_not_called()

    def test_direct_team_does_not_click_solo(self):
        button = self.prepare_weekly_entry()
        self.task.find_one.return_value = True
        self.task.ocr.return_value = [button]
        self.task.enter_challenge('技能升级材料')
        self.task.click.assert_called_once_with(button, after_sleep=1)
        self.task.click_team_challenge.assert_called_once()

    def test_early_access_notice_is_confirmed_once(self):
        # The game asks before opening an area ahead of the story (#1976).
        button = self.prepare_weekly_entry()
        text = Box(600, 500, 700, 30, name='目标区域限时提前开放，提前到达可能影响剧情体验，是否确认前往？')
        cancel = Box(600, 680, 60, 25, name='取消')
        confirm = Box(1230, 680, 60, 25, name='确认')
        self.task.find_one = Mock(side_effect=[None, True])
        self.task.ocr.side_effect = [[button], [], [text, cancel, confirm]]

        self.task.enter_challenge('技能升级材料')

        self.assertEqual([call(button, after_sleep=1), call(confirm, after_sleep=1)], self.task.click.call_args_list)
        self.task.click_team_challenge.assert_called_once()

    def test_other_confirm_dialog_is_not_clicked(self):
        button = self.prepare_weekly_entry()
        self.task.ocr.side_effect = [[button], [], [
            Box(600, 500, 700, 30, name='是否退出？'), Box(1230, 680, 60, 25, name='确认')]]
        with self.assertRaises(CultivationError):
            self.task.enter_challenge('技能升级材料')
        self.task.click.assert_called_once_with(button, after_sleep=1)

    def test_early_access_confirm_accepts_traditional_glyphs(self):
        text = Box(600, 500, 700, 30, name='目標區域限時提前開放，提前到達可能影響劇情體驗，是否確認前往？')
        cancel = Box(600, 680, 60, 25, name='取消')
        confirm = Box(1230, 680, 60, 25, name='確認')
        self.task.ocr.return_value = [text, cancel, confirm]
        self.assertIs(confirm, self.task.early_access_confirm())

    def test_early_access_then_dropped_solo_click_retries_and_succeeds(self):
        button = self.prepare_weekly_entry()
        text = Box(600, 500, 700, 30, name='目标区域限时提前开放，提前到达可能影响剧情体验，是否确认前往？')
        cancel = Box(600, 680, 60, 25, name='取消')
        confirm = Box(1230, 680, 60, 25, name='确认')
        solo = Box(1520, 980, 60, 25, name='单人挑战')
        state = {'stage': 'direct'}
        now = [0.0]

        def ocr(x1, y1, x2, y2):
            if x1 == 0.82:
                return [button]
            if x1 == 0.2 and state['stage'] == 'early_access':
                return [text, cancel, confirm]
            if x1 == 0.55 and state['stage'] == 'detail':
                return [solo]
            return []

        def click(target, after_sleep=0):
            now[0] += after_sleep
            if target is button:
                state['stage'] = 'early_access'
            elif target is confirm:
                state['stage'] = 'detail'
            elif target is solo:
                if sum(1 for c in self.task.click.call_args_list if c.args[0] is solo) >= 2:
                    state['stage'] = 'team'

        def sleep(seconds):
            now[0] += seconds

        def wait_until(condition, time_out=0, **kwargs):
            deadline = now[0] + time_out
            while now[0] <= deadline:
                result = condition()
                if result:
                    return result
                now[0] += 0.2
            return None

        self.task.ocr.side_effect = ocr
        self.task.click.side_effect = click
        self.task.sleep.side_effect = sleep
        self.task.wait_until.side_effect = wait_until
        self.task.find_one.side_effect = lambda name: True if (name == 'team_start_challenge' and state['stage'] == 'team') else None

        with patch('src.task.CultivationTask.time.monotonic', side_effect=lambda: now[0]):
            self.task.enter_challenge('技能升级材料')

        self.assertEqual(
            [call(button, after_sleep=1), call(confirm, after_sleep=1),
             call(solo, after_sleep=1), call(solo, after_sleep=1)],
            self.task.click.call_args_list,
        )
        self.task.sleep.assert_called_once_with(0.5)
        self.task.click_team_challenge.assert_called_once()

    def test_late_early_access_after_solo_confirmed_once_only(self):
        button = self.prepare_weekly_entry()
        text = Box(600, 500, 700, 30, name='目标区域限时提前开放，提前到达可能影响剧情体验，是否确认前往？')
        cancel = Box(600, 680, 60, 25, name='取消')
        confirm = Box(1230, 680, 60, 25, name='确认')
        solo = Box(1520, 980, 60, 25, name='单人挑战')
        for opens_team in (True, False):
            with self.subTest(opens_team=opens_team):
                self.task.click.reset_mock()
                self.task.click_team_challenge.reset_mock()
                state = {'stage': 'direct'}
                now = [0.0]

                def ocr(x1, y1, x2, y2):
                    if x1 == 0.82:
                        return [button]
                    if x1 == 0.2 and state['stage'] in ('early_access', 'late_early_access'):
                        return [text, cancel, confirm]
                    if x1 == 0.55 and state['stage'] in ('detail', 'late_early_access'):
                        return [solo]
                    return []

                def click(target, after_sleep=0):
                    now[0] += after_sleep
                    if target is button:
                        state['stage'] = 'early_access'
                    elif target is confirm and state['stage'] == 'early_access':
                        state['stage'] = 'detail'
                    elif target is solo:
                        state['stage'] = 'late_early_access'
                    elif target is confirm and state['stage'] == 'late_early_access' and opens_team:
                        state['stage'] = 'team'

                def sleep(seconds):
                    now[0] += seconds

                def wait_until(condition, time_out=0, **kwargs):
                    deadline = now[0] + time_out
                    while now[0] <= deadline:
                        result = condition()
                        if result:
                            return result
                        now[0] += 0.2
                    return None

                self.task.ocr.side_effect = ocr
                self.task.click.side_effect = click
                self.task.sleep.side_effect = sleep
                self.task.wait_until.side_effect = wait_until
                self.task.find_one.side_effect = (
                    lambda name: True if (name == 'team_start_challenge' and state['stage'] == 'team') else None
                )

                with patch('src.task.CultivationTask.time.monotonic', side_effect=lambda: now[0]):
                    if opens_team:
                        self.task.enter_challenge('技能升级材料')
                        self.task.click_team_challenge.assert_called_once()
                    else:
                        with self.assertRaises(CultivationError):
                            self.task.enter_challenge('技能升级材料')
                        self.task.click_team_challenge.assert_not_called()

                self.assertEqual(
                    [call(button, after_sleep=1), call(confirm, after_sleep=1),
                     call(solo, after_sleep=1), call(confirm, after_sleep=1)],
                    self.task.click.call_args_list,
                )

    def test_solo_retries_after_early_access_are_bounded(self):
        button = self.prepare_weekly_entry()
        text = Box(600, 500, 700, 30, name='目标区域限时提前开放，提前到达可能影响剧情体验，是否确认前往？')
        cancel = Box(600, 680, 60, 25, name='取消')
        confirm = Box(1230, 680, 60, 25, name='确认')
        solo = Box(1520, 980, 60, 25, name='单人挑战')
        state = {'stage': 'direct'}
        now = [0.0]

        def ocr(x1, y1, x2, y2):
            if x1 == 0.82:
                return [button]
            if x1 == 0.2 and state['stage'] == 'early_access':
                return [text, cancel, confirm]
            if x1 == 0.55 and state['stage'] == 'detail':
                return [solo]
            return []

        def click(target, after_sleep=0):
            now[0] += after_sleep
            if target is button:
                state['stage'] = 'early_access'
            elif target is confirm:
                state['stage'] = 'detail'

        def sleep(seconds):
            now[0] += seconds

        def wait_until(condition, time_out=0, **kwargs):
            deadline = now[0] + time_out
            while now[0] <= deadline:
                result = condition()
                if result:
                    return result
                now[0] += 0.2
            return None

        self.task.ocr.side_effect = ocr
        self.task.click.side_effect = click
        self.task.sleep.side_effect = sleep
        self.task.wait_until.side_effect = wait_until
        self.task.find_one.side_effect = lambda name: None

        with patch('src.task.CultivationTask.time.monotonic', side_effect=lambda: now[0]):
            with self.assertRaises(CultivationError):
                self.task.enter_challenge('技能升级材料')

        self.assertEqual(
            [call(button, after_sleep=1), call(confirm, after_sleep=1),
             call(solo, after_sleep=1), call(solo, after_sleep=1), call(solo, after_sleep=1)],
            self.task.click.call_args_list,
        )
        self.task.click_team_challenge.assert_not_called()

    def test_map_or_unknown_page_stops_before_combat_or_claim(self):
        button = self.prepare_weekly_entry()
        for labels in (['切换地图'], [], ['单人挑战', '单人挑战']):
            with self.subTest(labels=labels):
                self.task.click.reset_mock()
                self.task.ocr.side_effect = [[button], [Box(0, 0, 60, 25, name=text) for text in labels], []]
                with self.assertRaises(CultivationError):
                    self.task.farm(71)
                self.task.click.assert_called_once_with(button, after_sleep=1)
                self.task.click_team_challenge.assert_not_called()
                self.task.claim_reward.assert_not_called()
                self.task.combat_once.assert_not_called()

    def test_weekly_entry_rechecks_quota_and_requires_unique_row_button(self):
        button = self.prepare_weekly_entry()
        for quota, buttons in ((None, [button]), (0, [button]), (3, []), (3, [button, button])):
            self.task.read_target_row.return_value.weekly_left = quota
            self.task.ocr.return_value = buttons
            with self.assertRaises(CultivationError):
                self.task.enter_challenge('技能升级材料')
        self.task.click.assert_not_called()

    def test_read_goals_skips_disabled_material_row(self):
        self.task.config['Skill Materials'] = False
        rows = {'共鸣者突破材料': MaterialRow(
            '共鸣者突破材料', 0.32, [(Box(1460, 369, 56, 24), (3, 46))])}
        self.task.read_target_row = Mock(side_effect=lambda material_type: rows[material_type])
        self.task.read_item_detail = Mock(return_value=('甲', 3))

        goals = self.task.read_goals()

        self.assertEqual(['甲'], [goal.name for goal in goals])
        self.task.read_target_row.assert_called_with('共鸣者突破材料')

    def test_read_goals_stops_when_weekly_count_is_missing(self):
        rows = {
            '共鸣者突破材料': MaterialRow(
                '共鸣者突破材料', 0.32, [(Box(1460, 369, 56, 24), (3, 46))]),
            '技能升级材料': MaterialRow(
                '技能升级材料', 0.58, [(Box(1464, 669, 47, 21), (4, 26))], None),
        }
        self.task.read_target_row = Mock(side_effect=lambda material_type: rows[material_type])
        self.task.read_item_detail = Mock()

        with self.assertRaisesRegex(CultivationError, 'Weekly claims left for Skill Materials not recognized'):
            self.task.read_goals()

        self.task.read_item_detail.assert_not_called()

    def test_read_goals_skips_absent_skill_material_row_when_other_rows_visible(self):
        rows = {
            '共鸣者突破材料': MaterialRow(
                '共鸣者突破材料', 0.27, [(Box(1460, 310, 56, 24), (29, 46))]),
            '技能升级材料': None,
        }
        self.task.read_target_row = Mock(side_effect=lambda material_type: rows[material_type])
        self.task.ocr = Mock(return_value=[
            SimpleNamespace(name='共鸣者突破材料'),
            SimpleNamespace(name='武器与技能素材'),
        ])
        self.task.read_item_detail = Mock(return_value=('突破甲', 29))

        goals = self.task.read_goals()

        self.assertEqual([('突破甲', 29, 46)], [(g.name, g.owned, g.required) for g in goals])

    def test_read_goals_allows_missing_weekly_count_when_skill_materials_already_met(self):
        rows = {
            '共鸣者突破材料': MaterialRow(
                '共鸣者突破材料', 0.32, [(Box(1460, 369, 56, 24), (3, 46))]),
            '技能升级材料': MaterialRow(
                '技能升级材料', 0.58, [(Box(1464, 669, 47, 21), (26, 26))], None),
        }
        self.task.read_target_row = Mock(side_effect=lambda material_type: rows[material_type])
        self.task.read_item_detail = Mock(side_effect=lambda types: {
            '共鸣者突破材料': ('突破甲', 3),
            '技能升级材料': ('技能乙', 26),
        }[types[0]])

        goals = self.task.read_goals()

        self.assertEqual([('突破甲', 43), ('技能乙', 0)], [(g.name, g.missing) for g in goals])

    def prepare_reward(self, amounts=(5, 4)):
        self.task._executor = Mock()
        self.task._executor.method.width = 1920
        self.task._executor.method.height = 1080
        self.task.screenshot = Mock()
        self.task.goals = [MaterialGoal('赝仙的嗟叹', 35, 46, '共鸣者突破材料')]
        self.task.claim_reward = Mock(side_effect=[123, 63])
        self.task.read_remaining_stamina = Mock(side_effect=[63, 3])
        self.task.leave_challenge = Mock()

        def read(x, y, right, bottom):
            if y < 0.4:
                return []
            amount = amounts[self.task.claim_reward.call_count - 1]
            centers = (484, 650, 812, 1006, 1174, 1345, 1512)
            values = (450, 180, 9600, 4, amount, 4, 3)
            slots = [Box(cx - 15, 600, 30, 24, name=f'x{n}') for cx, n in zip(centers, values)]
            return slots if 0.53 <= y and bottom <= 0.61 else slots[:4]

        self.task.ocr.side_effect = read

    def test_missing_detail_rechecks_real_stock_before_resuming(self):
        self.prepare_reward()
        self.task.read_goals = Mock(side_effect=[
            [MaterialGoal('赝仙的嗟叹', count, 46, '共鸣者突破材料')] for count in (40, 44)])
        events = Mock()
        events.attach_mock(self.task.click, 'click')
        events.attach_mock(self.task.screenshot, 'screenshot')
        self.task.farm(123)
        self.assertEqual(44, self.task.goals[0].owned)
        self.assertEqual(2, self.task.enter_challenge.call_count)
        self.assertEqual(2, self.task.claim_reward.call_count)
        self.task.restart_challenge.assert_not_called()
        self.assertEqual(120, self.task.info['used stamina'])
        self.assertEqual([call.click(0.5878, 0.526, name='奖励槽5', after_sleep=0.4),
                          call.screenshot('cultivation_reward_detail'),
                          call.click(0.5, 0.94, after_sleep=0.3)], events.mock_calls[:3])

    def test_unconfirmed_stock_never_allows_another_claim(self):
        for goals in ([], [MaterialGoal('其他材料', 40, 46, '共鸣者突破材料')],
                      [MaterialGoal('赝仙的嗟叹', 35, 46, '共鸣者突破材料')],
                      [MaterialGoal('赝仙的嗟叹', 39, 46, '共鸣者突破材料')],
                      [MaterialGoal('赝仙的嗟叹', 40, 47, '共鸣者突破材料')]):
            with self.subTest(goals=goals):
                self.prepare_reward()
                self.task.read_goals = Mock(return_value=goals)
                with self.assertRaises(CultivationError):
                    self.task.farm(123)
                self.task.claim_reward.assert_called_once()
                self.task.restart_challenge.assert_not_called()
                self.assertEqual(35, self.task.goals[0].owned)

    def test_unreadable_row_never_clicks_a_guessed_slot(self):
        self.prepare_reward()
        self.task.ocr.side_effect = None
        self.task.ocr.return_value = [Box(470, 600, 30, 24, name='x450')] * 5
        with self.assertRaises(CultivationError):
            self.task.farm(123)
        self.task.click.assert_not_called()
        self.task.claim_reward.assert_called_once()
        self.task.restart_challenge.assert_not_called()

    def test_detail_increase_must_match_reward(self):
        self.prepare_reward()
        self.task.read_item_detail = Mock(return_value=('赝仙的嗟叹', 39))
        with self.assertRaises(CultivationError):
            self.task.farm(123)
        self.task.claim_reward.assert_called_once()
        self.task.restart_challenge.assert_not_called()
        self.assertEqual(35, self.task.goals[0].owned)

    def test_confirmed_detail_keeps_continuous_challenge(self):
        self.prepare_reward()
        self.task.read_item_detail = Mock(side_effect=[('赝仙的嗟叹', n) for n in (40, 40, 44, 44)])
        self.task.farm(123)
        self.task.restart_challenge.assert_called_once()
        self.task.leave_challenge.assert_not_called()
        self.assertEqual(44, self.task.goals[0].owned)

    def test_material_name_ignores_traditional_glyphs_from_ocr(self):
        def detail(title, owned):
            return [Box(800, 300, 200, 30, name=title), Box(800, 350, 100, 30, name='技能升级材料'),
                    Box(800, 500, 100, 30, name=f'拥有{owned}')]

        with patch.object(CultivationTask, 'height', new_callable=PropertyMock, return_value=1080), \
                patch.object(CultivationTask, 'width', new_callable=PropertyMock, return_value=1920):
            names = []
            for title in ('不熄的裁決', '不熄的裁决'):
                self.task.ocr = Mock(return_value=detail(title, 21))
                names.append(self.task.read_item_detail('技能升级材料'))
        self.assertEqual([('不熄的裁决', 21)] * 2, names)

    def test_clipped_eighth_reward_requires_seven_aligned_quantities(self):
        # #1985: the eighth card fades out before its quantity at 2560x1440.
        boxes = [Box(x, 810, w, 30, name=f'x{count}') for x, w, count in (
            (534, 84, 450), (759, 84, 180), (940, 129, 54000), (1232, 65, 10),
            (1478, 41, 3), (1703, 34, 1), (1905, 63, 10))]
        with patch.object(CultivationTask, 'width', new_callable=PropertyMock, return_value=2560):
            self.task.ocr.return_value = boxes
            x, amount = self.task.read_reward_slot()
            self.assertAlmostEqual(1435 / 2560, x, places=3)
            self.assertEqual(3, amount)
            self.task.ocr.return_value = boxes[:3] + boxes[4:]
            self.assertIsNone(self.task.read_reward_slot())
            self.task.ocr.return_value = boxes[:-1] + [Box(2090, 810, 60, 30, name='x10')]
            self.assertIsNone(self.task.read_reward_slot())

    def test_read_reward_inventory_rejects_other_material(self):
        self.task.goals = [MaterialGoal('甲', 0, 5, '共鸣者突破材料')]
        self.task.read_reward_slot = Mock(return_value=(0.5878, 5))
        self.task.screenshot = Mock()
        self.task.read_item_detail = Mock(return_value=('乙', 9))

        with self.assertRaisesRegex(CultivationError, 'not a target material'):
            CultivationTask.read_reward_inventory(self.task, '共鸣者突破材料')

    # ---- Echo set rows ----

    def echo_page_boxes(self):
        # OCR boxes captured from the live cultivation page at 1920x1080 (尤诺, resonator cultivation complete).
        def box(text, x, y, w, h):
            return Box(int(x * 1920), int(y * 1080), int(w * 1920), int(h * 1080), name=text)

        return [
            box('残象聚落', 0.147, 0.806, 0.058, 0.032),  # left sidebar, must be ignored
            box('已完成共鸣者培养', 0.487, 0.144, 0.127, 0.030),
            box('声骸培养', 0.486, 0.220, 0.058, 0.033),
            box('海之女', 0.458, 0.379, 0.055, 0.041),
            box('前往查看', 0.855, 0.384, 0.053, 0.033),
            box('受蚀地梦魔聚落', 0.460, 0.502, 0.116, 0.037),
            box('已击败残象:0/36', 0.461, 0.548, 0.116, 0.031),
            box('直接挑战', 0.872, 0.522, 0.055, 0.031),
            box('荒石高地无音区', 0.459, 0.698, 0.117, 0.037),
            box('直接挑战', 0.872, 0.720, 0.054, 0.031),
        ]

    def screen_1080p(self):
        for name, value in (('width', 1920), ('height', 1080), ('game_lang', 'zh_CN')):
            patcher = patch.object(CultivationTask, name, new_callable=PropertyMock, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_parse_echo_rows_matches_buttons_and_nightmare_count(self):
        self.screen_1080p()

        rows = {row.kind: row for row in self.task.parse_echo_rows(self.echo_page_boxes())}

        self.assertEqual({'tacet', 'nightmare'}, set(rows))
        self.assertEqual('荒石高地无音区', rows['tacet'].name)
        self.assertAlmostEqual(0.720, rows['tacet'].button.y / 1080, places=2)
        self.assertAlmostEqual(0.522, rows['nightmare'].button.y / 1080, places=2)
        self.assertEqual((0, 36), (rows['nightmare'].defeated, rows['nightmare'].total))
        self.assertFalse(rows['nightmare'].done)

    def test_parse_echo_rows_merges_wrapped_two_line_tacet_name(self):
        self.screen_1080p()
        box = lambda text, x, y, w, h: Box(round(x * 1920), round(y * 1080),
                                           round(w * 1920), round(h * 1080), name=text)
        boxes = [
            box('共鸣回响·达妮娅', 0.459, 0.510, 0.140, 0.032),
            box('加拉尔冠阶无音', 0.459, 0.625, 0.115, 0.030),
            box('区', 0.459, 0.665, 0.020, 0.030),
            box('直接挑战', 0.872, 0.648, 0.055, 0.031),
            box('盲望之塌残象聚落', 0.459, 0.770, 0.130, 0.030),
            box('已击败残象：0/48', 0.459, 0.815, 0.116, 0.030),
            box('直接挑战', 0.872, 0.790, 0.055, 0.031),
        ]

        rows = {row.kind: row for row in self.task.parse_echo_rows(boxes)}

        self.assertEqual({'tacet', 'nightmare'}, set(rows))
        self.assertEqual('加拉尔冠阶无音区', rows['tacet'].name)
        self.assertAlmostEqual(0.648, rows['tacet'].button.y / 1080, places=2)
        self.assertEqual('盲望之塌残象聚落', rows['nightmare'].name)
        self.assertEqual((0, 48), (rows['nightmare'].defeated, rows['nightmare'].total))

    def test_parse_echo_rows_merges_wrapped_two_line_nightmare_without_duplicate(self):
        self.screen_1080p()
        box = lambda text, x, y, w, h: Box(round(x * 1920), round(y * 1080),
                                           round(w * 1920), round(h * 1080), name=text)
        boxes = [
            box('盲望之塌残象', 0.459, 0.720, 0.115, 0.030),
            box('聚落', 0.459, 0.760, 0.040, 0.030),
            box('已击败残象：12/48', 0.459, 0.805, 0.120, 0.030),
            box('直接挑战', 0.872, 0.745, 0.055, 0.031),
        ]

        rows = self.task.parse_echo_rows(boxes)

        self.assertEqual(1, len(rows))
        self.assertEqual('nightmare', rows[0].kind)
        self.assertEqual('盲望之塌残象聚落', rows[0].name)
        self.assertEqual((12, 48), (rows[0].defeated, rows[0].total))

    def test_find_echo_row_scrolls_past_long_material_list(self):
        self.screen_1080p()
        self.task.scroll_relative = Mock()
        self.task.ocr = Mock(side_effect=[[], [], [], [], [], self.echo_page_boxes()])

        row = self.task.find_echo_row('nightmare')

        self.assertIsNotNone(row)
        self.assertEqual('nightmare', row.kind)
        self.assertEqual(5, self.task.scroll_relative.call_count)

    def test_completed_target_counts_as_cultivation_page(self):
        self.task.ocr = Mock(return_value=[SimpleNamespace(name='培养目标'),
                                           SimpleNamespace(name='已完成共鸣者培养')])

        self.assertTrue(CultivationTask.is_cultivation_page(self.task))
        self.assertFalse(CultivationTask.has_material_rows(self.task))

    def prepare_cultivation(self, pending):
        self.screen_1080p()
        self.task.config[CultivationTask.TACET_OPTION] = True
        self.task.config[CultivationTask.NIGHTMARE_OPTION] = True
        order = []
        self.task.farm_nightmare_row = Mock(side_effect=lambda: order.append('nightmare'))

        def farm_materials(daily=False):
            order.append('materials')
            self.task.goals = [MaterialGoal('甲', 0 if pending else 5, 5, '共鸣者突破材料')]
            return 120

        self.task.farm_materials = Mock(side_effect=farm_materials)
        self.task.farm_tacet_row = Mock(side_effect=lambda **kwargs: order.append('tacet') or 60)
        return order

    def test_cultivation_farms_tacet_after_materials_are_met(self):
        order = self.prepare_cultivation(pending=False)

        spent = self.task.farm_cultivation(daily=True, used_stamina=30)

        self.assertEqual(['nightmare', 'materials', 'tacet'], order)
        self.task.farm_tacet_row.assert_called_once_with(daily=True, used_stamina=150)
        self.assertEqual(180, spent)

    def test_cultivation_skips_tacet_while_materials_still_need_stamina(self):
        order = self.prepare_cultivation(pending=True)

        spent = self.task.farm_cultivation()

        self.assertEqual(['nightmare', 'materials'], order)
        self.assertEqual(120, spent)

    def test_cultivation_farms_nightmare_even_when_only_it_is_enabled(self):
        order = self.prepare_cultivation(pending=False)
        self.task.config.update({'Ascension Materials': False, 'Skill Materials': False,
                                 CultivationTask.TACET_OPTION: False})

        self.assertEqual(0, self.task.farm_cultivation())
        self.assertEqual(['nightmare'], order)

    def test_pending_materials_ignores_rows_without_weekly_claims(self):
        self.task.goals = [MaterialGoal('甲', 5, 5, '共鸣者突破材料'),
                           MaterialGoal('乙', 1, 26, '技能升级材料', weekly_left=0)]

        self.assertEqual([], self.task.pending_materials())


class TestDailyCultivationTarget(unittest.TestCase):

    def make_daily(self, nightmare_enabled=True, used=0, ready=False):
        from src.task.DailyTask import CLAIM_VERSION_REWARDS, CULTIVATION_TARGET, DailyTask
        daily = DailyTask.__new__(DailyTask)
        daily.config = {CLAIM_VERSION_REWARDS: False, 'Which to Farm': CULTIVATION_TARGET,
                        'Farm Nightmare Nest for Daily Echo': True,
                        'Additional Tasks to Run After Daily Task': []}
        daily.tr = str
        daily.support_tasks = ["Tacet Suppression", "Forgery Challenge", "Simulation Challenge", CULTIVATION_TARGET]
        cultivation = Mock()
        cultivation.nightmare_enabled.return_value = nightmare_enabled
        cultivation.farm_cultivation.return_value = 120
        tacet = Mock()
        nightmare = Mock()
        lookup = {CultivationTask: cultivation}
        daily.get_task_by_class = Mock(side_effect=lambda cls: lookup.get(cls) or (
            tacet if cls.__name__ == 'TacetTask' else nightmare))
        for name in ('ensure_main', 'leave_realm_after_login', 'sleep', 'claim_daily', 'claim_mail',
                     'claim_battle_pass', 'run_additional_tasks', 'log_info', 'log_debug', 'log_error',
                     'screenshot', 'run_task_by_class'):
            setattr(daily, name, Mock())
        daily.open_daily = Mock(return_value=(used, ready))
        return daily, cultivation, tacet, nightmare

    def run_daily(self, daily, game_lang='zh_CN'):
        from src.task.DailyTask import DailyTask
        from src.task.WWOneTimeTask import WWOneTimeTask
        with patch.object(WWOneTimeTask, 'run', lambda self: None), \
                patch('src.task.DailyTask.DailyTask.logged_in', new_callable=PropertyMock, create=True), \
                patch.object(DailyTask, 'game_lang', new_callable=PropertyMock, return_value=game_lang):
            daily.run()

    def test_cultivation_task_is_not_filtered_by_app_ui_locale(self):
        task = CultivationTask.__new__(CultivationTask)
        with patch('src.task.DomainTask.DomainTask.__init__', lambda self, *a, **kw: setattr(self, 'supported_languages', [])):
            CultivationTask.__init__(task)
        self.assertEqual([], task.supported_languages)

    def test_daily_falls_back_to_tacet_when_game_lang_is_not_zh_cn(self):
        daily, cultivation, tacet, _ = self.make_daily(used=30)
        tacet.farm_tacet.return_value = 60

        self.run_daily(daily, game_lang='en_US')

        cultivation.farm_cultivation.assert_not_called()
        tacet.farm_tacet.assert_called_once_with(daily=True, used_stamina=30, config=daily.config)
        daily.claim_daily.assert_called_once_with()

    def test_skipped_pass_still_runs_remaining_tasks_and_reports_skip(self):
        daily, _, _, _ = self.make_daily()
        daily.claim_battle_pass.return_value = False
        daily.log_warning = Mock()
        self.run_daily(daily)
        daily.run_additional_tasks.assert_called_once()
        daily.log_warning.assert_called_once()
        self.assertIn('skipped', daily.log_warning.call_args.args[0])
        self.assertNotIn(call('Daily Task Completed', notify=True), daily.log_info.call_args_list)

    def test_daily_runs_cultivation_and_skips_separate_daily_echo_nest(self):
        daily, cultivation, tacet, nightmare = self.make_daily(used=30)

        self.run_daily(daily)

        cultivation.farm_cultivation.assert_called_once_with(daily=True, used_stamina=30)
        tacet.farm_tacet.assert_not_called()
        nightmare.run_capture_mode.assert_not_called()
        daily.claim_daily.assert_called_once_with()

    def test_daily_keeps_echo_nest_when_cultivation_nightmare_is_disabled(self):
        daily, cultivation, _, nightmare = self.make_daily(nightmare_enabled=False)

        self.run_daily(daily)

        cultivation.farm_cultivation.assert_called_once()
        nightmare.run_capture_mode.assert_called_once_with()

    def test_daily_continues_when_cultivation_fails(self):
        daily, cultivation, _, _ = self.make_daily()
        cultivation.farm_cultivation.side_effect = RuntimeError('boom')

        self.run_daily(daily)

        daily.log_error.assert_called_once()
        daily.claim_mail.assert_called_once_with()


class TestTacetEntryHooks(unittest.TestCase):

    def test_farm_tacet_uses_custom_entry_instead_of_f2_list(self):
        from src.task.TacetTask import TacetTask
        task = TacetTask.__new__(TacetTask)
        task.stamina_once = 60
        task.info = {}
        for name in ('sleep', 'openF2Book', 'open_boss_book', 'teleport_to_tacet', 'click_team_challenge',
                     'not_enough_stamina', 'info_incr'):
            setattr(task, name, Mock())
        task.get_stamina = Mock(return_value=(30, 0, 30))
        open_entry, enter_tacet = Mock(), Mock()

        self.assertEqual(0, task.farm_tacet(config={}, open_entry=open_entry, enter_tacet=enter_tacet))

        open_entry.assert_called_once_with()
        task.openF2Book.assert_not_called()
        enter_tacet.assert_not_called()  # stopped on stamina before entering


if __name__ == '__main__':
    unittest.main()
