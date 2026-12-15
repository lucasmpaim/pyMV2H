"""
Tests for the times of the text files: exact by default, so that a converted file is the MIDI file it came
from, and whole milliseconds on request, which is what the original MV2H writes and reads.
"""

import glob
import os
import random
import re
import tempfile
from unittest import TestCase

import pyMV2H
from pyMV2H import Hierarchy, Key, MidiConverter, Music, Note, Tatum
from pyMV2H.cli import main
from pyMV2H.utils.types import TimeFromSeconds, seconds_of, text_to_time, time_to_text

from .test_exact_times import write_ticks

INPUT_FILES = os.path.join(os.path.dirname(__file__), 'input_files')
MIDI_DIR = os.path.join(INPUT_FILES, 'midi')
JAVA_DIR = os.path.join(INPUT_FILES, 'transcription_files')
# The two files which the converter of the original MV2H does not write exactly as this one: see CLAUDE.md
NOT_AS_JAVA = ('Bach-italian-concerto-edited.mid', 'Bach-italian-concerto-orig.mid')


class TextFileTestCase(TestCase):

    def temporary_file(self, text=None) -> str:
        handle, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(handle, 'w') as file:
            file.write(text or '')
        self.addCleanup(os.remove, path)
        return path

    def lines_of(self, midi_path, **options) -> list:
        path = self.temporary_file()
        MidiConverter(file=midi_path, output=path).convert_file(**options)
        with open(path) as file:
            return file.read().splitlines()


class TestTimeAsText(TestCase):

    def test_whole_milliseconds_have_no_decimals(self):
        for time in (0, 250, 250.0, TimeFromSeconds(0.25), TimeFromSeconds(2.0)):
            text = time_to_text(time)
            self.assertRegex(text, r'^\d+$')
            self.assertEqual(text_to_time(text, from_seconds=True), time)
            self.assertIs(type(text_to_time(text)), int)

    def test_seconds_which_are_not_their_whole_milliseconds_keep_a_point(self):
        # 8.075 s is 8074.999999999999 ms as a float: written '8075', it would be read as 8075 ms
        time = TimeFromSeconds(8.075)
        self.assertNotEqual(time, 8075)
        self.assertEqual(time_to_text(time), '8075.0')
        read = text_to_time('8075.0', from_seconds=True)
        self.assertEqual((read, seconds_of(read)), (time, 8.075))

    def test_a_time_of_a_note_comes_back_with_its_seconds(self):
        # The seconds of every tick of a file at 220 ticks per beat: many do not come back from milliseconds
        scale = 60.0 / ((6e7 / 500_000) * 220)
        lost = 0
        for tick in range(1, 20_000):
            time = TimeFromSeconds(scale * tick)
            text = time_to_text(time)
            self.assertNotIn('e', text.lower())
            read = text_to_time(text, from_seconds=True)
            self.assertEqual(read, time)
            self.assertEqual(seconds_of(read), time.seconds)
            lost += float(time) / 1000 != time.seconds
        self.assertGreater(lost, 0)

    def test_a_time_which_is_not_of_a_note_is_read_as_it_is_written(self):
        for time in (0.1 + 0.2, 1 / 3, 12812.5, 1e-7, 250.00000000000003):
            self.assertEqual(text_to_time(time_to_text(time)), time)
        self.assertEqual(time_to_text(12812.5), '12812.5')
        self.assertEqual(time_to_text(1e-7), '0.0000001')

    def test_negative_times(self):
        self.assertEqual(time_to_text(-32), '-32')
        self.assertEqual(text_to_time('-32'), -32)
        self.assertEqual(text_to_time(time_to_text(-0.5)), -0.5)


class TestReadingATextFile(TextFileTestCase):

    def test_times_with_decimals(self):
        music = Music.from_file(self.temporary_file(
            'Note 60 0 0 498.95833333333334 0\n'
            'Note 62 500.5 500.5 1000 1\n'
            'Tatum 0\n'
            'Tatum 250.25\n'
            'Hierarchy 4,2 1 a=0 0\n'
            'Key 7 Maj 0.5\n'
        ))
        self.assertEqual([note.pitch for note in music.notes], [60, 62])
        self.assertEqual(seconds_of(music.notes[0].score_offset), 0.49895833333333334)
        # A time of a note is read as seconds: in milliseconds it is the float next to 500.5
        self.assertEqual(seconds_of(music.notes[1].onset), 0.5005)
        self.assertAlmostEqual(music.notes[1].onset, 500.5, places=9)
        self.assertEqual(music.notes[1].score_offset, 1000)
        self.assertEqual(music.tatums, [Tatum(0), Tatum(250.25)])
        self.assertEqual(music.keys, [Key(7, True, 0.5)])
        self.assertEqual(music.hierarchies, [Hierarchy(4, 2, 1, 0, 0)])

    def test_whole_milliseconds_are_read_as_before(self):
        music = Music.from_file(os.path.join(JAVA_DIR, 'reference.mid.txt'))
        for note in music.notes:
            self.assertIs(type(note.onset), int)
            self.assertIs(type(note.score_offset), int)

    def test_round_times_rounds_a_text_file_too(self):
        path = self.temporary_file('Note 60 0.4 0.4 498.5 0\nTatum 250.25\nKey 7 Maj 0.5\nHierarchy 4,2 1 a=0 0\n')
        music = Music.from_file(path, round_times=True)
        self.assertEqual(music.notes, [Note(60, 0, 0, 499, 0)])
        self.assertEqual(music.tatums, [Tatum(250)])
        self.assertEqual(music.keys, [Key(7, True, 1)])


