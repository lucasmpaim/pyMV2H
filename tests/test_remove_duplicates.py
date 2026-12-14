"""Tests for the removal of keys, tatums and hierarchies that share a time."""

from unittest import TestCase

from pyMV2H.utils.music import Music
from pyMV2H.utils.pojos import HIERARCHY, KEY, TATUM
from pyMV2H.utils.remove_duplicates import (
    remove_duplicates_hierarchy, remove_duplicates_keys, remove_duplicates_tatums
)


class TestRemoveDuplicates(TestCase):

    def test_keeps_the_last_key_of_each_time(self):
        keys = [KEY(0, True, 0), KEY(7, True, 0), KEY(2, True, 1000), KEY(9, True, 1000), KEY(4, True, 1000)]
        music = Music([], keys, [], [])
        remove_duplicates_keys(music)
        self.assertEqual(music.__keys__, [KEY(7, True, 0), KEY(4, True, 1000)])

    def test_tatums_are_unique_and_sorted(self):
        music = Music([TATUM(500), TATUM(0), TATUM(0), TATUM(500), TATUM(500), TATUM(250)], [], [], [])
        remove_duplicates_tatums(music)
        self.assertEqual(music.__tatums__, [TATUM(0), TATUM(250), TATUM(500)])

    def test_keeps_the_last_hierarchy_of_each_time(self):
        hierarchies = [HIERARCHY(4, 2, 1, 0, 0), HIERARCHY(3, 2, 1, 0, 0), HIERARCHY(2, 3, 1, 0, 0)]
        music = Music([], [], [], hierarchies)
        remove_duplicates_hierarchy(music)
        self.assertEqual(music.__hierarchy__, [HIERARCHY(2, 3, 1, 0, 0)])
