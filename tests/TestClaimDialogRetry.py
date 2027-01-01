import unittest
from unittest.mock import Mock

from src.task.BaseWWTask import BaseWWTask


def make_task(claim_values, found=True):
    task = BaseWWTask.__new__(BaseWWTask)
    task.wait_until = Mock(return_value=found)
    task.sleep = Mock()
    task.send_key = Mock()
    task.next_frame = Mock()
    task.has_claim = Mock(side_effect=list(claim_values))
    return task


class TestClaimDialogRetry(unittest.TestCase):

    def test_no_claim_dialog_does_nothing(self):
        task = make_task([], found=False)

        self.assertFalse(task.handle_claim_button())
        task.send_key.assert_not_called()

    def test_esc_is_retried_when_dialog_stays_open(self):
        task = make_task([True, True, False])

        self.assertTrue(task.handle_claim_button())
        self.assertEqual(2, task.send_key.call_count)
        task.send_key.assert_called_with('esc')

    def test_does_not_retry_if_dialog_closes_during_retry_delay(self):
        task = make_task([True, False])

        self.assertTrue(task.handle_claim_button())
        task.send_key.assert_called_once_with('esc')
        self.assertEqual(2, task.has_claim.call_count)
        task.next_frame.assert_called()

    def test_stops_after_two_esc_presses(self):
        task = make_task([True, True, True, True])

        self.assertTrue(task.handle_claim_button())
        self.assertEqual(2, task.send_key.call_count)


if __name__ == '__main__':
    unittest.main()
