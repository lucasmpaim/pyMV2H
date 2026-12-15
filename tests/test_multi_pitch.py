"""Tests for the multi-pitch accuracy: the F1 score of the notes."""

import os
import tempfile
from unittest import TestCase

from pyMV2H.metrics.multi_pitch import multi_pitch_accuracy
from pyMV2H.utils.matches import match_notes
from pyMV2H.utils.types import Note


def note(pitch, onset, offset):
    return Note(pitch, onset, onset, offset, 0)


class TestOnset(TestCase):

    def test_onset_inside_the_tolerance_is_right(self):
        reference = [note(60, 1000, 1500)]
        for onset in (950, 1000, 1050):
            self.assertEqual(multi_pitch_accuracy(reference, [note(60, onset, 1500)]), 1., onset)
        for onset in (949, 1051):
            self.assertEqual(multi_pitch_accuracy(reference, [note(60, onset, 1500)]), 0., onset)

    def test_onset_tolerance_can_be_changed(self):
        reference, transcription = [note(60, 1000, 1500)], [note(60, 1080, 1500)]
        self.assertEqual(multi_pitch_accuracy(reference, transcription), 0.)
        self.assertEqual(multi_pitch_accuracy(reference, transcription, onset_tolerance=80), 1.)
        self.assertEqual(multi_pitch_accuracy(reference, transcription, onset_tolerance=79), 0.)

    def test_another_pitch_is_wrong(self):
        self.assertEqual(multi_pitch_accuracy([note(60, 0, 500)], [note(61, 0, 500)]), 0.)

    def test_offset_is_not_compared_by_default(self):
        self.assertEqual(multi_pitch_accuracy([note(60, 0, 500)], [note(60, 0, 5000)]), 1.)


class TestOffset(TestCase):

    def test_offset_inside_the_tolerance_is_right(self):
        reference = [note(60, 1000, 1500)]
        for offset in (1450, 1500, 1550):
            score = multi_pitch_accuracy(reference, [note(60, 1000, offset)], offset_tolerance=50)
            self.assertEqual(score, 1., offset)
        for offset in (1449, 1551, 5000):
            score = multi_pitch_accuracy(reference, [note(60, 1000, offset)], offset_tolerance=50)
            self.assertEqual(score, 0., offset)

    def test_onset_and_offset_must_both_be_right(self):
        reference = [note(60, 1000, 1500)]
        both_drift = [note(60, 1050, 1450)]
        late_onset = [note(60, 1051, 1500)]
        self.assertEqual(multi_pitch_accuracy(reference, both_drift, offset_tolerance=50), 1.)
        self.assertEqual(multi_pitch_accuracy(reference, late_onset, offset_tolerance=50), 0.)

    def test_each_tolerance_has_its_own_value(self):
        reference, transcription = [note(60, 1000, 1500)], [note(60, 1020, 1580)]
        self.assertEqual(multi_pitch_accuracy(reference, transcription, offset_tolerance=50), 0.)
        self.assertEqual(multi_pitch_accuracy(reference, transcription, offset_tolerance=80), 1.)
        self.assertEqual(multi_pitch_accuracy(reference, transcription, onset_tolerance=10, offset_tolerance=80), 0.)

    def test_finds_every_possible_match(self):
        # The first transcription note fits both reference notes and the second one only the first:
        # giving the first reference note to the first transcription note would leave the second without.
        reference = [note(60, 0, 500), note(60, 40, 540)]
        transcription = [note(60, 20, 520), note(60, 30, 460)]
        matches, unmatched_reference, unmatched_transcription = match_notes(
            reference, transcription, offset_tolerance=50
        )
        self.assertEqual(matches, [(transcription[0], reference[1]), (transcription[1], reference[0])])
        self.assertEqual(unmatched_reference, [])
        self.assertEqual(unmatched_transcription, [])
        self.assertEqual(multi_pitch_accuracy(reference, transcription, offset_tolerance=50), 1.)

    def test_long_chain_of_notes_to_rearrange(self):
        # Each transcription note fits its own reference note and the one after it, and they are given
        # so that every note but the last has to change its match.
        reference = [note(60, 40 * i, 40 * i + 300) for i in range(400)]
        transcription = [note(60, 40 * i + 20, 40 * i + 320) for i in reversed(range(400))]
        transcription.append(note(60, -30, 270))
        self.assertEqual(multi_pitch_accuracy(reference, transcription, offset_tolerance=50), 400 / 400.5)


