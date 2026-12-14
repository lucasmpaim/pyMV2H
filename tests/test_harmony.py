"""Tests for the harmony (key) score when the key changes during the piece."""

from unittest import TestCase

from pyMV2H.metrics.harmony import harmony_score
from pyMV2H.utils.music import Music
from pyMV2H.utils.types import Key, Note

C_MAJOR = Key(0, True, 0)
G_MAJOR_HALFWAY = Key(7, True, 2000)


def _music(*keys):
    # One note of 4 s, so that the piece lasts 4000 ms.
    return Music([], list(keys), [Note(60, 0, 0, 4000, 0)], [])


class TestHarmonyScore(TestCase):

    def test_same_key_changes_are_a_perfect_match(self):
        score = harmony_score(_music(C_MAJOR, G_MAJOR_HALFWAY), _music(C_MAJOR, G_MAJOR_HALFWAY))
        self.assertEqual(score, 1.)

    def test_transcription_misses_a_key_change(self):
        # Right for the first half, a fifth off (0.5) for the second half.
        score = harmony_score(_music(C_MAJOR, G_MAJOR_HALFWAY), _music(C_MAJOR))
        self.assertEqual(score, .75)

    def test_transcription_adds_a_key_change(self):
        score = harmony_score(_music(C_MAJOR), _music(C_MAJOR, G_MAJOR_HALFWAY))
        self.assertEqual(score, .75)
