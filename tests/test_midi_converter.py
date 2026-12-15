"""Tests for the conversion of MIDI files to the MV2H text format."""

import os
import tempfile
import warnings
from unittest import TestCase

from mido import Message, MetaMessage, MidiFile, MidiTrack

from pyMV2H.converter.midi_converter import MidiConverter, key_tonic
from pyMV2H.utils.music import Music
from pyMV2H.utils.types import Hierarchy, Key, Note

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

    def test_one_one_at_the_start_means_no_time_signature(self):
        # transcription_01.mid starts with the 1/1 that MuseScore writes; the file converted by the
        # original MV2H has the hierarchy and the tatums of 4/4
        music = self._convert(os.path.join(MIDI_DIR, 'transcription_01.mid'))
        expected = Music.from_file(
            os.path.join(os.path.dirname(MIDI_DIR), 'transcription_files', 'transcription_01.mid.txt')
        )
        self.assertEqual(music.hierarchies, [Hierarchy(4, 2, 1, 0, 0)])
        self.assertEqual(music.hierarchies, expected.hierarchies)
        self.assertEqual(music.tatums[:5], expected.tatums[:5])


class TestMidiNotes(TestCase):
    """The notes are read with 480 ticks per beat: one beat is 500 ms at the default tempo."""

    def _notes(self, *tracks):
        midi = MidiFile(ticks_per_beat=480, type=1)
        for events in tracks:
            track = MidiTrack()
            midi.tracks.append(track)
            track.extend(events)
        handle, path = tempfile.mkstemp(suffix='.mid')
        os.close(handle)
        self.addCleanup(os.remove, path)
        midi.save(path)
        notes = MidiConverter(file=path, output=path + '.txt').get_notes()
        return sorted(Note(*[round(value) for value in note]) for note in notes)

    def test_note_on_without_velocity_ends_a_note(self):
        notes = self._notes([
            Message('note_on', note=60, velocity=64, time=0),
            Message('note_off', note=60, velocity=0, time=480),
            Message('note_on', note=62, velocity=64, time=0),
            Message('note_on', note=62, velocity=0, time=240),
            # Never ends: it is not a note
            Message('note_on', note=64, velocity=64, time=0),
        ])
        self.assertEqual(notes, [Note(60, 0, 0, 500, 0), Note(62, 500, 500, 750, 0)])

    def test_times_follow_the_tempo_changes(self):
        notes = self._notes([
            Message('note_on', note=60, velocity=64, time=0),
            Message('note_off', note=60, velocity=0, time=480),
            # Twice as slow from the second beat on
            MetaMessage('set_tempo', tempo=1_000_000, time=0),
            Message('note_on', note=62, velocity=64, time=0),
            Message('note_off', note=62, velocity=0, time=480),
            Message('note_on', note=64, velocity=64, time=0),
            Message('note_off', note=64, velocity=0, time=240),
        ])
        self.assertEqual(notes, [Note(60, 0, 0, 500, 0), Note(62, 500, 500, 1500, 0), Note(64, 1500, 1500, 2000, 0)])

    def test_the_tempo_track_sets_the_time_of_every_track(self):
        notes = self._notes(
            [MetaMessage('set_tempo', tempo=250_000, time=0)],
            [Message('note_on', note=60, velocity=64, time=480), Message('note_off', note=60, velocity=0, time=480)],
        )
        self.assertEqual(notes, [Note(60, 250, 250, 500, 0)])

    def test_each_track_channel_and_program_is_a_voice(self):
        notes = self._notes(
            [
                Message('note_on', channel=0, note=60, velocity=64, time=0),
                Message('note_off', channel=0, note=60, velocity=0, time=480),
                Message('note_on', channel=1, note=61, velocity=64, time=0),
                Message('note_off', channel=1, note=61, velocity=0, time=480),
                Message('program_change', channel=0, program=40, time=0),
                Message('note_on', channel=0, note=62, velocity=64, time=0),
                Message('note_off', channel=0, note=62, velocity=0, time=480),
            ],
            [
                Message('note_on', channel=0, note=63, velocity=64, time=0),
                Message('note_off', channel=0, note=63, velocity=0, time=480),
            ],
        )
        self.assertEqual([(note.pitch, note.voice) for note in notes], [(60, 0), (61, 1), (62, 2), (63, 3)])

    def test_repeated_pitch_which_restarts_when_it_ends(self):
        notes = self._notes([
            Message('note_on', note=60, velocity=64, time=0),
            # The note ends and starts again at the same tick, in the "wrong" order
            Message('note_on', note=60, velocity=64, time=480),
            Message('note_off', note=60, velocity=0, time=0),
            Message('note_off', note=60, velocity=0, time=480),
        ])
        self.assertEqual(notes, [Note(60, 0, 0, 500, 0), Note(60, 500, 500, 1000, 0)])

    def test_file_which_is_not_midi(self):
        handle, path = tempfile.mkstemp(suffix='.mid')
        with os.fdopen(handle, 'w') as file:
            file.write('this is not a MIDI file')
        self.addCleanup(os.remove, path)
        self.assertFalse(MidiConverter(file=path, output=path + '.txt').is_valid_file())
        self.assertTrue(
            MidiConverter(file=os.path.join(MIDI_DIR, 'target.mid'), output=path + '.txt').is_valid_file()
        )
