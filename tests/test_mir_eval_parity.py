"""
The F1 score of the notes must be the one of mir_eval, the reference implementation of the
transcription metrics (https://github.com/mir-evaluation/mir_eval).

mir_eval is only needed for these tests: they are skipped when it is not installed.
"""

import glob
import itertools
import os
import random
import shutil
import tempfile
from unittest import TestCase

import pytest

import pyMV2H
from pyMV2H.metrics.multi_pitch import multi_pitch_accuracy
from pyMV2H.utils.matches import _first_free_matches, match_notes
from pyMV2H.utils.music import Music
from pyMV2H.utils.types import Note, TimeFromSeconds

from .test_exact_times import write_ticks
from .test_frame_size import write_midi

np = pytest.importorskip('numpy')
mir_eval = pytest.importorskip('mir_eval')

TRANSCRIPTION_DIR = os.path.join(os.path.dirname(__file__), 'input_files', 'transcription_files')

# (onset tolerance, offset tolerance, offset ratio), the tolerances in milliseconds and the ratio as a part
# of the duration of the reference note. Without offset tolerance and ratio the offsets are not compared.
TOLERANCES = [
    (50, None, None),
    # The default of mir_eval: the offset within 50 ms or 20% of the duration, whichever is larger
    (50, None, 0.2),
    (50, 50, None),
    (30, None, None),
    (50, 20, 0.5),
    (50, 100, None),
    (20, 20, None),
]


def mir_eval_score(reference: list, transcription: list, onset_tolerance, offset_tolerance, offset_ratio) -> tuple:
    """
    F1, precision and recall as mir_eval computes them, for notes with times in milliseconds.
    """
    if len(reference) == 0 or len(transcription) == 0:
        return 0., 0., 0.

    def intervals(notes):
        # mir_eval does not take a note without duration
        return np.array([[note.onset / 1000, max(note.score_offset, note.onset + 1) / 1000] for note in notes])

    def frequencies(notes):
        return np.array([440. * 2 ** ((note.pitch - 69) / 12) for note in notes])

    if offset_tolerance is None and offset_ratio is None:
        offsets = dict(offset_ratio=None)
    elif offset_ratio is None:
        # A fixed tolerance: no part of it comes from the duration of the note
        offsets = dict(offset_ratio=0., offset_min_tolerance=offset_tolerance / 1000)
    elif offset_tolerance is None:
        # Only the ratio: the smallest tolerance is the one of mir_eval
        offsets = dict(offset_ratio=offset_ratio)
    else:
        offsets = dict(offset_ratio=offset_ratio, offset_min_tolerance=offset_tolerance / 1000)

    precision, recall, f1, _ = mir_eval.transcription.precision_recall_f1_overlap(
        intervals(reference), frequencies(reference), intervals(transcription), frequencies(transcription),
        onset_tolerance=onset_tolerance / 1000, pitch_tolerance=1., **offsets
    )
    return f1, precision, recall


def random_piece(generator: random.Random) -> tuple:
    """
    A reference with a few pitches (so that many notes compete for the same match) and a transcription
    of it with drifted onsets and offsets, missing notes and repeated notes. Some notes are long, and their
    offsets drift by a part of their duration, for the tolerances which depend on it.
    """
    reference = list()
    for _ in range(generator.randint(1, 30)):
        onset = generator.randrange(200, 1500, 7)
        duration = generator.choice([40, 80, 130, 250, 600, 1500, 3000])
        reference.append(Note(generator.randint(60, 62), onset, onset, onset + duration, 0))

    transcription = list()
    for note in generator.choices(reference, k=generator.randint(1, len(reference) + 3)):
        onset = note.onset + generator.randint(-70, 70)
        duration = note.score_offset - note.onset
        drift = generator.randint(-70, 70) + round(duration * generator.choice([0, 0, -.3, -.15, .15, .3, .6]))
        offset = max(onset + 1, note.score_offset + drift)
        transcription.append(Note(note.pitch, onset, onset, offset, 0))

    return Music([], [], reference, []).notes, Music([], [], transcription, []).notes


def _first_free_only(reference: list, transcription: list) -> dict:
    """The matches when each transcription note just takes the first free reference note."""
    indexes_by_pitch: dict = dict()
    for index, note in enumerate(reference):
        indexes_by_pitch.setdefault(note.pitch, []).append(index)
    return _first_free_matches(reference, transcription, indexes_by_pitch, 50)


