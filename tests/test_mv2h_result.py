"""Tests for the MV2H result object."""

from unittest import TestCase

from pyMV2H.utils.mv2h import MV2H


class TestMV2HResult(TestCase):

    def test_orders_by_the_overall_score(self):
        self.assertGreater(MV2H(1., 1., 1., 1., 1.), MV2H(1., 1., 1., 1., .5))
        self.assertLess(MV2H(0., 0., 0., 0., 0.), MV2H(.1, 0., 0., 0., 0.))

    def test_ties_are_broken_by_multi_pitch_first(self):
        # Same overall score
        better_pitch = MV2H(multi_pitch=1., voice=.5, harmony=1., meter=1., note_value=1.)
        better_voice = MV2H(multi_pitch=.5, voice=1., harmony=1., meter=1., note_value=1.)
        self.assertEqual(better_pitch.mv2h, better_voice.mv2h)
        self.assertGreater(better_pitch, better_voice)
        self.assertLessEqual(better_voice, better_pitch)
        self.assertEqual(max(better_voice, better_pitch), better_pitch)

    def test_equal_scores_are_equal(self):
        self.assertEqual(MV2H(1., .5, 1., .25, 1.), MV2H(1., .5, 1., .25, 1.))
        self.assertNotEqual(MV2H(1., .5, 1., .25, 1.), MV2H(1., .5, 1., .25, 0.))

    def test_str_has_one_line_per_score(self):
        lines = [line.split(':')[0] for line in str(MV2H(1., 1., 1., 1., 1.)).splitlines() if line.strip()]
        self.assertEqual(lines, ['Multi-pitch', 'Voice', 'Meter', 'Value', 'Harmony', 'MV2H', 'WEIGHTS'])

    def test_repr_shows_the_scores(self):
        self.assertTrue(repr(MV2H(1., .5, 1., 1., 1.)).startswith('MV2H(multi_pitch=1.0, voice=0.5, '))
