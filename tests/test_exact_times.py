"""
Tests for the F1 score of the notes with the exact times of a MIDI file, and for comparing two times as
mir_eval does: in seconds, with the difference rounded to a tenth of a millisecond.
"""

import os
import tempfile
from unittest import TestCase

from mido import Message, MetaMessage, MidiFile, MidiTrack

import pyMV2H
from pyMV2H import Music, Note, multi_pitch_accuracy
from pyMV2H.utils.matches import times_match
from pyMV2H.utils.types import TimeFromSeconds, seconds_of


def write_ticks(path: str, notes: list, ticks_per_beat: int, tempo: int = 500_000):
    """Write notes given as (pitch, first tick, last tick)."""
    events = []
    for pitch, start, end in notes:
        events.append((start, pitch, 80))
        events.append((end, pitch, 0))
    events.sort(key=lambda event: (event[0], event[2]))

    track = MidiTrack([MetaMessage('set_tempo', tempo=tempo, time=0)])
    previous = 0
    for tick, pitch, velocity in events:
        track.append(Message('note_on' if velocity else 'note_off', note=pitch, velocity=velocity, time=tick - previous))
        previous = tick
    midi = MidiFile(ticks_per_beat=ticks_per_beat, type=1)
    midi.tracks.append(track)
    midi.save(path)


class MidiTestCase(TestCase):

    def midi_of(self, notes: list, ticks_per_beat: int, tempo: int = 500_000) -> str:
        handle, path = tempfile.mkstemp(suffix='.mid')
        os.close(handle)
        self.addCleanup(os.remove, path)
        write_ticks(path, notes, ticks_per_beat, tempo)
        return path


class TestTimesMatch(TestCase):

    def test_whole_milliseconds_are_compared_as_they_are(self):
        for tolerance in (50, 30, 100, 0):
            self.assertTrue(times_match(1000, 1000 + tolerance, tolerance))
            self.assertTrue(times_match(1000 + tolerance, 1000, tolerance))
            self.assertFalse(times_match(1000, 1000 + tolerance + 1, tolerance))
            self.assertFalse(times_match(1000 + tolerance + 1, 1000, tolerance))

    def test_the_difference_is_rounded_to_a_tenth_of_a_millisecond(self):
        # 0.05002 s rounds to 0.05, 0.05008 s to 0.0501
        self.assertTrue(times_match(7231.8182, 7281.8376, 50))
        self.assertTrue(times_match(1000, 1050.02, 50))
        self.assertTrue(times_match(1000, 1050.04, 50))
        self.assertFalse(times_match(1000, 1050.06, 50))
        self.assertFalse(times_match(1000, 1050.4166, 50))
        self.assertFalse(times_match(17375.0, 17425.4166, 50))

    def test_fifty_milliseconds_which_are_a_little_more_as_floats(self):
        # Two times 50 ms apart whose difference in seconds is over 0.05, as 0.1 + 0.2 is over 0.3
        over = [time for time in range(0, 30_000, 25) if (time + 50) / 1000 - time / 1000 > 0.05]
        self.assertGreater(len(over), 100)
        for time in over:
            self.assertTrue(times_match(time, time + 50, 50), time)
            self.assertTrue(times_match(TimeFromSeconds(time / 1000), TimeFromSeconds((time + 50) / 1000), 50), time)
            self.assertFalse(times_match(time, time + 51, 50), time)

    def test_far_from_the_tolerance(self):
        self.assertTrue(times_match(0, 10.123, 50))
        self.assertFalse(times_match(0, 500.5, 50))


class TestTimeFromSeconds(TestCase):

    def test_is_the_time_in_milliseconds_and_keeps_the_seconds(self):
        # A time which does not come back from milliseconds: the reason to keep the seconds
        # The time of a tick at 220 ticks per beat and 120 BPM
        scale = 60.0 / ((6e7 / 500_000) * 220)
        seconds = next(scale * tick for tick in range(1, 100_000) if (scale * tick * 1000) / 1000 != scale * tick)
        time = TimeFromSeconds(seconds)
        self.assertEqual(time, seconds * 1000)
        self.assertEqual(time.seconds, seconds)
        self.assertEqual(seconds_of(time), seconds)
        self.assertNotEqual(float(time) / 1000, seconds)

    def test_plain_times_are_divided(self):
        self.assertEqual(seconds_of(1500), 1.5)
        self.assertEqual(seconds_of(1500.0), 1.5)

    def test_a_time_computed_from_it_is_a_plain_number(self):
        time = TimeFromSeconds(1.5)
        self.assertIs(type(time + 1), float)
        self.assertIs(type(round(time)), int)
        self.assertEqual(sorted([TimeFromSeconds(2.), 1500, TimeFromSeconds(1.)]), [1000, 1500, 2000])


