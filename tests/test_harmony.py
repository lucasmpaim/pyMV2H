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


class TestKeyScore(TestCase):

    def _score(self, reference_key, transcription_key):
        return harmony_score(_music(reference_key), _music(transcription_key))

    def test_relative_keys(self):
        c_major, a_minor = Key(0, True, 0), Key(9, False, 0)
        self.assertEqual(self._score(c_major, a_minor), .3)
        self.assertEqual(self._score(a_minor, c_major), .3)

    def test_a_minor_third_the_other_way_is_not_the_relative_key(self):
        # The relative minor of B major is G sharp minor, not D minor
        b_major, d_minor = Key(11, True, 0), Key(2, False, 0)
        self.assertEqual(self._score(b_major, d_minor), 0.)
        self.assertEqual(self._score(d_minor, b_major), 0.)

    def test_fifths_and_parallel_keys(self):
        c_major = Key(0, True, 0)
        self.assertEqual(self._score(c_major, Key(7, True, 0)), .5)
        self.assertEqual(self._score(c_major, Key(5, True, 0)), .5)
        self.assertEqual(self._score(c_major, Key(0, False, 0)), .2)
        self.assertEqual(self._score(c_major, Key(1, True, 0)), 0.)


class TestHarmonyDuration(TestCase):

    def test_time_before_the_first_key_does_not_count(self):
        # The key only starts at the second second of four: a transcription with that key is all right
        late_key = Key(0, True, 2000)
        self.assertEqual(harmony_score(_music(late_key), _music(late_key)), 1.)
        self.assertEqual(harmony_score(_music(late_key), _music(Key(0, True, 3000))), .5)

    def test_piece_without_duration(self):
        self.assertEqual(harmony_score(Music([], [C_MAJOR], [], []), Music([], [C_MAJOR], [], [])), 0.)
