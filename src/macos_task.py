"""Run registered tasks on the executor thread, with trigger tasks disabled."""
from ok import BaseTask
from src.macos_daily import require, snapshot, world
from src.task.AutoLoginTask import AutoLoginTask
from src.task.DailyTask import DailyTask


class Task(BaseTask):
    def reset_to_start(self):
        self.next_frame()

    def verify_start_state(self):
        require(self.executor.device_manager.window_target.is_foreground(), 'Game lost focus')
        require((self.width, self.height) == (1920, 1080), 'Unsupported resolution')

    def run(self):
        action = self.executor.mac_action
        login = self.get_task_by_class(AutoLoginTask)
        entry = login.run()
        daily = self.get_task_by_class(DailyTask)
        daily.artifact_directory = self.artifact_directory
        self.next_frame()
        require(world(daily) and not daily.find_monthly_card() and not daily.find_one('login_close'),
                'Expected open world without dialogs')
        result = {'entry': entry, 'world': True}
        if action == 'status':
            result['status'] = snapshot(daily, 'status')
        elif action == 'daily':
            result['daily'] = daily.run()
        return result
