"""Tests for the conversion of MIDI files to the MV2H text format."""

import os
import tempfile
import warnings
from unittest import TestCase

from mido import Message, MetaMessage, MidiFile, MidiTrack

from pyMV2H.converter.midi_converter import MidiConverter, key_tonic
from pyMV2H.utils.music import Music
from pyMV2H.utils.types import Hierarchy, Key

MIDI_DIR = os.path.join(os.path.dirname(__file__), 'input_files', 'midi')


class TestMidiConverter(TestCase):

    def _temporary_file(self, suffix):
        handle, path = tempfile.mkstemp(suffix=suffix)
        os.close(handle)
        self.addCleanup(os.remove, path)
        return path

    def _convert(self, midi_path) -> Music:
        output = self._temporary_file('.txt')
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            MidiConverter(file=midi_path, output=output).convert_file()
        return Music.from_file(output)

    def test_key_tonic_is_a_pitch_class(self):
        tonics = {'C': 0, 'G': 7, 'D': 2, 'A': 9, 'F': 5, 'Bb': 10, 'F#': 6, 'Cb': 11, 'Am': 9, 'F#m': 6, 'Ebm': 3}
        for name, tonic in tonics.items():
            self.assertEqual(key_tonic(name), tonic, name)

    def test_key_of_the_test_files(self):
        # A major and F major, as in the files converted by the original MV2H
        self.assertEqual(self._convert(os.path.join(MIDI_DIR, 'target.mid')).keys, [Key(9, True, 0)])
        self.assertEqual(
            self._convert(os.path.join(MIDI_DIR, 'Bach-italian-concerto-orig.mid')).keys, [Key(5, True, 0)]
        )

    def test_key_change_has_the_time_it_happens_at(self):
        # 480 ticks per beat at the default tempo: one beat is 500 ms
        midi = MidiFile(ticks_per_beat=480)
        track = MidiTrack()
        midi.tracks.append(track)
        track.append(MetaMessage('key_signature', key='A', time=0))
        track.append(Message('note_on', note=69, velocity=64, time=0))
        track.append(Message('note_off', note=69, velocity=0, time=960))
        track.append(MetaMessage('key_signature', key='F#m', time=0))
        track.append(Message('note_on', note=66, velocity=64, time=0))
        track.append(Message('note_off', note=66, velocity=0, time=960))
        path = self._temporary_file('.mid')
        midi.save(path)

        self.assertEqual(self._convert(path).keys, [Key(9, True, 0), Key(6, False, 1000)])

    def test_compound_metre(self):
        midi = MidiFile(ticks_per_beat=480)
        track = MidiTrack()
        midi.tracks.append(track)
        track.append(MetaMessage('time_signature', numerator=6, denominator=8, time=0))
        track.append(Message('note_on', note=60, velocity=64, time=0))
        track.append(Message('note_off', note=60, velocity=0, time=1440))
        path = self._temporary_file('.mid')
        midi.save(path)

        music = self._convert(path)
        # 2 beats of 3 eighth notes; an eighth note is 250 ms at the default tempo
        self.assertEqual(music.hierarchies, [Hierarchy(2, 3, 1, 0, 0)])
        self.assertEqual([tatum.time for tatum in music.tatums], [0, 250, 500, 750, 1000, 1250, 1500])
