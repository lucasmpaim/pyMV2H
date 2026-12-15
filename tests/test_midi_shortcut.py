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
from pyMV2H.utils.types import MV2HWeights, seconds_of

MIDI_DIR = os.path.join(os.path.dirname(__file__), 'input_files', 'midi')
REFERENCE = os.path.join(MIDI_DIR, 'reference.mid')
TRANSCRIPTION = os.path.join(MIDI_DIR, 'transcription_01.mid')


def _scores(result):
    return result.multi_pitch, result.voice, result.meter, result.note_value, result.harmony, result.mv2h


class TestMidiShortcut(TestCase):

    def _converted(self, midi_path, round_times=False):
        handle, path = tempfile.mkstemp(suffix='.txt')
        os.close(handle)
        self.addCleanup(os.remove, path)
        MidiConverter(file=midi_path, output=path).convert_file(round_times)
        return path

    def test_music_from_midi_with_rounded_times_is_the_music_of_the_converted_file(self):
        midi_files = sorted(glob.glob(os.path.join(MIDI_DIR, '*.mid')))
        self.assertGreater(len(midi_files), 0)
        for midi_path in midi_files:
            with self.subTest(os.path.basename(midi_path)):
                direct = Music.from_midi(midi_path, round_times=True)
                from_file = Music.from_file(self._converted(midi_path, round_times=True))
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

    def test_music_from_midi_is_the_music_of_the_converted_file(self):
        # With the exact times, to the last bit: the seconds the times of the notes were computed from too
        for midi_path in sorted(glob.glob(os.path.join(MIDI_DIR, '*.mid'))):
            with self.subTest(os.path.basename(midi_path)):
                direct = Music.from_midi(midi_path)
                from_file = Music.from_file(self._converted(midi_path))
                self.assertTrue(direct.notes == from_file.notes)
                for note, note_from_file in zip(direct.notes, from_file.notes):
                    for time, time_from_file in zip(note[1:4], note_from_file[1:4]):
                        self.assertEqual(seconds_of(time), seconds_of(time_from_file))
                self.assertTrue(direct.tatums == from_file.tatums)
                self.assertEqual(direct.keys, from_file.keys)
                self.assertEqual(direct.hierarchies, from_file.hierarchies)
                self.assertEqual(direct.duration, from_file.duration)

    def test_converted_files_have_the_scores_of_the_midi_files(self):
        result = pyMV2H.compare(REFERENCE, TRANSCRIPTION)
        converted = pyMV2H.compare(self._converted(REFERENCE), self._converted(TRANSCRIPTION))
        self.assertEqual(_scores(converted), _scores(result))
        self.assertEqual(result.multi_pitch, pyMV2H.note_f1(REFERENCE, TRANSCRIPTION).f1)
        for options in (dict(), dict(offset_ratio=0.2), dict(offset_tolerance=50)):
            self.assertEqual(
                pyMV2H.note_f1(self._converted(REFERENCE), self._converted(TRANSCRIPTION), **options),
                pyMV2H.note_f1(REFERENCE, TRANSCRIPTION, **options)
            )

    def test_files_converted_with_rounded_times_have_close_scores(self):
        # Whole milliseconds, as the original MV2H writes: not the same notes exactly, so not the same scores
        rounded_files = [self._converted(path, round_times=True) for path in (REFERENCE, TRANSCRIPTION)]
        rounded = pyMV2H.compare(*rounded_files)
        from_midi = mv2h(Music.from_midi(REFERENCE, round_times=True), Music.from_midi(TRANSCRIPTION, round_times=True))
        self.assertEqual(_scores(rounded), _scores(from_midi))

        result = pyMV2H.compare(REFERENCE, TRANSCRIPTION)
        self.assertNotEqual(_scores(rounded), _scores(result))
        for exact, from_rounded in zip(_scores(result), _scores(rounded)):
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
