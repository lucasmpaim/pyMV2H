"""Tests for the weights of the MV2H score."""

import os
from unittest import TestCase

from pyMV2H.metrics.mv2h import mv2h
from pyMV2H.utils.music import Music
from pyMV2H.utils.pojos import MV2H_WEIGHTS

TRANSCRIPTION_DIR = os.path.join(os.path.dirname(__file__), 'input_files', 'transcription_files')
REFERENCE = os.path.join(TRANSCRIPTION_DIR, 'reference.mid.txt')
TRANSCRIPTION = os.path.join(TRANSCRIPTION_DIR, 'transcription_01.mid.txt')


class TestWeights(TestCase):

    def _score(self, weights):
        return mv2h(Music.from_file(REFERENCE), Music.from_file(TRANSCRIPTION), weights)

    def test_each_weight_is_applied_once(self):
        plain = self._score(MV2H_WEIGHTS())
        doubled = self._score(MV2H_WEIGHTS(multi_pitch=2.))

        self.assertNotEqual(plain.multi_pitch, 1.)
        self.assertEqual(doubled.multi_pitch, 2. * plain.multi_pitch)
        self.assertEqual(doubled.voice, plain.voice)

    def test_scaling_every_weight_keeps_the_score(self):
        plain = self._score(MV2H_WEIGHTS())
        scaled = self._score(MV2H_WEIGHTS(*[3.] * 5))
        self.assertAlmostEqual(scaled.mv2h, plain.mv2h)
