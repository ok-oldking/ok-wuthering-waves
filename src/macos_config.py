"""Headless foreground profile for the international Mac client."""
from copy import deepcopy

from config import config as defaults

BUNDLE = 'com.kurogame.wutheringwaves.global'
config = {key: value for key, value in defaults.items()
          if key not in ('windows', 'child_session', 'browser', 'update_pyappify', 'gui', 'mirrorchyan_rid')}
config.update(gui=None, custom_tasks=False, locale='zh_CN',
              macos={'bundle_identifiers': [BUNDLE], 'minimum_width': 1920, 'minimum_height': 1080},
              macos_capture_area='fullscreen')
config['ocr'] = deepcopy(defaults['ocr'])
config['ocr']['params']['use_npu'] = False
for key, allowed in [('onetime_tasks', {'DailyTask', 'CultivationTask', 'NightmareNestTask', 'TacetTask'}),
                     ('trigger_tasks', {'MouseResetTask', 'AutoCombatTask', 'AutoLoginTask'})]:
    config[key] = [pair for pair in defaults[key] if pair[1] in allowed]
