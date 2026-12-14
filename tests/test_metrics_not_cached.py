"""The metrics must be recomputed on every call: no stale scores, no skipped side effects."""

import os
import tempfile
from unittest import TestCase

from pyMV2H.metrics.multi_pitch import multi_pitch_accuracy
from pyMV2H.metrics.voice import voice_score
from pyMV2H.utils.music import Music

TRANSCRIPTION_DIR = os.path.join(os.path.dirname(__file__), 'input_files', 'transcription_files')
REFERENCE = os.path.join(TRANSCRIPTION_DIR, 'reference.mid.txt')
TRANSCRIPTION = os.path.join(TRANSCRIPTION_DIR, 'transcription_01.mid.txt')


class TestMetricsAreNotCached(TestCase):

    def test_details_file_is_written_on_every_call(self):
        music = Music.from_file(REFERENCE)
        music.read_if_needed()

        handle, path = tempfile.mkstemp(suffix='.mv2h')
        os.close(handle)
        try:
            for _ in range(2):
                multi_pitch_accuracy(
                    music.__notes__, music.__notes__,
                    details_line_prefix='reference', export_details_in_file=path
                )
            with open(path) as file:
                self.assertEqual(len(file.readlines()), 2 * len(music.__notes__))
        finally:
            os.remove(path)

    def test_voice_score_follows_a_music_that_was_read_again(self):
        reference = Music.from_file(REFERENCE)
        transcription = Music.from_file(REFERENCE)
        self.assertEqual(voice_score(reference, transcription), 1.)

        # Same object, new content.
        transcription.__file_name__ = TRANSCRIPTION
        transcription.read()

        expected = voice_score(reference, Music.from_file(TRANSCRIPTION))
        self.assertNotEqual(expected, 1.)
        self.assertEqual(voice_score(reference, transcription), expected)