class TestExactTimesOfAMidiFile(MidiTestCase):

    def test_from_midi_has_the_exact_times_unless_told_to_round(self):
        # 1920 ticks per beat at 120 BPM: a tick is 0.2604 ms
        path = self.midi_of([(60, 193, 1920)], ticks_per_beat=1920)
        rounded = Music.from_midi(path, round_times=True).notes[0]
        exact = Music.from_midi(path).notes[0]

        self.assertEqual((rounded.onset, rounded.score_offset), (50, 500))
        self.assertIs(type(rounded.onset), int)
        self.assertAlmostEqual(exact.onset, 50.260416, places=5)
        self.assertEqual(exact.onset.seconds, 60.0 / ((6e7 / 500_000) * 1920) * 193)
        self.assertEqual(exact.score_offset, 500)
        self.assertEqual(Music.from_file(path).notes, [exact])
        self.assertEqual(Music.from_file(path, round_times=True).notes, [rounded])

    def test_rounding_gives_whole_milliseconds_everywhere(self):
        path = self.midi_of([(60, 193, 1921)], ticks_per_beat=1920, tempo=461_538)
        rounded, exact = Music.from_midi(path, round_times=True), Music.from_midi(path)
        self.assertEqual(len(exact.tatums), len(rounded.tatums))
        self.assertTrue(all(tatum.time == round(tatum.time) for tatum in rounded.tatums))
        self.assertFalse(all(tatum.time == round(tatum.time) for tatum in exact.tatums))
        for exact_tatum, rounded_tatum in zip(exact.tatums, rounded.tatums):
            self.assertAlmostEqual(exact_tatum.time, rounded_tatum.time, delta=0.5)
        self.assertEqual(exact.hierarchies, rounded.hierarchies)

    def test_note_f1_does_not_take_a_note_which_is_only_right_after_rounding(self):
        # The reference starts 50.26 ms after the transcription: over the 50 ms, and 50 ms once rounded
        reference = self.midi_of([(60, 193, 1920)], ticks_per_beat=1920)
        transcription = self.midi_of([(60, 0, 1920)], ticks_per_beat=1920)

        self.assertEqual(pyMV2H.note_f1(reference, transcription).f1, 0.)
        self.assertEqual(pyMV2H.compare(reference, transcription).multi_pitch, 0.)
        self.assertEqual(pyMV2H.note_f1(Music.from_file(reference), Music.from_file(transcription)).f1, 0.)
        # With the times rounded to milliseconds, as a converted file has them, the note is right
        rounded = [Music.from_file(path, round_times=True) for path in (reference, transcription)]
        self.assertEqual(pyMV2H.note_f1(*rounded).f1, 1.)
        self.assertEqual(pyMV2H.compare(*rounded).multi_pitch, 1.)

    def test_note_f1_takes_a_note_which_is_right_for_mir_eval(self):
        # 24000 ticks per beat: 2401 ticks are 50.02 ms, which mir_eval rounds to 50 ms
        reference = self.midi_of([(60, 2401, 48_000)], ticks_per_beat=24_000)
        transcription = self.midi_of([(60, 0, 48_000)], ticks_per_beat=24_000)
        exact = Music.from_midi(reference).notes[0]
        self.assertGreater(exact.onset, 50)

        self.assertEqual(pyMV2H.note_f1(reference, transcription).f1, 1.)
        self.assertEqual(
            multi_pitch_accuracy(Music.from_midi(reference).notes, Music.from_midi(transcription).notes), 1.
        )

    def test_a_text_file_is_read_as_before(self):
        text_dir = os.path.join(os.path.dirname(__file__), 'input_files', 'transcription_files')
        reference = os.path.join(text_dir, 'reference.mid.txt')
        transcription = os.path.join(text_dir, 'transcription_01.mid.txt')
        self.assertEqual(
            pyMV2H.note_f1(reference, transcription).f1, pyMV2H.compare(reference, transcription).multi_pitch
        )
        self.assertEqual(Music.from_file(reference, round_times=True).notes, Music.from_file(reference).notes)

    def test_plain_notes_with_times_which_are_not_whole_milliseconds(self):
        reference = [Note(60, 17425.4166, 17425.4166, 18000, 0), Note(62, 7281.8376, 7281.8376, 8000, 0)]
        transcription = [Note(60, 17375.0, 17375.0, 18000, 0), Note(62, 7231.8182, 7231.8182, 8000, 0)]
        f1, precision, recall = multi_pitch_accuracy(reference, transcription, return_f1_detail=True)
        # The first pair is 50.4166 ms apart and the second one 50.0194 ms
        self.assertEqual((precision, recall), (.5, .5))