class TestOffsetRatio(TestCase):
    """The offset tolerance as a part of the duration of the reference note: the rule of mir_eval."""

    def test_long_note_has_a_larger_tolerance(self):
        # 20% of 2 seconds is 400 ms
        reference = [note(60, 0, 2000)]
        self.assertEqual(multi_pitch_accuracy(reference, [note(60, 0, 2390)], offset_ratio=0.2), 1.)
        self.assertEqual(multi_pitch_accuracy(reference, [note(60, 0, 1610)], offset_ratio=0.2), 1.)
        self.assertEqual(multi_pitch_accuracy(reference, [note(60, 0, 2410)], offset_ratio=0.2), 0.)
        # A fixed tolerance of 50 ms does not accept them
        self.assertEqual(multi_pitch_accuracy(reference, [note(60, 0, 2390)], offset_tolerance=50), 0.)

    def test_short_note_keeps_50_ms(self):
        # 20% of 100 ms is 20 ms: the tolerance is 50 ms, the smallest one
        reference = [note(60, 0, 100)]
        self.assertEqual(multi_pitch_accuracy(reference, [note(60, 0, 150)], offset_ratio=0.2), 1.)
        self.assertEqual(multi_pitch_accuracy(reference, [note(60, 0, 151)], offset_ratio=0.2), 0.)

    def test_the_duration_is_the_one_of_the_reference_note(self):
        long_note, short_note = note(60, 0, 2000), note(60, 0, 1700)
        self.assertEqual(multi_pitch_accuracy([long_note], [short_note], offset_ratio=0.2), 1.)
        # 20% of 1.7 seconds is 340 ms, and the ends are 300 ms apart
        self.assertEqual(multi_pitch_accuracy([short_note], [long_note], offset_ratio=0.2), 1.)
        self.assertEqual(multi_pitch_accuracy([note(60, 0, 1000)], [note(60, 0, 1300)], offset_ratio=0.2), 0.)
        self.assertEqual(multi_pitch_accuracy([note(60, 0, 1300)], [note(60, 0, 1000)], offset_ratio=0.2), 0.)
        self.assertEqual(multi_pitch_accuracy([note(60, 0, 1500)], [note(60, 0, 1200)], offset_ratio=0.2), 1.)
        self.assertEqual(multi_pitch_accuracy([note(60, 0, 1200)], [note(60, 0, 1500)], offset_ratio=0.2), 0.)

    def test_offset_tolerance_is_the_smallest_tolerance(self):
        reference, transcription = [note(60, 0, 100)], [note(60, 0, 140)]
        self.assertEqual(multi_pitch_accuracy(reference, transcription, offset_ratio=0.2), 1.)
        self.assertEqual(multi_pitch_accuracy(reference, transcription, offset_tolerance=30, offset_ratio=0.2), 0.)
        self.assertEqual(multi_pitch_accuracy(reference, transcription, offset_tolerance=30, offset_ratio=0.5), 1.)

    def test_the_onset_is_still_compared(self):
        self.assertEqual(multi_pitch_accuracy([note(60, 0, 2000)], [note(60, 60, 2000)], offset_ratio=0.2), 0.)


