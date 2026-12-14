"""Tests for the note value score."""

from unittest import TestCase

from pyMV2H.metrics.mv2h import mv2h
from pyMV2H.metrics.note_value import _get_note_score
from pyMV2H.utils.music import Music
from pyMV2H.utils.types import Note


def _music(*notes):
    return Music([], [], list(notes), [])


class TestNoteValue(TestCase):

    def test_no_matching_note_scores_zero(self):
        result = mv2h(_music(Note(60, 0, 0, 500, 0)), _music(Note(72, 0, 0, 500, 0)))
        self.assertEqual(result.note_value, 0.)
        self.assertEqual(result.mv2h, 0.)

    def test_duration_within_the_tolerance_is_a_match(self):
        self.assertEqual(_get_note_score(Note(60, 0, 0, 500, 0), Note(60, 0, 0, 600, 0)), 1.)

    def test_duration_outside_the_tolerance_is_scored_by_its_error(self):
        self.assertEqual(_get_note_score(Note(60, 0, 0, 500, 0), Note(60, 0, 0, 750, 0)), .5)

    def test_reference_note_without_duration(self):
        self.assertEqual(_get_note_score(Note(60, 0, 0, 0, 0), Note(60, 0, 0, 500, 0)), 0.)
