"""The metrics must be recomputed on every call: no stale scores, no skipped side effects."""

import os
import tempfile
from unittest import TestCase

from pyMV2H.metrics.multi_pitch import multi_pitch_accuracy
from pyMV2H.utils.music import Music

TRANSCRIPTION_DIR = os.path.join(os.path.dirname(__file__), 'input_files', 'transcription_files')
REFERENCE = os.path.join(TRANSCRIPTION_DIR, 'reference.mid.txt')


class TestMetricsAreNotCached(TestCase):

    def test_details_file_is_written_on_every_call(self):
        music = Music.from_file(REFERENCE)

        handle, path = tempfile.mkstemp(suffix='.mv2h')
        os.close(handle)
        try:
            for _ in range(2):
                multi_pitch_accuracy(
                    music.notes, music.notes,
                    details_line_prefix='reference', export_details_in_file=path
                )
            with open(path) as file:
                self.assertEqual(len(file.readlines()), 2 * len(music.notes))
        finally:
            os.remove(path)