class TestMirEvalParity(TestCase):

    def assert_same_score(self, reference, transcription, onset_tolerance, offset_tolerance, offset_ratio):
        score = multi_pitch_accuracy(
            reference, transcription, return_f1_detail=True,
            onset_tolerance=onset_tolerance, offset_tolerance=offset_tolerance, offset_ratio=offset_ratio
        )
        expected = mir_eval_score(reference, transcription, onset_tolerance, offset_tolerance, offset_ratio)
        for name, ours, theirs in zip(('f1', 'precision', 'recall'), score, expected):
            self.assertAlmostEqual(ours, theirs, places=12, msg=name)

    def test_test_files(self):
        files = sorted(glob.glob(os.path.join(TRANSCRIPTION_DIR, '*.mid.txt')))
        notes = {os.path.basename(file): Music.from_file(file).notes for file in files}
        self.assertGreater(len(notes), 1)

        for tolerances in TOLERANCES:
            for reference, transcription in itertools.product(notes, notes):
                with self.subTest(reference=reference, transcription=transcription, tolerances=tolerances):
                    self.assert_same_score(notes[reference], notes[transcription], *tolerances)

    def test_random_pieces(self):
        generator = random.Random(2024)
        for piece in range(300):
            reference, transcription = random_piece(generator)
            for tolerances in TOLERANCES[:5]:
                with self.subTest(piece=piece, tolerances=tolerances):
                    self.assert_same_score(reference, transcription, *tolerances)

    def test_pieces_on_a_grid_of_frames(self):
        # The notes of a model which works on frames of 32 ms: every time is a multiple of 32, so the end of
        # a note is often off by exactly its tolerance (64 ms for a note of 320 ms and a ratio of 0.2).
        # The score must still be the one of mir_eval, which computes those cases in floating point seconds.
        generator = random.Random(7)
        frame = 32
        for piece in range(200):
            reference, transcription = list(), list()
            for _ in range(generator.randint(20, 60)):
                onset = generator.randrange(2, 600) * frame
                offset = onset + generator.choice([2, 3, 4, 5, 8, 10, 15, 20, 30, 40]) * frame
                reference.append(Note(generator.randint(48, 72), onset, onset, offset, 0))
                if generator.random() < .9:
                    onset += generator.choice([-1, 0, 0, 0, 1]) * frame
                    offset += generator.choice([-6, -4, -3, -2, -1, 0, 0, 0, 1, 2, 3, 4, 6]) * frame
                    transcription.append(Note(reference[-1].pitch, onset, onset, max(onset + frame, offset), 0))

            reference = Music([], [], reference, []).notes
            transcription = Music([], [], transcription, []).notes
            for tolerances in [(50, None, 0.2), (50, 32, 0.1)]:
                with self.subTest(piece=piece, tolerances=tolerances):
                    self.assert_same_score(reference, transcription, *tolerances)

    def test_one_note_on_and_around_each_tolerance(self):
        # Every decision at the edge of a tolerance, one note at a time: a note which is off by exactly the
        # tolerance, by one millisecond less and by one more, early and late, at many places in time.
        frame = 32
        onsets = range(0, 40 * frame, frame)
        durations = [64, 160, 250, 256, 320, 480, 640, 960, 1600, 3200]
        # What mir_eval said for the notes which are off by exactly a tolerance over 50 ms
        on_the_ratio = set()

        for duration, onset in itertools.product(durations, onsets):
            reference = [Note(60, onset, onset, onset + duration, 0)]
            ratio_tolerance = max(50, round(0.2 * duration))
            edges = [
                # (onset error, offset error, tolerances)
                *((error, 0, (50, None, None)) for error in (49, 50, 51)),
                *((error, 0, (50, None, 0.2)) for error in (49, 50, 51)),
                *((0, error, (50, 50, None)) for error in (49, 50, 51)),
                *((0, ratio_tolerance + step, (50, None, 0.2)) for step in (-1, 0, 1)),
                *((0, max(20, round(0.1 * duration)) + step, (50, 20, 0.1)) for step in (-1, 0, 1)),
            ]
            for (onset_error, offset_error, tolerances), sign in itertools.product(edges, (-1, 1)):
                start, end = onset + sign * onset_error, onset + duration + sign * offset_error
                if start < 0 or end <= start:
                    continue
                transcription = [Note(60, start, start, end, 0)]
                with self.subTest(duration=duration, onset=onset, onset_error=sign * onset_error,
                                  offset_error=sign * offset_error, tolerances=tolerances):
                    self.assert_same_score(reference, transcription, *tolerances)
                if tolerances == (50, None, 0.2) and offset_error == ratio_tolerance > 50:
                    on_the_ratio.add(mir_eval_score(reference, transcription, *tolerances)[0])

        # mir_eval takes some of them and not others: both cases were compared
        self.assertEqual(on_the_ratio, {0., 1.})

    def test_pieces_on_a_grid_of_frames_through_midi_files(self):
        # The whole way of a transcription: the notes of a model on frames of 32 ms, written to a MIDI file at
        # 480 ticks per beat (where a frame is 30.72 ticks), read back and scored. With the size of the frame
        # the score must be the one mir_eval gives for the notes the model wrote, as if no file was between.
        generator = random.Random(11)
        frame = 32
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        reference_midi, transcription_midi = os.path.join(folder, 'reference.mid'), os.path.join(folder, 'model.mid')
        changed_by_the_file = 0

        for piece in range(60):
            reference, transcription = list(), list()
            for pitch in range(48, 60):
                start = generator.randrange(2, 30)
                for _ in range(generator.randint(3, 12)):
                    length = generator.choice([2, 3, 4, 5, 8, 10, 15, 20, 30])
                    reference.append(Note(pitch, start * frame, start * frame, (start + length) * frame, 0))
                    if generator.random() < .9:
                        onset = start + generator.choice([-1, 0, 0, 0, 1])
                        offset = max(onset + 1, start + length + generator.choice([-6, -4, -3, -2, -1, 0, 0, 1, 2, 3, 4, 6]))
                        transcription.append(Note(pitch, onset * frame, onset * frame, offset * frame, 0))
                    # Far enough for two notes of a pitch not to touch, in either piece
                    start += length + 10
            write_midi(reference_midi, reference)
            write_midi(transcription_midi, transcription)

            reference = Music([], [], reference, []).notes
            transcription = Music([], [], transcription, []).notes
            expected = mir_eval_score(reference, transcription, 50, None, 0.2)

            with self.subTest(piece=piece):
                reference_music = Music.from_file(reference_midi).quantized(frame)
                self.assertEqual(reference_music.notes, reference)
                score = pyMV2H.note_f1(
                    reference_music, transcription_midi, offset_ratio=0.2, transcription_frame_size=frame
                )
                for name, ours, theirs in zip(('f1', 'precision', 'recall'), score, expected):
                    self.assertAlmostEqual(ours, theirs, places=12, msg=name)

            as_read = pyMV2H.note_f1(reference_midi, transcription_midi, offset_ratio=0.2)
            changed_by_the_file += abs(as_read.f1 - expected[0]) > 1e-12

        # Without the size of the frame, some of these scores are not the ones of mir_eval
        self.assertGreater(changed_by_the_file, 0)

    def test_exact_times_of_midi_files(self):
        # What a user of mir_eval does: read two MIDI files with pretty_midi, which gives the time of each
        # tick in seconds, and give those seconds to mir_eval. note_f1 must give the same numbers from the
        # same files, for times which are not whole milliseconds: at 480 ticks per beat a tick is 1.0417 ms.
        # The seconds are computed here as pretty_midi computes them, and not taken from pyMV2H.
        generator = random.Random(5)
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        reference_midi, transcription_midi = os.path.join(folder, 'reference.mid'), os.path.join(folder, 'model.mid')
        changed_by_rounding = 0

        def seconds(notes, scale):
            intervals = np.array([[scale * start, scale * end] for _, start, end in notes])
            return intervals, np.array([440. * 2 ** ((pitch - 69) / 12) for pitch, _, _ in notes])

        resolutions = [(480, 500_000), (500, 500_000), (220, 500_000), (960, 600_000), (384, 461_538)]
        for (ticks_per_beat, tempo), piece in itertools.product(resolutions, range(12)):
            scale = 60.0 / ((6e7 / tempo) * ticks_per_beat)
            fifty = round(0.05 / scale)
            reference, transcription = list(), list()
            for pitch in range(48, 60):
                start = generator.randrange(200, 2000)
                for _ in range(generator.randint(3, 10)):
                    # Durations of which 20% is a whole number of ticks, so that an end can be off by exactly that
                    length = 5 * generator.randrange(40, 700)
                    reference.append((pitch, start, start + length))
                    if generator.random() < .9:
                        onset = start + generator.choice([0, 0, 3, -3, fifty - 1, fifty, fifty + 1, -fifty, -fifty - 1])
                        offset_error = generator.choice([0, 0, 7, -7, fifty, -fifty, fifty + 1, length // 5, -(length // 5),
                                                         length // 5 + 1, length // 5 - 1])
                        transcription.append((pitch, onset, max(onset + 1, start + length + offset_error)))
                    start += 2 * length + 4 * fifty
            write_ticks(reference_midi, reference, ticks_per_beat, tempo)
            write_ticks(transcription_midi, transcription, ticks_per_beat, tempo)

            for options, mir_eval_options in (
                (dict(), dict(offset_ratio=None)),
                (dict(offset_ratio=0.2), dict()),
                (dict(offset_tolerance=50), dict(offset_ratio=0., offset_min_tolerance=0.05)),
            ):
                precision, recall, f1, _ = mir_eval.transcription.precision_recall_f1_overlap(
                    *seconds(reference, scale), *seconds(transcription, scale),
                    onset_tolerance=0.05, pitch_tolerance=1., **mir_eval_options
                )
                score = pyMV2H.note_f1(reference_midi, transcription_midi, **options)
                with self.subTest(ticks_per_beat=ticks_per_beat, tempo=tempo, piece=piece, options=options):
                    for name, ours, theirs in zip(('f1', 'precision', 'recall'), score, (f1, precision, recall)):
                        self.assertAlmostEqual(ours, theirs, places=12, msg=name)

                rounded = pyMV2H.note_f1(
                    Music.from_file(reference_midi, round_times=True),
                    Music.from_file(transcription_midi, round_times=True), **options
                )
                changed_by_rounding += abs(rounded.f1 - f1) > 1e-12

        # With the times rounded to milliseconds, some of these scores are not the ones of mir_eval
        self.assertGreater(changed_by_rounding, 0)

    def test_one_note_off_by_exactly_its_tolerance_on_the_ticks_of_a_file(self):
        # The notes a MIDI file of 500 or 220 ticks per beat gives: their times are seconds computed from
        # ticks, and they do not all come back from milliseconds ((s * 1000) / 1000 is not always s). For a
        # note which ends exactly 20% of its duration late, mir_eval's answer depends on that last bit, so
        # it must be computed from the seconds the times came from.
        answers = set()
        for ticks_per_beat, durations in ((500, (320, 640, 1600)), (220, (220, 440, 880))):
            scale = 60.0 / ((6e7 / 500_000) * ticks_per_beat)
            for duration, onset in itertools.product(durations, range(0, 60_000, 97)):
                late = duration // 5
                if scale * late <= 0.05:
                    continue
                ticks = {'reference': (onset, onset + duration), 'transcription': (onset, onset + duration + late)}
                notes = {
                    name: [Note(60, TimeFromSeconds(scale * start), TimeFromSeconds(scale * start),
                                TimeFromSeconds(scale * end), 0)]
                    for name, (start, end) in ticks.items()
                }
                intervals = {name: np.array([[scale * start, scale * end]]) for name, (start, end) in ticks.items()}
                pitch = np.array([440.])
                _, _, expected, _ = mir_eval.transcription.precision_recall_f1_overlap(
                    intervals['reference'], pitch, intervals['transcription'], pitch
                )
                answers.add(expected)
                with self.subTest(ticks_per_beat=ticks_per_beat, duration=duration, onset=onset):
                    score = multi_pitch_accuracy(notes['reference'], notes['transcription'], offset_ratio=0.2)
                    self.assertEqual(score, expected)

        # mir_eval takes some of them and not others
        self.assertEqual(answers, {0., 1.})

    def test_notes_in_any_order(self):
        # mir_eval does not care for the order of the notes. Taking the first free note does, so when the
        # notes are not in the order of their onsets the matching has to be completed.
        generator = random.Random(3)
        completed = 0
        for piece in range(300):
            reference, transcription = random_piece(generator)
            reference, transcription = list(reference), list(transcription)
            generator.shuffle(reference)
            generator.shuffle(transcription)
            for tolerances in TOLERANCES[:3]:
                with self.subTest(piece=piece, tolerances=tolerances):
                    self.assert_same_score(reference, transcription, *tolerances)

            in_order = multi_pitch_accuracy(sorted(reference), sorted(transcription))
            self.assertAlmostEqual(multi_pitch_accuracy(reference, transcription), in_order, places=12)
            completed += len(_first_free_only(reference, transcription)) < len(match_notes(reference, transcription)[0])

        # Some of these pieces did need it
        self.assertGreater(completed, 0)

    def test_mv2h_multi_pitch_is_the_onset_only_f1(self):
        from pyMV2H.metrics.mv2h import mv2h

        reference = Music.from_file(os.path.join(TRANSCRIPTION_DIR, 'reference.mid.txt'))
        transcription = Music.from_file(os.path.join(TRANSCRIPTION_DIR, 'transcription_01.mid.txt'))
        expected, _, _ = mir_eval_score(reference.notes, transcription.notes, 50, None, None)
        self.assertAlmostEqual(mv2h(reference, transcription).multi_pitch, expected, places=12)