class TestBoundaries(TestCase):
    """A note which is off by exactly a tolerance, and by one millisecond less and more, early and late."""

    def assert_matches(self, expected: bool, reference, transcription, **tolerances):
        score = multi_pitch_accuracy([reference], [transcription], **tolerances)
        self.assertEqual(score, 1. if expected else 0., (reference, transcription, tolerances))

    def test_onset(self):
        reference = note(60, 1000, 2000)
        for tolerance, options in ((50, {}), (30, dict(onset_tolerance=30)), (0, dict(onset_tolerance=0))):
            for sign in (-1, 1):
                on_it = note(60, 1000 + sign * tolerance, 2000)
                outside = note(60, 1000 + sign * (tolerance + 1), 2000)
                self.assert_matches(True, reference, on_it, **options)
                self.assert_matches(False, reference, outside, **options)
                if tolerance > 0:
                    inside = note(60, 1000 + sign * (tolerance - 1), 2000)
                    self.assert_matches(True, reference, inside, **options)

    def test_onset_with_every_offset_rule(self):
        reference = note(60, 1000, 2000)
        for options in (dict(offset_tolerance=50), dict(offset_ratio=0.2), dict(offset_tolerance=20, offset_ratio=0.2)):
            for sign in (-1, 1):
                self.assert_matches(True, reference, note(60, 1000 + sign * 50, 2000), **options)
                self.assert_matches(False, reference, note(60, 1000 + sign * 51, 2000), **options)

    def test_fixed_offset(self):
        reference = note(60, 1000, 2000)
        for tolerance in (50, 100, 0):
            for sign in (-1, 1):
                self.assert_matches(True, reference, note(60, 1000, 2000 + sign * tolerance), offset_tolerance=tolerance)
                self.assert_matches(
                    False, reference, note(60, 1000, 2000 + sign * (tolerance + 1)), offset_tolerance=tolerance
                )

    def test_fixed_offset_does_not_grow_with_the_note(self):
        reference = note(60, 0, 10_000)
        self.assert_matches(True, reference, note(60, 0, 10_050), offset_tolerance=50)
        self.assert_matches(False, reference, note(60, 0, 10_051), offset_tolerance=50)

    def test_ratio_of_a_short_note_is_the_smallest_tolerance(self):
        # 20% of 100 ms is 20 ms: the tolerance is 50 ms
        reference = note(60, 1000, 1100)
        for sign in (-1, 1):
            self.assert_matches(True, reference, note(60, 1000, 1100 + sign * 50), offset_ratio=0.2)
            self.assert_matches(False, reference, note(60, 1000, 1100 + sign * 51), offset_ratio=0.2)

    def test_ratio_where_it_meets_the_smallest_tolerance(self):
        # 20% of 250 ms is 50 ms: both tolerances are the same
        reference = note(60, 1000, 1250)
        for sign in (-1, 1):
            self.assert_matches(True, reference, note(60, 1000, 1250 + sign * 50), offset_ratio=0.2)
            self.assert_matches(False, reference, note(60, 1000, 1250 + sign * 51), offset_ratio=0.2)
        # One millisecond longer and the tolerance is over 50 ms
        self.assert_matches(False, note(60, 1000, 1255), note(60, 1000, 1306), offset_ratio=0.2)
        self.assert_matches(True, note(60, 1000, 1260), note(60, 1000, 1311), offset_ratio=0.2)

    def test_ratio_around_the_tolerance_of_a_long_note(self):
        # 20% of 320 ms is 64 ms: one millisecond inside is right and one outside is wrong, wherever the note is
        for onset in range(0, 32 * 50, 32):
            reference = note(60, onset, onset + 320)
            for sign in (-1, 1):
                self.assert_matches(True, reference, note(60, onset, onset + 320 + sign * 63), offset_ratio=0.2)
                self.assert_matches(False, reference, note(60, onset, onset + 320 + sign * 65), offset_ratio=0.2)

    def test_ratio_exactly_on_the_tolerance_of_a_long_note_follows_mir_eval(self):
        # 64 ms off for a tolerance of 64 ms. mir_eval works in seconds: 20% of (0.32 - 0) is 0.064, but
        # 20% of (0.352 - 0.032) is 0.06399999999999999, less than the difference. So the same note is right
        # at one place and wrong at another, and the score must say what mir_eval says.
        for sign in (-1, 1):
            self.assert_matches(True, note(60, 0, 320), note(60, 0, 320 + sign * 64), offset_ratio=0.2)
            self.assert_matches(False, note(60, 32, 352), note(60, 32, 352 + sign * 64), offset_ratio=0.2)

    def test_ratio_with_another_smallest_tolerance(self):
        reference = note(60, 1000, 1100)
        for sign in (-1, 1):
            options = dict(offset_tolerance=30, offset_ratio=0.2)
            self.assert_matches(True, reference, note(60, 1000, 1100 + sign * 30), **options)
            self.assert_matches(False, reference, note(60, 1000, 1100 + sign * 31), **options)

    def test_ratio_without_smallest_tolerance(self):
        # Only the ratio: 20% of 100 ms
        reference = note(60, 1000, 1100)
        options = dict(offset_tolerance=0, offset_ratio=0.2)
        self.assert_matches(True, reference, note(60, 1000, 1119), **options)
        self.assert_matches(False, reference, note(60, 1000, 1121), **options)

    def test_ratio_of_zero_is_a_fixed_tolerance(self):
        reference = note(60, 0, 10_000)
        for offset, expected in ((10_050, True), (10_051, False)):
            self.assert_matches(expected, reference, note(60, 0, offset), offset_tolerance=50, offset_ratio=0.)
            self.assert_matches(expected, reference, note(60, 0, offset), offset_tolerance=50)

    def test_reference_note_without_duration(self):
        reference = note(60, 1000, 1000)
        self.assert_matches(True, reference, note(60, 1000, 1050), offset_ratio=0.2)
        self.assert_matches(False, reference, note(60, 1000, 1051), offset_ratio=0.2)

    def test_the_tolerance_comes_from_the_reference_note_and_not_from_the_transcription(self):
        # 1000 ms against 1210 ms: 210 ms is over 20% of 1000 but under 20% of 1210
        short, long = note(60, 0, 1000), note(60, 0, 1210)
        self.assert_matches(False, short, long, offset_ratio=0.2)
        self.assert_matches(True, long, short, offset_ratio=0.2)


