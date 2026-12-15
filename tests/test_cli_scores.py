"""Tests for the commands which print scores: compare_files and f1, with files, folders and JSON."""

import contextlib
import io
import json
import os
import shutil
import tempfile
from unittest import TestCase

import pyMV2H
from pyMV2H.cli import main

MIDI_DIR = os.path.join(os.path.dirname(__file__), 'input_files', 'midi')
TEXT_DIR = os.path.join(os.path.dirname(__file__), 'input_files', 'transcription_files')
REFERENCE = os.path.join(MIDI_DIR, 'reference.mid')
TRANSCRIPTION = os.path.join(MIDI_DIR, 'transcription_01.mid')


def run(*argv):
    """Run the command line and return what it printed and what it wrote to the error stream."""
    output, errors = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
        main(list(argv))
    return output.getvalue(), errors.getvalue()


class TestFiles(TestCase):

    def test_compare_files_as_json(self):
        output, _ = run('compare_files', '-g', REFERENCE, '-t', TRANSCRIPTION, '--json')
        result = pyMV2H.compare(REFERENCE, TRANSCRIPTION)
        self.assertEqual(json.loads(output), {
            'multi_pitch': result.multi_pitch, 'voice': result.voice, 'meter': result.meter,
            'note_value': result.note_value, 'harmony': result.harmony, 'mv2h': result.mv2h,
        })

    def test_f1(self):
        output, _ = run('f1', '-g', REFERENCE, '-t', TRANSCRIPTION)
        score = pyMV2H.note_f1(REFERENCE, TRANSCRIPTION)
        self.assertEqual(output.split(), ['F1:', str(score.f1), 'Precision:', str(score.precision),
                                          'Recall:', str(score.recall)])

    def test_f1_with_tolerances_as_json(self):
        output, _ = run('f1', '-g', REFERENCE, '-t', TRANSCRIPTION, '--json',
                        '--onset-tolerance', '30', '--offset-tolerance', '50')
        score = pyMV2H.note_f1(REFERENCE, TRANSCRIPTION, onset_tolerance=30, offset_tolerance=50)
        self.assertEqual(json.loads(output), {'f1': score.f1, 'precision': score.precision, 'recall': score.recall})
        self.assertLess(score.f1, pyMV2H.note_f1(REFERENCE, TRANSCRIPTION).f1)

    def test_f1_with_the_offset_rule_of_mir_eval(self):
        output, _ = run('f1', '-g', REFERENCE, '-t', TRANSCRIPTION, '--json', '--offset-ratio', '0.2')
        score = pyMV2H.note_f1(REFERENCE, TRANSCRIPTION, offset_ratio=0.2)
        self.assertEqual(json.loads(output)['f1'], score.f1)
        # Looser than a fixed 50 ms, stricter than no offsets at all
        self.assertGreater(score.f1, pyMV2H.note_f1(REFERENCE, TRANSCRIPTION, offset_tolerance=50).f1)
        self.assertLess(score.f1, pyMV2H.note_f1(REFERENCE, TRANSCRIPTION).f1)


class TestFolders(TestCase):

    def setUp(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        self.references = os.path.join(folder, 'references')
        self.transcriptions = os.path.join(folder, 'transcriptions')
        os.makedirs(self.references)
        os.makedirs(self.transcriptions)

        shutil.copy(REFERENCE, os.path.join(self.references, 'song.mid'))
        shutil.copy(TRANSCRIPTION, os.path.join(self.transcriptions, 'song.mid'))
        # A converted reference against a MIDI transcription
        shutil.copy(os.path.join(TEXT_DIR, 'target.mid.txt'), os.path.join(self.references, 'other.mid.txt'))
        shutil.copy(os.path.join(MIDI_DIR, 'output.mid'), os.path.join(self.transcriptions, 'other.mid'))
        self.other = (os.path.join(self.references, 'other.mid.txt'), os.path.join(self.transcriptions, 'other.mid'))

    def test_each_piece_and_the_mean_as_json(self):
        output, errors = run('compare_files', '-g', self.references, '-t', self.transcriptions, '--json')
        result = json.loads(output)
        song, other = pyMV2H.compare(REFERENCE, TRANSCRIPTION), pyMV2H.compare(*self.other)

        self.assertEqual(list(result['pieces']), ['other', 'song'])
        self.assertEqual(result['pieces']['song']['mv2h'], song.mv2h)
        self.assertEqual(result['pieces']['other']['meter'], other.meter)
        self.assertAlmostEqual(result['mean']['mv2h'], (song.mv2h + other.mv2h) / 2)
        self.assertEqual(errors, '')

    def test_table(self):
        output, _ = run('f1', '-g', self.references, '-t', self.transcriptions, '--offset-tolerance', '50')
        lines = [line.split() for line in output.splitlines()]
        self.assertEqual(lines[0], ['F1', 'Precision', 'Recall'])
        self.assertEqual([line[0] for line in lines[1:]], ['other', 'song', 'mean'])
        song = pyMV2H.note_f1(REFERENCE, TRANSCRIPTION, offset_tolerance=50)
        self.assertEqual(lines[2][1:], [f'{value:.4f}' for value in song])

    def test_piece_without_transcription_is_reported_and_left_out(self):
        shutil.copy(REFERENCE, os.path.join(self.references, 'alone.mid'))
        output, errors = run('compare_files', '-g', self.references, '-t', self.transcriptions, '--json')
        self.assertEqual(list(json.loads(output)['pieces']), ['other', 'song'])
        self.assertIn('alone', errors)

    def test_converted_file_is_preferred_to_the_midi_file_of_a_piece(self):
        # A wrong MIDI file next to the converted file of the same piece: it must not be the one read
        shutil.copy(os.path.join(MIDI_DIR, 'Bach-846p-orig.mid'), os.path.join(self.references, 'other.mid'))
        output, _ = run('compare_files', '-g', self.references, '-t', self.transcriptions, '--json')
        self.assertEqual(json.loads(output)['pieces']['other']['mv2h'], pyMV2H.compare(*self.other).mv2h)

    def test_a_file_and_a_folder(self):
        with self.assertRaises(SystemExit) as raised:
            run('compare_files', '-g', REFERENCE, '-t', self.transcriptions)
        self.assertIn('two files or two folders', str(raised.exception.code))

    def test_folders_without_a_common_piece(self):
        empty = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, empty)
        with self.assertRaises(SystemExit) as raised:
            run('f1', '-g', self.references, '-t', empty)
        self.assertIn('no piece', str(raised.exception.code))
