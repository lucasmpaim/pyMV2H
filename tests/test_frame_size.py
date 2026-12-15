"""
Tests for putting the notes of a transcription back on the frames of the model which wrote them.

A model which works on frames of 32 ms writes notes which start and end at multiples of 32 ms. A MIDI
file at 480 ticks per beat and 120 BPM counts in ticks of 1.0417 ms, so those times are stored at the
nearest tick and some come back one millisecond off.
"""

import contextlib
import io
import json
import os
import tempfile
from unittest import TestCase

from mido import Message, MetaMessage, MidiFile, MidiTrack

import pyMV2H
from pyMV2H import Hierarchy, Key, Music, Note, Tatum
from pyMV2H.cli import main

FRAME = 32


def write_midi(path: str, notes: list, ticks_per_beat: int = 480):
    """
    Write notes, with their times in milliseconds, as a transcription program does:
    at 120 BPM, each time at the nearest tick.
    """
    milliseconds_per_tick = 500 / ticks_per_beat
    events = []
    for note in notes:
        events.append((round(note.onset / milliseconds_per_tick), note.pitch, 80))
        events.append((round(note.score_offset / milliseconds_per_tick), note.pitch, 0))
    # The end of a note before the start of the next one at the same tick
    events.sort(key=lambda event: (event[0], event[2]))

    track = MidiTrack([MetaMessage('set_tempo', tempo=500_000, time=0)])
    previous = 0
    for tick, pitch, velocity in events:
        track.append(Message('note_on' if velocity else 'note_off', note=pitch, velocity=velocity, time=tick - previous))
        previous = tick
    midi = MidiFile(ticks_per_beat=ticks_per_beat, type=1)
    midi.tracks.append(track)
    midi.save(path)


def moved_by_the_file(time: int, ticks_per_beat: int = 480) -> int:
    """
    The time a note written at `time` milliseconds is read back at:
    the nearest tick, then the nearest millisecond.
    """
    milliseconds_per_tick = 500 / ticks_per_beat
    return int(round(time / milliseconds_per_tick) * milliseconds_per_tick + 0.5)


def grid_notes(count: int = 400, frame: float = FRAME) -> list:
    """Notes of one to five frames, one after the other, each on another pitch than the one before."""
    notes, start = list(), 0
    for index in range(count):
        length = 1 + index % 5
        notes.append(Note(48 + index % 24, start * frame, start * frame, (start + length) * frame, 0))
        start += length
    return notes


class FrameSizeTestCase(TestCase):

    def midi_of(self, notes: list, ticks_per_beat: int = 480) -> str:
        handle, path = tempfile.mkstemp(suffix='.mid')
        os.close(handle)
        self.addCleanup(os.remove, path)
        write_midi(path, notes, ticks_per_beat)
        return path


class TestQuantized(FrameSizeTestCase):

    def test_a_midi_file_moves_some_notes_off_their_frames(self):
        # The problem this is for: a tick of 1.0417 ms cannot hold a time every 32 ms
        notes = Music.from_file(self.midi_of(grid_notes())).notes
        off_the_grid = [note for note in notes if note.onset % FRAME or note.score_offset % FRAME]
        self.assertGreater(len(off_the_grid), len(notes) / 2)
        for note in notes:
            # Half a tick away from its frame at most
            self.assertLess(abs(note.onset - FRAME * round(note.onset / FRAME)), 0.53)

        # And once rounded to milliseconds, one millisecond away for some
        rounded = Music.from_file(self.midi_of(grid_notes()), round_times=True).notes
        off_the_grid = [note for note in rounded if note.onset % FRAME or note.score_offset % FRAME]
        self.assertGreater(len(off_the_grid), 0)
        self.assertLess(len(off_the_grid), len(rounded) / 4)
        for note in rounded:
            self.assertIn(note.onset % FRAME, (0, 1, FRAME - 1))

    def test_quantized_puts_every_note_back_on_its_frame(self):
        expected = Music([], [], grid_notes(), []).notes
        music = Music.from_file(self.midi_of(grid_notes()))
        self.assertNotEqual(music.notes, expected)
        self.assertEqual(music.quantized(FRAME).notes, expected)

    def test_any_resolution_of_the_file(self):
        expected = Music([], [], grid_notes(), []).notes
        for ticks_per_beat in (96, 220, 384, 480, 960, 1000):
            with self.subTest(ticks_per_beat=ticks_per_beat):
                music = Music.from_file(self.midi_of(grid_notes(), ticks_per_beat))
                self.assertEqual(music.quantized(FRAME).notes, expected)

    def test_frame_which_is_not_a_whole_number_of_milliseconds(self):
        # 44.1 kHz audio with a hop of 512 samples
        frame = 1000 * 512 / 44_100
        expected = Music([], [], grid_notes(frame=frame), []).notes
        quantized = Music.from_file(self.midi_of(grid_notes(frame=frame))).quantized(frame).notes
        self.assertEqual(len(quantized), len(expected))
        for note, expected_note in zip(quantized, expected):
            self.assertEqual(note.pitch, expected_note.pitch)
            self.assertAlmostEqual(note.onset, expected_note.onset, places=6)
            self.assertAlmostEqual(note.score_offset, expected_note.score_offset, places=6)

    def test_a_time_goes_to_the_nearest_frame(self):
        notes = [Note(60, 15, 15, 48, 0), Note(62, 16, 16, 47, 0), Note(64, 17, 17, 81, 0)]
        quantized = Music([], [], notes, []).quantized(FRAME).notes
        self.assertEqual(
            sorted((note.pitch, note.onset, note.score_onset, note.score_offset) for note in quantized),
            [(60, 0, 0, 64), (62, 32, 32, 32), (64, 32, 32, 96)]
        )

    def test_only_the_notes_move_and_the_music_itself_does_not_change(self):
        music = Music([Tatum(250), Tatum(501)], [Key(0, True, 7)], [Note(60, 33, 33, 65, 1)], [Hierarchy(4, 2, 1, 0, 3)])
        music.file_name = 'piece.mid'
        quantized = music.quantized(FRAME)

        self.assertEqual(music.notes, [Note(60, 33, 33, 65, 1)])
        self.assertEqual(quantized.notes, [Note(60, 32, 32, 64, 1)])
        self.assertEqual(quantized.tatums, music.tatums)
        self.assertEqual(quantized.keys, music.keys)
        self.assertEqual(quantized.hierarchies, music.hierarchies)
        self.assertEqual(quantized.file_name, 'piece.mid')
        self.assertEqual(len(quantized.voices), 2)

    def test_frame_size_must_be_positive(self):
        music = Music([], [], [Note(60, 0, 0, 500, 0)], [])
        for frame_size in (0, -32, float('nan')):
            with self.assertRaises(ValueError):
                music.quantized(frame_size)