class TestAsManyMatchesAsPossible(TestCase):
    """Only with the onsets too, no note is left out which could have been matched."""

    def test_notes_which_are_not_in_the_order_of_their_onsets(self):
        # The first transcription note fits both reference notes, and the second one only the first of
        # them. Taking the first free note gives that one to the first transcription note.
        reference = [note(60, 40, 500), note(60, 0, 500)]
        transcription = [note(60, 20, 500), note(60, 60, 500)]
        matches, missed, extra = match_notes(reference, transcription)
        self.assertEqual(matches, [(transcription[0], reference[1]), (transcription[1], reference[0])])
        self.assertEqual((missed, extra), ([], []))
        self.assertEqual(multi_pitch_accuracy(reference, transcription), 1.)

    def test_notes_whose_onset_is_not_their_onset_in_the_score(self):
        # A Music orders its notes by their onset in the score, which here is not the order of the onsets
        reference = [Note(60, 40, 0, 500, 0), Note(60, 0, 100, 500, 0)]
        transcription = [Note(60, 20, 0, 500, 0), Note(60, 60, 100, 500, 0)]
        self.assertEqual(multi_pitch_accuracy(reference, transcription), 1.)

    def test_notes_in_order_keep_the_first_free_note(self):
        # Two matchings have two pairs here; the one of the original MV2H is kept
        reference = [note(60, 0, 500), note(60, 40, 500)]
        transcription = [note(60, 10, 500), note(60, 30, 500)]
        matches, _, _ = match_notes(reference, transcription)
        self.assertEqual(matches, [(transcription[0], reference[0]), (transcription[1], reference[1])])

    def test_a_note_which_cannot_be_matched_stays_out(self):
        reference = [note(60, 40, 500), note(60, 0, 500)]
        transcription = [note(60, 20, 500), note(60, 60, 500), note(60, 70, 500), note(62, 0, 500)]
        matches, missed, extra = match_notes(reference, transcription)
        self.assertEqual(len(matches), 2)
        self.assertEqual(missed, [])
        self.assertEqual(len(extra), 2)


class TestCounts(TestCase):

    def test_precision_and_recall(self):
        reference = [note(60, 0, 500), note(62, 0, 500), note(64, 0, 500), note(65, 0, 500)]
        transcription = [note(60, 0, 500), note(62, 0, 500), note(70, 0, 500)]
        f1, precision, recall = multi_pitch_accuracy(reference, transcription, return_f1_detail=True)
        self.assertEqual(precision, 2 / 3)
        self.assertEqual(recall, 2 / 4)
        self.assertAlmostEqual(f1, 2 * (2 / 3) * (2 / 4) / (2 / 3 + 2 / 4))

    def test_a_reference_note_counts_once(self):
        reference = [note(60, 0, 500)]
        transcription = [note(60, 0, 500), note(60, 10, 500)]
        _, precision, recall = multi_pitch_accuracy(reference, transcription, return_f1_detail=True)
        self.assertEqual((precision, recall), (.5, 1.))

    def test_equal_notes_are_all_counted(self):
        reference = [note(60, 0, 500), note(60, 10, 500)]
        transcription = [note(60, 5, 500), note(60, 5, 500)]
        for offset_tolerance in (None, 50):
            score = multi_pitch_accuracy(
                reference, transcription, return_f1_detail=True, offset_tolerance=offset_tolerance
            )
            self.assertEqual(score, (1., 1., 1.))

    def test_no_notes(self):
        self.assertEqual(multi_pitch_accuracy([], []), 0.)
        self.assertEqual(multi_pitch_accuracy([note(60, 0, 500)], []), 0.)
        self.assertEqual(multi_pitch_accuracy([], [note(60, 0, 500)], return_f1_detail=True), (0., 0., 0.))

    def test_match_notes_are_the_reference_note_of_each_right_note(self):
        reference = [note(60, 0, 500), note(62, 0, 500)]
        transcription = [note(60, 30, 400), note(64, 0, 500)]
        score, matches = multi_pitch_accuracy(reference, transcription, return_match_notes=True)
        self.assertEqual(score, .5)
        self.assertEqual(matches, {transcription[0]: reference[0]})

    def test_details_file_follows_the_offset_tolerance(self):
        handle, path = tempfile.mkstemp(suffix='.csv')
        os.close(handle)
        self.addCleanup(os.remove, path)

        reference = [note(60, 0, 500), note(62, 0, 500)]
        transcription = [note(60, 0, 520), note(62, 0, 900)]
        multi_pitch_accuracy(
            reference, transcription, details_line_prefix='piece', export_details_in_file=path, offset_tolerance=50
        )
        with open(path) as file:
            self.assertEqual(file.read().splitlines(), ['piece,60,0,520,tp', 'piece,62,0,500,fn', 'piece,62,0,900,fp'])
