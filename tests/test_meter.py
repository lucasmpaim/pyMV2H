"""Tests for the metrical groupings."""

from unittest import TestCase

from pyMV2H.metrics.meter import _get_groupings, meter_score
from pyMV2H.utils.music import Music
from pyMV2H.utils.pojos import GROUPING, HIERARCHY, TATUM


def _music(hierarchies, tatum_count):
    # One tatum every 100 ms
    return Music([TATUM(100 * i) for i in range(tatum_count)], [], [], hierarchies)


class TestGroupings(TestCase):

    def test_bar_of_two_beats_of_two_sub_beats(self):
        groupings = _get_groupings(_music([HIERARCHY(2, 2, 1, 0, 0)], 9))
        sub_beats = [GROUPING(100 * i, 100 * (i + 1)) for i in range(8)]
        beats = [GROUPING(200 * i, 200 * (i + 1)) for i in range(4)]
        bars = [GROUPING(0, 400), GROUPING(400, 800)]
        self.assertCountEqual(groupings, sub_beats + beats + bars)

    def test_groupings_start_after_an_anacrusis(self):
        # One tatum of anacrusis: beats and bars begin at the second tatum.
        groupings = _get_groupings(_music([HIERARCHY(2, 2, 1, 1, 0)], 10))
        sub_beats = [GROUPING(100 * i, 100 * (i + 1)) for i in range(9)]
        beats = [GROUPING(100 + 200 * i, 300 + 200 * i) for i in range(4)]
        bars = [GROUPING(100, 500), GROUPING(500, 900)]
        self.assertCountEqual(groupings, sub_beats + beats + bars)

    def test_hierarchy_changes_at_its_own_time(self):
        # 2 beats of 2 sub beats until 400 ms, then bars of 3 beats of one tatum.
        hierarchies = [HIERARCHY(2, 2, 1, 0, 0), HIERARCHY(3, 1, 1, 0, 400)]
        groupings = _get_groupings(_music(hierarchies, 8))
        sub_beats = [GROUPING(100 * i, 100 * (i + 1)) for i in range(7)]
        beats = [GROUPING(0, 200), GROUPING(200, 400), GROUPING(400, 500), GROUPING(500, 600), GROUPING(600, 700)]
        bars = [GROUPING(0, 400), GROUPING(400, 700)]
        self.assertCountEqual(groupings, sub_beats + beats + bars)

    def test_same_meter_is_a_perfect_match(self):
        music = _music([HIERARCHY(2, 2, 1, 1, 0)], 10)
        self.assertEqual(meter_score(music, _music([HIERARCHY(2, 2, 1, 1, 0)], 10)), 1.)