class TestTranscriptionFrameSize(FrameSizeTestCase):

    def setUp(self):
        # The reference has notes of 320 ms. The transcription ends each one 64 ms late: exactly the
        # tolerance of 20% of the duration, where one millisecond decides. And each one ends on a frame
        # which a file of 480 ticks per beat gives back one millisecond off.
        moved_frames = [frame for frame in range(12, 3000) if moved_by_the_file(frame * FRAME) != frame * FRAME]
        self.assertGreater(len(moved_frames), 50)
        self.reference = [
            Note(60 + index % 12, (frame - 12) * FRAME, (frame - 12) * FRAME, (frame - 2) * FRAME, 0)
            for index, frame in enumerate(moved_frames)
        ]
        self.transcription = [note._replace(score_offset=note.score_offset + 2 * FRAME) for note in self.reference]
        self.reference_midi = self.midi_of(self.reference, ticks_per_beat=500)
        self.transcription_midi = self.midi_of(self.transcription)
        # The reference on its frames too, as labels which were made from frames are
        self.reference_music = Music.from_file(self.reference_midi).quantized(FRAME)
        self.on_the_frames = pyMV2H.note_f1(
            Music([], [], self.reference, []), Music([], [], self.transcription, []), offset_ratio=0.2
        )

    def test_the_reference_file_holds_its_times(self):
        # 500 ticks per beat at 120 BPM: a tick is a millisecond
        expected = Music([], [], self.reference, []).notes
        self.assertEqual(Music.from_file(self.reference_midi, round_times=True).notes, expected)
        for note, expected_note in zip(Music.from_file(self.reference_midi).notes, expected):
            self.assertAlmostEqual(note.onset, expected_note.onset, places=9)
            self.assertAlmostEqual(note.score_offset, expected_note.score_offset, places=9)

    def test_without_it_the_file_changes_the_score(self):
        from_file = pyMV2H.note_f1(self.reference_midi, self.transcription_midi, offset_ratio=0.2)
        self.assertNotEqual(from_file, self.on_the_frames)

    def test_note_f1_is_the_score_of_the_notes_on_their_frames(self):
        score = pyMV2H.note_f1(
            self.reference_music, self.transcription_midi, offset_ratio=0.2, transcription_frame_size=FRAME
        )
        self.assertEqual(score, self.on_the_frames)
        self.assertGreater(score.f1, 0.)
        self.assertLess(score.f1, 1.)

    def test_only_the_transcription_is_moved(self):
        # A reference which is not on the frames stays where it is
        reference = [note._replace(onset=note.onset + 10, score_onset=note.score_onset + 10) for note in self.reference]
        reference_midi = self.midi_of(reference, ticks_per_beat=500)
        score = pyMV2H.note_f1(reference_midi, self.transcription_midi, transcription_frame_size=FRAME)
        expected = pyMV2H.note_f1(Music([], [], reference, []), Music([], [], self.transcription, []))
        self.assertEqual(score, expected)

    def test_a_music_is_moved_too(self):
        transcription = Music.from_file(self.transcription_midi)
        score = pyMV2H.note_f1(self.reference_music, transcription, offset_ratio=0.2, transcription_frame_size=FRAME)
        self.assertEqual(score, self.on_the_frames)

    def test_compare(self):
        expected = pyMV2H.compare(Music([], [], self.reference, []), Music([], [], self.transcription, []))
        result = pyMV2H.compare(self.reference_midi, self.transcription_midi, transcription_frame_size=FRAME)
        self.assertEqual(result.multi_pitch, expected.multi_pitch)
        self.assertEqual(result.note_value, expected.note_value)

    def test_command_line(self):
        def run(*argv):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                main(list(argv))
            return json.loads(output.getvalue())

        files = ('-g', self.reference_midi, '-t', self.transcription_midi, '--json')
        score = run('f1', *files, '--offset-ratio', '0.2', '--transcription-frame-size', '32')
        expected = pyMV2H.note_f1(
            self.reference_midi, self.transcription_midi, offset_ratio=0.2, transcription_frame_size=FRAME
        )
        self.assertEqual(score['f1'], expected.f1)
        self.assertNotEqual(run('f1', *files, '--offset-ratio', '0.2')['f1'], expected.f1)

        expected = pyMV2H.compare(self.reference_midi, self.transcription_midi, transcription_frame_size=FRAME)
        self.assertEqual(run('compare_files', *files, '--transcription-frame-size', '32')['mv2h'], expected.mv2h)
