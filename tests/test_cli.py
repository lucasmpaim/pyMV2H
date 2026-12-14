"""Tests for the command line."""


import contextlib
import io
import os
import tempfile
import warnings
from subprocess import PIPE, Popen as popen
from unittest import TestCase

from pyMV2H import __version__ as VERSION
from pyMV2H.cli import main


class TestHelp(TestCase):
    def test_returns_usage_information(self):
        output = popen(['pyMV2H', '-h'], stdout=PIPE).communicate()[0]
        self.assertIn(b'usage: pyMV2H', output)

        output = popen(['pyMV2H', '--help'], stdout=PIPE).communicate()[0]
        self.assertIn(b'usage: pyMV2H', output)


class TestVersion(TestCase):
    def test_returns_version_information(self):
        output = popen(['pyMV2H', '--version'], stdout=PIPE).communicate()[0]
        self.assertEqual(output.strip(), VERSION.encode())


class TestMain(TestCase):
    def test_can_be_called_more_than_once_in_a_process(self):
        file = os.path.join(os.path.dirname(__file__), 'input_files', 'transcription_files', 'Bach-846p-orig.mid.txt')
        for _ in range(2):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                main(['compare_files', '-g', file, '-t', file])
            self.assertIn('MV2H:', output.getvalue())

    def test_wrong_arguments_exit_with_an_error(self):
        for argv in ([], ['compare_files', '-g', 'reference.txt'], ['compare_files', '-g', 'a', '-t', 'b', '-p', 'x']):
            with self.assertRaises(SystemExit) as raised, contextlib.redirect_stderr(io.StringIO()):
                main(argv)
            self.assertEqual(raised.exception.code, 2)

    def test_converts_a_midi_file(self):
        midi = os.path.join(os.path.dirname(__file__), 'input_files', 'midi', 'Bach-846p-orig.mid')
        handle, path = tempfile.mkstemp(suffix='.txt')
        os.close(handle)
        self.addCleanup(os.remove, path)

        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            main(['midi_converter', '-i', midi, '-o', path])

        with open(path) as file:
            kinds = {line.split()[0] for line in file}
        self.assertEqual(kinds, {'Note', 'Tatum', 'Hierarchy', 'Key'})
