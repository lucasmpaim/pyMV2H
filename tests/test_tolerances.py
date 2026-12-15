"""Tests for changing the tolerances of the scores."""

from unittest import TestCase

from pyMV2H.metrics.meter import meter_score
from pyMV2H.metrics.multi_pitch import multi_pitch_accuracy
from pyMV2H.metrics.mv2h import mv2h
from pyMV2H.utils import algorithm_config
from pyMV2H.utils.music import Music
from pyMV2H.utils.types import Hierarchy, Note, Tatum

NAMES = ('ONSET_DELTA', 'GROUPING_EPSILON', 'DURATION_DELTA')


class TestTolerances(TestCase):

    def setUp(self):
        saved = {name: getattr(algorithm_config, name) for name in NAMES}
        self.addCleanup(lambda: [setattr(algorithm_config, name, value) for name, value in saved.items()])

    def test_values_of_the_original(self):
        self.assertEqual(algorithm_config.ONSET_DELTA, 50)
        self.assertEqual(algorithm_config.GROUPING_EPSILON, 50)
        self.assertEqual(algorithm_config.DURATION_DELTA, 100)

    def test_onset_tolerance_of_every_score(self):
        reference = Music([], [], [Note(60, 0, 0, 500, 0)], [])
        transcription = Music([], [], [Note(60, 80, 80, 580, 0)], [])
        self.assertEqual(mv2h(reference, transcription).multi_pitch, 0.)

        algorithm_config.ONSET_DELTA = 80
        result = mv2h(reference, transcription)
        self.assertEqual((result.multi_pitch, result.note_value), (1., 1.))
        self.assertEqual(multi_pitch_accuracy(reference.notes, transcription.notes), 1.)
        # A tolerance given to the function still comes first
        self.assertEqual(multi_pitch_accuracy(reference.notes, transcription.notes, onset_tolerance=50), 0.)

    def test_duration_tolerance(self):
        reference = Music([], [], [Note(60, 0, 0, 500, 0)], [])
        transcription = Music([], [], [Note(60, 0, 0, 750, 0)], [])
        self.assertEqual(mv2h(reference, transcription).note_value, .5)
        algorithm_config.DURATION_DELTA = 250
        self.assertEqual(mv2h(reference, transcription).note_value, 1.)

    def test_grouping_tolerance(self):
        hierarchy = [Hierarchy(2, 2, 1, 0, 0)]
        reference = Music([Tatum(250 * i) for i in range(9)], [], [], hierarchy)
        transcription = Music([Tatum(250 * i + 70) for i in range(9)], [], [], hierarchy)
        self.assertEqual(meter_score(reference, transcription), 0.)
        algorithm_config.GROUPING_EPSILON = 70
        self.assertEqual(meter_score(reference, transcription), 1.)
