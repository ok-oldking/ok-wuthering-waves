import unittest
from unittest.mock import Mock

from src.task.ForgeryTask import ForgeryTask


class TestForgeryBookOrder(unittest.TestCase):
    def setUp(self):
        self.task = ForgeryTask(Mock(), Mock())
        self.task.tr = str
        for method in ('open_boss_book', 'info_set', 'click_on_book_target', 'click',
                       'click_team_challenge', 'wait_in_team_and_world'):
            setattr(self.task, method, Mock())

    def test_all_five_regions_keep_one_based_numbers(self):
        for number in range(1, 26):
            with self.subTest(number=number):
                self.task.teleport_into_domain(number)
                self.task.info_set.assert_called_with('Teleport to Forgery Challenge', number)
                self.task.click_on_book_target.assert_called_with(number, 25, [5, 5, 5, 5, 5])

    def test_invalid_number_does_not_open_the_tab(self):
        for number in (-1, 0, 26):
            with self.assertRaises(IndexError):
                self.task.teleport_into_domain(number)
        self.task.open_boss_book.assert_not_called()
        self.task.click_on_book_target.assert_not_called()
