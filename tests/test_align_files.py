"""Tests for the alignment of a transcription with its reference."""

import contextlib
import io
from unittest import TestCase

from pyMV2H.utils.align_files import align_files
from pyMV2H.utils.alignment_node import AlignmentNode
from pyMV2H.utils.music import Music
from pyMV2H.utils.types import Note


def _music(onsets):
    return Music([], [], [Note(60 + i % 12, on, on, on + 90, 0) for i, on in enumerate(onsets)], [])


def _align(reference, transcription):
    # Hide the progress bar
    with contextlib.redirect_stderr(io.StringIO()):
        return align_files(reference, transcription)


class TestAlignFiles(TestCase):

    def test_aligns_a_slower_transcription(self):
        reference = _music([100 * i for i in range(20)])
        transcription = _music([500 + 150 * i for i in range(20)])
        aligned, result = _align(reference, transcription)
        self.assertEqual([note.on for note in aligned.notes], [note.on for note in reference.notes])
        self.assertEqual(result.multi_pitch, 1.)

    def test_aligns_pieces_longer_than_the_recursion_limit(self):
        onsets = [100 * i for i in range(1500)]
        aligned, result = _align(_music(onsets), _music(onsets))
        self.assertEqual(len(aligned.notes), 1500)
        self.assertEqual(result.multi_pitch, 1.)


class TestAlignmentNode(TestCase):

    def test_enumerates_every_alignment(self):
        start = [AlignmentNode([], 0), AlignmentNode([], -1)]
        end = AlignmentNode([AlignmentNode(start, 1), AlignmentNode(start, -1)], 2)
        self.assertEqual(end.count, 4)
        self.assertEqual(
            [end.get_alignment(index) for index in range(4)],
            [[0, 1, 2], [-1, 1, 2], [0, -1, 2], [-1, -1, 2]]
        )
        with self.assertRaises(IndexError):
            end.get_alignment(4)
