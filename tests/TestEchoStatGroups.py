import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from ok.util.config import Config
from src.task.EnhanceEchoTask import EnhanceEchoTask


class TestEchoStatGroups(unittest.TestCase):
    def setUp(self):
        self.task = EnhanceEchoTask.__new__(EnhanceEchoTask)
        self.task.config = {
            '有效词条': ['暴击', '暴击伤害', '攻击百分比'],
            'Alternate Substats': ['暴击', '暴击伤害', '生命百分比'],
            '有效词条>=': 3, '必须有双爆': True, '首条双爆>=': 6.9,
            '双爆总计>=': 13.8, '第一条必须为有效词条': True,
            '双爆出现之前必须全有效词条': True,
        }
        self.task.log_info = Mock()
        self.task.log_debug = Mock()
        self.task.info_set = Mock()
        self.task.tr = str

    def check(self, *names):
        props = [SimpleNamespace(y=i, name=name) for i, name in enumerate(names)]
        values = [SimpleNamespace(y=i, name='16%' if name == '暴击伤害' else '8%')
                  for i, name in enumerate(names)]
        return self.task.check_echo_stats(props, values)

    def test_either_group_can_keep_an_echo(self):
        for stat in ('攻击', '生命'):
            with self.subTest(stat=stat):
                self.assertTrue(self.check(stat, '暴击', '暴击伤害', '防御', '重击'))
                self.assertEqual('', self.task.fail_reason)
                self.task.log_info.assert_not_called()

    def test_never_pool_stats_across_groups(self):
        self.task.config['必须有双爆'] = False
        self.assertFalse(self.check('暴击', '攻击', '生命', '防御', '重击'))
        self.task.log_info.assert_called_once()

    def test_first_stat_must_stay_valid_for_winning_group(self):
        self.task.config['双爆出现之前必须全有效词条'] = False
        self.task.config['有效词条>='] = 4
        self.task.config['Alternate Substats'].append('重击伤害加成')
        self.assertFalse(self.check('攻击', '暴击', '暴击伤害', '生命', '重击'))

    def test_partial_group_can_still_reach_threshold(self):
        self.assertTrue(self.check('生命', '暴击', '防御', '重击'))
        self.assertFalse(self.check('生命', '暴击', '防御', '重击', '技能'))

    def test_empty_or_missing_alternative_preserves_original_filter(self):
        self.task.config['Alternate Substats'] = []
        self.assertFalse(self.check('生命'))
        del self.task.config['Alternate Substats']
        self.assertFalse(self.check('生命'))
        self.assertTrue(self.check('攻击'))

    def test_both_groups_enforce_crit_limits(self):
        self.task.config['首条双爆>='] = 9
        self.assertFalse(self.check('生命', '暴击'))
        self.assertIn('首条暴击不足', self.task.fail_reason)

    def test_existing_config_migrates_without_changing_primary_stats(self):
        defaults = EnhanceEchoTask(Mock(), None).default_config
        with tempfile.TemporaryDirectory() as folder:
            legacy = dict(defaults)
            del legacy['Alternate Substats']
            legacy['有效词条'] = ['暴击', '暴击伤害', '生命百分比']
            Config('echo', legacy, folder=folder)
            self.task.config = Config('echo', defaults, folder=folder)
            self.assertEqual([], self.task.config['Alternate Substats'])
            self.assertTrue(self.check('生命'))
            self.assertFalse(self.check('攻击'))
            self.assertEqual(legacy['有效词条'], Config('echo', defaults, folder=folder)['有效词条'])

    def test_discard_as_soon_as_neither_group_can_reach_minimum(self):
        self.task.config['有效词条>='] = 4
        for key in ('有效词条', 'Alternate Substats'):
            self.task.config[key].append('共鸣效率')
        self.assertTrue(self.check('暴击', '生命', '攻击'))
        self.assertFalse(self.check('暴击', '生命', '攻击', '防御'))
