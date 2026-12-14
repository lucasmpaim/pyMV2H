"""Tests for the conversion of transcription times to the reference clock."""

from unittest import TestCase

from pyMV2H.utils.convert_time import convert_time
from pyMV2H.utils.music import Music
from pyMV2H.utils.pojos import NOTE


def _music(onsets):
    return Music([], [], [NOTE(60 + i, on, on, on + 100, 0) for i, on in enumerate(onsets)], [])


class TestConvertTime(TestCase):

    def setUp(self):
        self.reference = _music([1000, 2000, 3000])
        # Starts late and at half the speed of the reference, then catches up with its speed.
        self.transcription = _music([2500, 4500, 5500])

    def _convert(self, time, alignment):
        return convert_time(time, self.reference, self.transcription, alignment, dict())

    def test_time_on_an_anchor(self):
        self.assertEqual(self._convert(4500, [0, 1, 2]), 2000)

    def test_time_between_two_anchors(self):
        self.assertEqual(self._convert(3500, [0, 1, 2]), 1500)

    def test_time_before_the_first_anchor_uses_the_first_rate(self):
        self.assertEqual(self._convert(500, [0, 1, 2]), 0)

    def test_time_after_the_last_anchor_uses_the_last_rate(self):
        self.assertEqual(self._convert(6500, [0, 1, 2]), 4000)

    def test_time_after_the_last_transcription_note_with_a_partial_alignment(self):
        self.assertEqual(self._convert(6500, [0, 1, -1]), 3000)

    def test_single_anchor_is_a_linear_shift(self):
        # Only the second reference note is aligned, with the second transcription note.
        alignment = [-1, 1, -1]
        self.assertEqual(self._convert(4000, alignment), 1500)
        self.assertEqual(self._convert(4500, alignment), 2000)
        self.assertEqual(self._convert(5000, alignment), 2500)

    def test_nothing_aligned_keeps_the_time(self):
        self.assertEqual(self._convert(4000, [-1, -1, -1]), 4000)
