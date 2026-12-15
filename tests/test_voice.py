"""Tests for the voices of a piece and the voice score."""

from unittest import TestCase

from pyMV2H.metrics.mv2h import mv2h
from pyMV2H.metrics.voice import voice_score
from pyMV2H.utils.music import Music
from pyMV2H.utils.types import Note
from pyMV2H.utils.voice import Voice


class TestVoice(TestCase):

    def test_notes_are_grouped_by_their_times_in_the_score(self):
        # Played 10 ms apart, but written as a chord
        first, second = Note(60, 0, 0, 500, 0), Note(64, 10, 0, 500, 0)
        after = Note(62, 500, 500, 1000, 0)
        voice = Voice()
        for note in (first, second, after):
            voice.add_note(note)
        voice.create_connections()

        self.assertEqual(len(voice.note_clusters), 2)
        self.assertIs(voice.get_cluster(first), voice.get_cluster(second))
        self.assertEqual(voice.get_cluster(first).next_notes(), [after])
        self.assertEqual(voice.get_cluster(after).next_notes(), [])

    def test_next_cluster_is_the_first_one_after_a_rest(self):
        first, after_rest, last = Note(60, 0, 0, 400, 0), Note(62, 500, 500, 1000, 0), Note(64, 1000, 1000, 1500, 0)
        voice = Voice()
        for note in (first, after_rest, last):
            voice.add_note(note)
        voice.create_connections()
        self.assertEqual(voice.get_cluster(first).next_notes(), [after_rest])


class TestVoiceScore(TestCase):

    def test_same_voices(self):
        notes = [Note(60, 0, 0, 500, 0), Note(62, 500, 500, 1000, 0), Note(48, 0, 0, 1000, 1)]
        self.assertEqual(voice_score(Music([], [], notes, []), Music([], [], notes, [])), 1.)

    def test_voices_swapped_halfway(self):
        reference = [Note(60, 0, 0, 500, 0), Note(62, 500, 500, 1000, 0),
                     Note(48, 0, 0, 500, 1), Note(50, 500, 500, 1000, 1)]
        transcription = [Note(60, 0, 0, 500, 0), Note(62, 500, 500, 1000, 1),
                         Note(48, 0, 0, 500, 1), Note(50, 500, 500, 1000, 0)]
        self.assertEqual(voice_score(Music([], [], reference, []), Music([], [], transcription, [])), 0.)

    def test_equal_notes_are_each_a_note(self):
        # The same note twice in the piece: compared with itself, every score which has data is perfect
        notes = [Note(60, 0, 0, 500, 0), Note(60, 0, 0, 500, 0), Note(62, 500, 500, 1000, 0)]
        result = mv2h(Music([], [], notes, []), Music([], [], notes, []))
        self.assertEqual(result.multi_pitch, 1.)
        self.assertEqual(result.voice, 1.)
        self.assertEqual(result.note_value, 1.)

    def test_match_mapping_pairs_each_right_note_with_its_reference(self):
        reference = [Note(60, 0, 0, 500, 0), Note(62, 500, 500, 1000, 0)]
        transcription = [Note(60, 20, 20, 510, 0), Note(62, 510, 510, 1000, 0)]
        score, pairs = voice_score(
            Music([], [], reference, []), Music([], [], transcription, []), return_match_mapping=True
        )
        self.assertEqual(score, 1.)
        self.assertEqual(pairs, [(transcription[0], reference[0]), (transcription[1], reference[1])])
