"""Tests for reading a piece of music and its structure."""

import os
import tempfile
from unittest import TestCase

from pyMV2H.utils.music import Music
from pyMV2H.utils.types import Hierarchy, Key, Note, Tatum


class TestMusic(TestCase):

    def _from_text(self, text):
        handle, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(handle, 'w') as file:
            file.write(text)
        self.addCleanup(os.remove, path)
        return Music.from_file(path)

    def test_reads_every_kind_of_line(self):
        music = self._from_text(
            'Note 64 500 500 999 1\n'
            'Note 60 0 0 499 0\n'
            'Tatum 0\n'
            'Tatum 250\n'
            'Hierarchy 3,2 1 a=1 0\n'
            'Key 7 Maj 0\n'
            'Key 4 min 500\n'
            '\n'
            'Chord 0 C\n'
        )
        self.assertEqual(music.notes, [Note(60, 0, 0, 499, 0), Note(64, 500, 500, 999, 1)])
        self.assertEqual(music.tatums, [Tatum(0), Tatum(250)])
        self.assertEqual(music.hierarchies, [Hierarchy(3, 2, 1, 1, 0)])
        self.assertEqual(music.keys, [Key(7, True, 0), Key(4, False, 500)])
        self.assertEqual(music.duration, 999)
        self.assertEqual(len(music.voices), 2)

    def test_time_of_key_and_hierarchy_is_optional(self):
        music = self._from_text('Hierarchy 4,2 1 a=0\nKey 2 Maj\n')
        self.assertEqual(music.hierarchies, [Hierarchy(4, 2, 1, 0, 0)])
        self.assertEqual(music.keys, [Key(2, True, 0)])

    def test_is_read_when_it_is_created(self):
        with self.assertRaises(FileNotFoundError):
            Music.from_file('/this/file/does/not/exist.txt')

    def test_notes_grouped_by_onset(self):
        notes = [Note(60, 0, 0, 500, 0), Note(64, 0, 0, 500, 0), Note(62, 500, 500, 900, 0)]
        groups = Music([], [], notes, []).get_notes_grouped_by_onset()
        self.assertEqual(groups, [[Note(60, 0, 0, 500, 0), Note(64, 0, 0, 500, 0)], [Note(62, 500, 500, 900, 0)]])

    def test_music_without_notes(self):
        music = Music([], [], [], [])
        self.assertEqual(music.get_notes_grouped_by_onset(), [])
        self.assertEqual(music.duration, 0)

    def test_keeps_the_last_key_of_each_time(self):
        keys = [Key(0, True, 0), Key(7, True, 0), Key(2, True, 1000), Key(9, True, 1000), Key(4, True, 1000)]
        self.assertEqual(Music([], keys, [], []).keys, [Key(7, True, 0), Key(4, True, 1000)])

    def test_tatums_are_unique_and_sorted(self):
        tatums = [Tatum(500), Tatum(0), Tatum(0), Tatum(500), Tatum(500), Tatum(250)]
        self.assertEqual(Music(tatums, [], [], []).tatums, [Tatum(0), Tatum(250), Tatum(500)])

    def test_keeps_the_last_hierarchy_of_each_time(self):
        hierarchies = [Hierarchy(4, 2, 1, 0, 0), Hierarchy(3, 2, 1, 0, 0), Hierarchy(2, 3, 1, 0, 0)]
        self.assertEqual(Music([], [], [], hierarchies).hierarchies, [Hierarchy(2, 3, 1, 0, 0)])