class TestWritingATextFile(TextFileTestCase):

    def test_exact_times_by_default(self):
        lines = self.lines_of(os.path.join(MIDI_DIR, 'reference.mid'))
        notes = [line for line in lines if line.startswith('Note')]
        self.assertTrue(any('.' in line for line in notes))
        self.assertEqual({line.split()[0] for line in lines}, {'Note', 'Tatum', 'Hierarchy', 'Key'})

    def test_a_file_is_the_midi_file_it_was_converted_from_at_any_resolution(self):
        # Ticks which are not whole milliseconds, and whose seconds do not all come back from milliseconds
        generator = random.Random(9)
        handle, midi_path = tempfile.mkstemp(suffix='.mid')
        os.close(handle)
        self.addCleanup(os.remove, midi_path)

        for ticks_per_beat, tempo in ((480, 500_000), (500, 500_000), (220, 500_000), (384, 461_538), (960, 600_000)):
            notes, start = list(), 0
            for index in range(400):
                start += generator.randrange(1, 900)
                notes.append((40 + index % 40, start, start + generator.randrange(1, 2000)))
            write_ticks(midi_path, notes, ticks_per_beat, tempo)

            text_path = self.temporary_file()
            MidiConverter(file=midi_path, output=text_path).convert_file()
            from_midi, from_text = Music.from_midi(midi_path), Music.from_file(text_path)

            with self.subTest(ticks_per_beat=ticks_per_beat, tempo=tempo):
                self.assertEqual(len(from_text.notes), 400)
                self.assertTrue(from_text.notes == from_midi.notes)
                self.assertTrue(from_text.tatums == from_midi.tatums)
                self.assertEqual(from_text.duration, from_midi.duration)
                for note, expected in zip(from_text.notes, from_midi.notes):
                    self.assertEqual(seconds_of(note.onset), seconds_of(expected.onset))
                    self.assertEqual(seconds_of(note.score_offset), seconds_of(expected.score_offset))

    def test_round_times_writes_what_the_original_reads(self):
        # Only whole numbers, in the lines the original MV2H parses with Integer.parseInt
        for midi_path in sorted(glob.glob(os.path.join(MIDI_DIR, '*.mid'))):
            for line in self.lines_of(midi_path, round_times=True):
                with self.subTest(os.path.basename(midi_path), line=line):
                    self.assertRegex(
                        line, r'^(Note( \d+){5}|Tatum \d+|Hierarchy \d+,\d+ \d+ a=\d+ \d+|Key \d+ (Maj|Min) \d+)$'
                    )

    def test_round_times_writes_the_files_of_the_original(self):
        # The text files of the tests were written by the converter of the original MV2H from the same MIDI files
        compared = 0
        for midi_path in sorted(glob.glob(os.path.join(MIDI_DIR, '*.mid'))):
            name = os.path.basename(midi_path)
            with open(os.path.join(JAVA_DIR, name + '.txt')) as file:
                expected = sorted(file.read().splitlines())
            lines = sorted(self.lines_of(midi_path, round_times=True))
            with self.subTest(name):
                if name in NOT_AS_JAVA:
                    different = set(lines) ^ set(expected)
                    self.assertLessEqual(len(different), 16)
                else:
                    self.assertTrue(lines == expected)
                    compared += 1
        self.assertEqual(compared, 9)

    def test_rounded_files_have_the_scores_of_the_files_of_the_original(self):
        files = dict()
        for name in ('reference.mid', 'transcription_01.mid'):
            files[name] = self.temporary_file()
            MidiConverter(file=os.path.join(MIDI_DIR, name), output=files[name]).convert_file(round_times=True)
        ours = pyMV2H.compare(files['reference.mid'], files['transcription_01.mid'])
        java = pyMV2H.compare(
            os.path.join(JAVA_DIR, 'reference.mid.txt'), os.path.join(JAVA_DIR, 'transcription_01.mid.txt')
        )
        self.assertEqual(str(ours), str(java))

    def test_command_line(self):
        midi = os.path.join(MIDI_DIR, 'reference.mid')
        exact, rounded = self.temporary_file(), self.temporary_file()
        main(['midi_converter', '-i', midi, '-o', exact])
        main(['midi_converter', '-i', midi, '-o', rounded, '--round-times'])

        with open(exact) as file:
            self.assertTrue(re.search(r'^Note .*\.\d', file.read(), flags=re.M))
        with open(rounded) as file, open(os.path.join(JAVA_DIR, 'reference.mid.txt')) as java:
            self.assertEqual(sorted(file.read().splitlines()), sorted(java.read().splitlines()))
        self.assertTrue(Music.from_file(exact).notes == Music.from_midi(midi).notes)
        self.assertTrue(Music.from_file(rounded).notes == Music.from_midi(midi, round_times=True).notes)
