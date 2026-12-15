"""Tests for comparing MIDI files directly, without converting them to a file first."""

import contextlib
import glob
import io
import os
import tempfile
from unittest import TestCase

import pyMV2H
from pyMV2H.cli import main
from pyMV2H.converter.midi_converter import MidiConverter
from pyMV2H.metrics.mv2h import mv2h
from pyMV2H.utils.music import Music
from pyMV2H.utils.types import MV2HWeights

MIDI_DIR = os.path.join(os.path.dirname(__file__), 'input_files', 'midi')
REFERENCE = os.path.join(MIDI_DIR, 'reference.mid')
TRANSCRIPTION = os.path.join(MIDI_DIR, 'transcription_01.mid')


def _scores(result):
    return result.multi_pitch, result.voice, result.meter, result.note_value, result.harmony, result.mv2h


class TestMidiShortcut(TestCase):

    def _converted(self, midi_path):
        handle, path = tempfile.mkstemp(suffix='.txt')
        os.close(handle)
        self.addCleanup(os.remove, path)
        MidiConverter(file=midi_path, output=path).convert_file()
        return path

    def test_music_from_midi_with_rounded_times_is_the_music_of_the_converted_file(self):
        midi_files = sorted(glob.glob(os.path.join(MIDI_DIR, '*.mid')))
        self.assertGreater(len(midi_files), 0)
        for midi_path in midi_files:
            with self.subTest(os.path.basename(midi_path)):
                direct = Music.from_midi(midi_path, round_times=True)
                from_file = Music.from_file(self._converted(midi_path))
                self.assertEqual(direct.notes, from_file.notes)
                self.assertEqual(direct.tatums, from_file.tatums)
                self.assertEqual(direct.keys, from_file.keys)
                self.assertEqual(direct.hierarchies, from_file.hierarchies)
                self.assertEqual(direct.duration, from_file.duration)

    def test_from_file_recognizes_a_midi_file(self):
        music = Music.from_file(REFERENCE)
        self.assertEqual(music.notes, Music.from_midi(REFERENCE).notes)
        self.assertGreater(len(music.notes), 0)
        self.assertEqual(music.file_name, REFERENCE)

    def test_compare_midi_files(self):
        expected = mv2h(Music.from_midi(REFERENCE), Music.from_midi(TRANSCRIPTION))
        result = pyMV2H.compare(REFERENCE, TRANSCRIPTION)
        self.assertEqual(_scores(result), _scores(expected))
        self.assertLess(result.mv2h, 1.)
        self.assertGreater(result.mv2h, .9)

    def test_compare_uses_the_exact_times_of_the_midi_files(self):
        # Not the times rounded to milliseconds which a converted file has: the scores are close, not equal
        converted = mv2h(Music.from_file(self._converted(REFERENCE)), Music.from_file(self._converted(TRANSCRIPTION)))
        rounded = mv2h(Music.from_midi(REFERENCE, round_times=True), Music.from_midi(TRANSCRIPTION, round_times=True))
        self.assertEqual(_scores(rounded), _scores(converted))

        result = pyMV2H.compare(REFERENCE, TRANSCRIPTION)
        self.assertEqual(result.multi_pitch, pyMV2H.note_f1(REFERENCE, TRANSCRIPTION).f1)
        for exact, from_rounded in zip(_scores(result), _scores(converted)):
            self.assertAlmostEqual(exact, from_rounded, delta=0.02)

    def test_compare_midi_files_is_the_score_of_the_files_of_the_original(self):
        # The text files were converted from the same MIDI files by the original MV2H
        text_dir = os.path.join(os.path.dirname(MIDI_DIR), 'transcription_files')
        expected = pyMV2H.compare(
            os.path.join(text_dir, 'reference.mid.txt'), os.path.join(text_dir, 'transcription_01.mid.txt')
        )
        rounded = pyMV2H.compare(
            Music.from_midi(REFERENCE, round_times=True), Music.from_midi(TRANSCRIPTION, round_times=True)
        )
        self.assertEqual(_scores(rounded), _scores(expected))

    def test_compare_takes_midi_text_files_and_music(self):
        text_file = self._converted(TRANSCRIPTION)
        expected = _scores(pyMV2H.compare(Music.from_midi(REFERENCE), Music.from_file(text_file)))
        self.assertEqual(_scores(pyMV2H.compare(REFERENCE, text_file)), expected)
        from_music = pyMV2H.compare(REFERENCE, Music.from_midi(TRANSCRIPTION))
        self.assertEqual(_scores(from_music), _scores(pyMV2H.compare(REFERENCE, TRANSCRIPTION)))

    def test_compare_with_weights(self):
        plain = pyMV2H.compare(REFERENCE, TRANSCRIPTION)
        weighted = pyMV2H.compare(REFERENCE, TRANSCRIPTION, weights=MV2HWeights(multi_pitch=2.))
        self.assertEqual(weighted.multi_pitch, 2. * plain.multi_pitch)

    def test_command_line_takes_midi_files(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            main(['compare_files', '-g', REFERENCE, '-t', TRANSCRIPTION])
        self.assertEqual(output.getvalue().strip(), str(pyMV2H.compare(REFERENCE, TRANSCRIPTION)).strip())

    def test_converter_needs_an_output_only_to_write(self):
        converter = MidiConverter(file=REFERENCE)
        self.assertGreater(len(converter.to_music().notes), 0)
        with self.assertRaises(ValueError):
            converter.convert_file()
