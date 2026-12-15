"""
The F1 score of the notes must be the one of mir_eval, the reference implementation of the
transcription metrics (https://github.com/mir-evaluation/mir_eval).

mir_eval is only needed for these tests: they are skipped when it is not installed.
"""

import glob
import itertools
import os
import random
from unittest import TestCase

import pytest

from pyMV2H.metrics.multi_pitch import multi_pitch_accuracy
from pyMV2H.utils.music import Music
from pyMV2H.utils.types import Note

np = pytest.importorskip('numpy')
mir_eval = pytest.importorskip('mir_eval')

TRANSCRIPTION_DIR = os.path.join(os.path.dirname(__file__), 'input_files', 'transcription_files')

# (onset tolerance, offset tolerance) in milliseconds. None: the offsets are not compared.
TOLERANCES = [(50, None), (50, 50), (30, None), (50, 100), (20, 20)]


def mir_eval_score(reference: list, transcription: list, onset_tolerance, offset_tolerance) -> tuple:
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

    if offset_tolerance is None:
        offsets = dict(offset_ratio=None)
    else:
        # A fixed tolerance: no part of it comes from the duration of the note
        offsets = dict(offset_ratio=0., offset_min_tolerance=offset_tolerance / 1000)

    precision, recall, f1, _ = mir_eval.transcription.precision_recall_f1_overlap(
        intervals(reference), frequencies(reference), intervals(transcription), frequencies(transcription),
        onset_tolerance=onset_tolerance / 1000, pitch_tolerance=1., **offsets
    )
    return f1, precision, recall


def random_piece(generator: random.Random) -> tuple:
    """
    A reference with a few pitches (so that many notes compete for the same match) and a transcription
    of it with drifted onsets and offsets, missing notes and repeated notes.
    """
    reference = list()
    for _ in range(generator.randint(1, 30)):
        onset = generator.randrange(200, 1500, 7)
        reference.append(Note(generator.randint(60, 62), onset, onset, onset + generator.choice([40, 80, 130, 250]), 0))

    transcription = list()
    for note in generator.choices(reference, k=generator.randint(1, len(reference) + 3)):
        onset = note.onset + generator.randint(-70, 70)
        offset = max(onset + 1, note.score_offset + generator.randint(-70, 70))
        transcription.append(Note(note.pitch, onset, onset, offset, 0))

    return Music([], [], reference, []).notes, Music([], [], transcription, []).notes


class TestMirEvalParity(TestCase):

    def assert_same_score(self, reference, transcription, onset_tolerance, offset_tolerance):
        score = multi_pitch_accuracy(
            reference, transcription, return_f1_detail=True,
            onset_tolerance=onset_tolerance, offset_tolerance=offset_tolerance
        )
        expected = mir_eval_score(reference, transcription, onset_tolerance, offset_tolerance)
        for name, ours, theirs in zip(('f1', 'precision', 'recall'), score, expected):
            self.assertAlmostEqual(ours, theirs, places=12, msg=name)

    def test_test_files(self):
        files = sorted(glob.glob(os.path.join(TRANSCRIPTION_DIR, '*.mid.txt')))
        notes = {os.path.basename(file): Music.from_file(file).notes for file in files}
        self.assertGreater(len(notes), 1)

        for onset_tolerance, offset_tolerance in TOLERANCES:
            for reference, transcription in itertools.product(notes, notes):
                with self.subTest(reference=reference, transcription=transcription,
                                  onset_tolerance=onset_tolerance, offset_tolerance=offset_tolerance):
                    self.assert_same_score(notes[reference], notes[transcription], onset_tolerance, offset_tolerance)

    def test_random_pieces(self):
        generator = random.Random(2024)
        for piece in range(300):
            reference, transcription = random_piece(generator)
            for onset_tolerance, offset_tolerance in TOLERANCES[:3]:
                with self.subTest(piece=piece, onset_tolerance=onset_tolerance, offset_tolerance=offset_tolerance):
                    self.assert_same_score(reference, transcription, onset_tolerance, offset_tolerance)

    def test_mv2h_multi_pitch_is_the_onset_only_f1(self):
        from pyMV2H.metrics.mv2h import mv2h

        reference = Music.from_file(os.path.join(TRANSCRIPTION_DIR, 'reference.mid.txt'))
        transcription = Music.from_file(os.path.join(TRANSCRIPTION_DIR, 'transcription_01.mid.txt'))
        expected, _, _ = mir_eval_score(reference.notes, transcription.notes, 50, None)
        self.assertAlmostEqual(mv2h(reference, transcription).multi_pitch, expected, places=12)
