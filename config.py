cloud_config_option = ConfigOption('Cloud Game', {
    'Enable Cloud Game': True,
    'Compat Mode': False,
    'Screen Resolution': '1920x1080',
    'Hide System Cursor': True,
    'Middle Click Without Moving': True,
}, config_type={
    'Screen Resolution': {
        'type': 'drop_down',
        'options': ['1920x1080', '1600x900', '1280x720'],
    },
    'Hide System Cursor': {'group': 'Input'},
    'Middle Click Without Moving': {'group': 'Input'},
}, config_description={
    'Enable Cloud Game': 'Turn off to remove the browser from the device list. Restart OK-WW to apply.',
    'Compat Mode': 'Limit cloud ESC presses to 5 per 10 seconds and 3 per 15 seconds while returning to the main screen.',
    'Screen Resolution': 'Browser viewport size. Restart OK-WW to apply.',
    'Hide System Cursor': 'Hide the real Windows mouse cursor while the cloud game runs. CDP clicks and look input are unaffected. Restored on exit.',
    'Middle Click Without Moving': 'Do not move the CDP mouse to screen centre on middle click; a pointer-locked game treats that move as look input.',
})