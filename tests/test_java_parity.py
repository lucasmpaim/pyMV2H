"""The scores must be the ones of the original Java implementation: see input_files/output_java/README.md."""


from subprocess import PIPE, check_output, CalledProcessError
from unittest import TestCase
import os
import tempfile

import pyMV2H
from pyMV2H.utils.music import Music
from pyMV2H.metrics.mv2h import mv2h, multi_pitch_accuracy


class TestCompareFiles(TestCase):

    @classmethod
    def setUpClass(cls):
        input_files = os.path.join(os.path.dirname(__file__), 'input_files')
        cls._output_file = os.path.join(input_files, 'output_java', 'output_test_cases.txt')
        cls._transcription_dir = os.path.join(input_files, 'transcription_files')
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
        # The numbers are the output of the Java implementation. For the Bach files it ran with its -a
        # (alignment) option, which changes nothing for them: they are already on the same clock.
        with open(self._output_file, 'r') as out_test_cases:
            cases = [case.splitlines() for case in out_test_cases.read().split('\n\n') if case.strip()]

        self.assertGreater(len(cases), 0)
        for command_line, *metric_lines in cases:
            metrics = dict(line.replace(' ', '').split(':') for line in metric_lines)
            with self.subTest(command_line):
                self.check_output(command_line, metrics)

    def test_generated_pieces_have_the_scores_of_java(self):
        # Pieces with several keys, an anacrusis, changes of meter, repeated notes... and what the Java
        # implementation printed for them. See tests/input_files/output_java/README.md.
        directory = os.path.join(os.path.dirname(self._output_file), '..', 'generated')
        with open(os.path.join(os.path.dirname(self._output_file), 'generated_test_cases.txt')) as file:
            cases = [case.splitlines() for case in file.read().split('\n\n') if case.strip()]

        self.assertGreater(len(cases), 0)
        for command_line, *metric_lines in cases:
            _, reference, _, transcription = command_line.replace('${GENERATED_DIR}', directory).split(' ')
            expected = dict(line.replace(' ', '').split(':') for line in metric_lines)
            result = pyMV2H.compare(reference, transcription)
            scores = {
                'Multi-pitch': result.multi_pitch, 'Voice': result.voice, 'Meter': result.meter,
                'Value': result.note_value, 'Harmony': result.harmony, 'MV2H': result.mv2h,
            }
            with self.subTest(command_line):
                for name, java_value in expected.items():
                    # The same number, but for the last digit: some sums are made in another order
                    self.assertAlmostEqual(scores[name], float(java_value), places=12, msg=name)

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
