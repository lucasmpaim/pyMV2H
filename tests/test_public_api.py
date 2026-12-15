"""Tests for what `import pyMV2H` gives."""

import os
import subprocess
import sys
from unittest import TestCase

import pyMV2H

MIDI_DIR = os.path.join(os.path.dirname(__file__), 'input_files', 'midi')
REFERENCE = os.path.join(MIDI_DIR, 'reference.mid')
TRANSCRIPTION = os.path.join(MIDI_DIR, 'transcription_01.mid')


class TestPublicApi(TestCase):

    def test_names_are_the_ones_of_the_modules(self):
        from pyMV2H.converter.midi_converter import MidiConverter
        from pyMV2H.metrics.multi_pitch import multi_pitch_accuracy
        from pyMV2H.metrics.mv2h import mv2h
        from pyMV2H.utils.music import Music
        from pyMV2H.utils.mv2h import MV2H
        from pyMV2H.utils.types import F1Score, Hierarchy, Key, MV2HWeights, Note, Tatum

        expected = dict(
            Music=Music, MV2H=MV2H, Note=Note, Key=Key, Tatum=Tatum, Hierarchy=Hierarchy, MV2HWeights=MV2HWeights,
            F1Score=F1Score, mv2h=mv2h, multi_pitch_accuracy=multi_pitch_accuracy, MidiConverter=MidiConverter,
        )
        for name, value in expected.items():
            self.assertIs(getattr(pyMV2H, name), value, name)
            self.assertIn(name, pyMV2H.__all__)
            self.assertIn(name, dir(pyMV2H))

    def test_from_import(self):
        from pyMV2H import Music, Note, mv2h

        notes = [Note(60, 0, 0, 500, 0)]
        self.assertEqual(mv2h(Music([], [], notes, []), Music([], [], notes, [])).multi_pitch, 1.)

    def test_unknown_name(self):
        with self.assertRaises(AttributeError):
            pyMV2H.does_not_exist

    def test_importing_the_package_does_not_load_midi(self):
        code = 'import sys, pyMV2H; print("mido" in sys.modules, "pyMV2H.utils.music" in sys.modules)'
        output = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, check=True).stdout
        self.assertEqual(output.split(), ['False', 'False'])

    def test_note_f1(self):
        score = pyMV2H.note_f1(REFERENCE, TRANSCRIPTION)
        f1, precision, recall = score
        self.assertEqual(f1, pyMV2H.compare(REFERENCE, TRANSCRIPTION).multi_pitch)
        self.assertEqual((score.f1, score.precision, score.recall), (f1, precision, recall))
        self.assertAlmostEqual(f1, 2 * precision * recall / (precision + recall))

    def test_note_f1_with_tolerances(self):
        loose = pyMV2H.note_f1(REFERENCE, TRANSCRIPTION)
        with_offsets = pyMV2H.note_f1(REFERENCE, TRANSCRIPTION, offset_tolerance=50)
        strict = pyMV2H.note_f1(REFERENCE, TRANSCRIPTION, onset_tolerance=5, offset_tolerance=5)
        self.assertLess(with_offsets.f1, loose.f1)
        self.assertLessEqual(strict.f1, with_offsets.f1)
        self.assertEqual(pyMV2H.note_f1(REFERENCE, REFERENCE, offset_tolerance=0), (1., 1., 1.))

    def test_note_f1_takes_music(self):
        reference, transcription = pyMV2H.Music.from_file(REFERENCE), pyMV2H.Music.from_file(TRANSCRIPTION)
        self.assertEqual(pyMV2H.note_f1(reference, transcription), pyMV2H.note_f1(REFERENCE, TRANSCRIPTION))
