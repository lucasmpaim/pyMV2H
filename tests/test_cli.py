"""Tests for our main skele CLI module."""


import contextlib
import io
import os
from subprocess import PIPE, Popen as popen
from unittest import TestCase

from pyMV2H import __version__ as VERSION
from pyMV2H.cli import main


class TestHelp(TestCase):
    def test_returns_usage_information(self):
        output = popen(['pyMV2H', '-h'], stdout=PIPE).communicate()[0]
        self.assertTrue('Usage:'.encode() in output)

        output = popen(['pyMV2H', '--help'], stdout=PIPE).communicate()[0]
        self.assertTrue('Usage:'.encode() in output)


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
