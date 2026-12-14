"""Tests for the DTW insertion/deletion penalty (`-p`)."""

import os
from subprocess import PIPE, run
from unittest import TestCase

from pyMV2H.utils import algorithm_config
from pyMV2H.utils.align_files import _get_align_matrix
from pyMV2H.utils.music import Music
from pyMV2H.utils.types import Note

TRANSCRIPTION_DIR = os.path.join(os.path.dirname(__file__), 'input_files', 'transcription_files')


def _music(pitches):
    return Music([], [], [Note(pitch, i * 1000, i * 1000, i * 1000 + 500, 0) for i, pitch in enumerate(pitches)], [])


class TestAlignPenalty(TestCase):

    def setUp(self):
        self._penalty = algorithm_config.NON_ALIGNMENT_PENALTY

    def tearDown(self):
        algorithm_config.NON_ALIGNMENT_PENALTY = self._penalty

    def _final_cell(self, penalty):
        algorithm_config.NON_ALIGNMENT_PENALTY = penalty
        # The transcription is the reference shifted by one note. Pairing every note
        # with a wrong one costs 3; skipping a note on each side to pair the two
        # right ones costs 1 + 2 * penalty. They tie at the default penalty of 1.
        matrix = _get_align_matrix(_music([60, 62, 64]), _music([62, 64, 66]))
        return matrix[-1][-1]

    def test_penalty_changes_the_alignment(self):
        self.assertEqual(self._final_cell(.5), [1])
        self.assertEqual(self._final_cell(1.), [1, 0])
        self.assertEqual(self._final_cell(2.), [0])

    def test_cli_accepts_a_penalty_value(self):
        file = os.path.join(TRANSCRIPTION_DIR, 'Bach-846p-orig.mid.txt')
        result = run(['pyMV2H', 'compare_files', '-g', file, '-t', file, '-a', '-p', '2.35'],
                     stdout=PIPE, stderr=PIPE, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertIn('MV2H:', result.stdout.decode())
