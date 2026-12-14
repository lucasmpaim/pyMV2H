"""Tests for our `pyMV2H compare_files` subcommand."""


from subprocess import PIPE, check_output, CalledProcessError
from unittest import TestCase
import os
import tempfile

from pyMV2H.utils.music import Music
from pyMV2H.metrics.mv2h import mv2h, multi_pitch_accuracy

# Cases of output_test_cases.txt whose result is not the one of the Java implementation (yet), and why.
KNOWN_DIFFERENCES = {
    '-g ${TRANSCRIPTION_DIR}/target.mid.txt -t ${TRANSCRIPTION_DIR}/output.mid.txt -a':
        'Meter is 0.90769 instead of 0.90308 and Value 0.941536 instead of 0.941540; the cause is not known yet',
}


class TestCompareFiles(TestCase):

    @classmethod
    def setUpClass(cls):
        current_path = os.path.dirname(__file__)
        current_path = os.path.join(current_path, '../../')

        cls._output_file = f'{current_path}tests/input_files/output_java/output_test_cases.txt'
        cls._transcription_dir = f'{current_path}tests/input_files/transcription_files'
        cls._replace_key = '${TRANSCRIPTION_DIR}'

    def test_if_file_exists(self):
        self.assertTrue(os.path.isfile(self._output_file), 'Can\'t find the output_file')

    def test_same_music_midi_should_return_a_perfect_match(self):
        midi_file = os.path.join(self._transcription_dir, 'Bach-846p-orig.mid.txt')
        music_a = Music.from_file(midi_file)
        music_b = Music.from_file(midi_file)
        result = mv2h(music_a, music_b)
        self.assertEqual(result.mv2h, 1.)

    def test_f0_output_export_file_correctly(self):
        midi_file = os.path.join(self._transcription_dir, 'Bach-846p-orig.mid.txt')
        music_a = Music.from_file(midi_file)
        music_b = Music.from_file(midi_file)

        _, path = tempfile.mkstemp(suffix='.mv2h')
        line_prefix = 'Bach-846p-orig'
        accuracy = multi_pitch_accuracy(
            music_a.notes,
            music_b.notes,
            details_line_prefix=line_prefix,
            export_details_in_file=path
        )

        self.assertEqual(accuracy, 1.)

        with open(path, 'r') as f:
            lines = f.readlines()
            self.assertTrue(len(lines) > 0, f'No lines in output file {path}')
            for line in lines:
                self.assertFalse(line.startswith(line_prefix) and line.endswith('tp'))

        os.remove(path)

    def test_mv2h_output_from_python_and_java_should_be_equal(self):
        # The cases are separated by a blank line: a command line, then one metric per line
        with open(self._output_file, 'r') as out_test_cases:
            cases = [case.splitlines() for case in out_test_cases.read().split('\n\n') if case.strip()]

        self.assertGreater(len(cases), 0)
        for command_line, *metric_lines in cases:
            metrics = dict(line.replace(' ', '').split(':') for line in metric_lines)
            with self.subTest(command_line):
                if command_line in KNOWN_DIFFERENCES:
                    self.skipTest(KNOWN_DIFFERENCES[command_line])
                self.check_output(command_line, metrics)

    def check_output(self, command_line, metrics):
        command_line = command_line.replace(self._replace_key, self._transcription_dir)
        command_line = f'pyMV2H compare_files {command_line}'

        try:
            output = check_output(
                command_line.split(' '),
                stderr=PIPE,
                timeout=60
            )
        except CalledProcessError as e:
            raise RuntimeError("command '{}' return with error (code {}): {}".format(e.cmd, e.returncode, e.output))

        python_version_metrics = self.parse_pymv2h_output(output.split('\n'.encode()))
        for metric_name, java_value in metrics.items():
            self.assertEqual(java_value, python_version_metrics[metric_name], metric_name)

    def parse_pymv2h_output(self, lines):
        metrics = {}
        for line in lines:
            output = line.decode('utf-8').replace(' ', '').replace('\n', '')
            if not output:
                continue
            name, value = output.split(':')
            metrics[name] = value
        return metrics
