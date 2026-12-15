from bisect import bisect_right
from collections import defaultdict
from functools import cached_property
from typing import NamedTuple

from mido import MidiFile

from pyMV2H.converter.base import BaseConverter
from pyMV2H.utils.types import Tatum, Note, TimeFromSeconds, TimeSignature, Hierarchy, Key

# The tempo of a MIDI file which does not set one, in microseconds per quarter note
DEFAULT_TEMPO = 500_000


class MidiMeta(NamedTuple):
    """What a MIDI file says about its music, apart from the notes."""
    #: Microseconds per quarter note: the last tempo of the file
    tempo: int
    #: The first time signature of the file
    time_signature: TimeSignature
    keys: list
    #: The length of the file
    seconds: float


def key_tonic(key_name: str) -> int:
    """
    The pitch class of the tonic (0 for C, up to 11 for B) of a key as mido names it: 'C', 'F#m', 'Bb', ...
    """
    natural = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}[key_name[0]]
    accidental = {'#': 1, 'b': -1}.get(key_name[1:2], 0)
    return (natural + accidental) % 12


class MidiConverter(BaseConverter):
    """
    Converts a MIDI file. Each instrument (a program on a channel of a track) is a voice.
    One tempo and one time signature are assumed for the whole file: the last tempo and the first
    time signature it sets.
    """

    @cached_property
    def _midi(self) -> MidiFile:
        return MidiFile(self.file)

    @cached_property
    def _meta(self) -> 'MidiMeta':
        """
        The tempo, time signature, keys and length of the file, from one pass over its events.
        """
        tempo = DEFAULT_TEMPO
        time_signature = None
        keys: dict = dict()
        seconds = 0.

        # Iterating a MidiFile merges its tracks; the time of an event is the time since the one before it
        for event in self._midi:
            seconds += event.time
            if event.type == 'set_tempo':
                tempo = event.tempo
            elif event.type == 'time_signature' and time_signature is None:
                if seconds == 0 and (event.numerator, event.denominator) == (1, 1):
                    # MuseScore writes a 1/1 at the start of a file for a score without time signature.
                    # Like the original MV2H, take it as no time signature: 4/4, the default of MIDI.
                    time_signature = TimeSignature(4, 4)
                else:
                    time_signature = TimeSignature(event.numerator, event.denominator)
            elif event.type == 'key_signature':
                # One key for each time: the tracks of a file usually repeat the key signature
                time = round(seconds * 1_000)
                keys[time] = Key(key_tonic(event.key), not event.key.endswith('m'), time)

        return MidiMeta(tempo, time_signature or TimeSignature(4, 4), list(keys.values()), seconds)

    def is_valid_file(self) -> bool:
        try:
            self._midi
            return True
        except (OSError, EOFError, ValueError):
            return False

    def get_notes(self) -> list:
        seconds_of = self._tick_to_seconds()
        notes = list()
        # The voice of each instrument, numbered in the order of their first note
        voices: dict = dict()

        for track_index, track in enumerate(self._midi.tracks):
            programs: dict = defaultdict(int)
            # The ticks at which the notes that are sounding started, by channel and pitch
            open_notes: dict = dict()
            tick = 0

            for event in track:
                # The time of an event of a track is in ticks since the event before it
                tick += event.time

                if event.type == 'program_change':
                    programs[event.channel] = event.program
                elif event.type == 'note_on' and event.velocity > 0:
                    open_notes.setdefault((event.channel, event.note), list()).append(tick)
                elif event.type in ('note_off', 'note_on') and (event.channel, event.note) in open_notes:
                    # A note_on without velocity also ends a note. It ends every note of this pitch,
                    # except one which starts at this very tick.
                    starts = open_notes.pop((event.channel, event.note))
                    ended = [start for start in starts if start != tick]
                    if len(ended) > 0 and len(ended) < len(starts):
                        open_notes[(event.channel, event.note)] = [start for start in starts if start == tick]

                    for start in ended:
                        instrument = (programs[event.channel], event.channel, track_index)
                        voice = voices.setdefault(instrument, len(voices))
                        on, off = TimeFromSeconds(seconds_of(start)), TimeFromSeconds(seconds_of(tick))
                        notes.append(Note(event.note, on, on, off, voice))

        return notes

    def _tick_to_seconds(self):
        """
        Create the function which gives the time, in seconds, of a tick, following every tempo of the file.
        """
        ticks_per_beat = self._midi.ticks_per_beat
        tempo_changes = list()
        for track in self._midi.tracks:
            tick = 0
            for event in track:
                tick += event.time
                if event.type == 'set_tempo':
                    tempo_changes.append((tick, event.tempo))
        # Stable: the tempos of the same tick stay in the order of the file
        tempo_changes.sort(key=lambda change: change[0])

        # The tick each tempo starts at, and the seconds of one tick at that tempo
        starts, scales = [0], [60.0 / (120.0 * ticks_per_beat)]
        for tick, tempo in tempo_changes:
            scale = 60.0 / ((6e7 / tempo) * ticks_per_beat)
            if tick == 0:
                starts, scales = [0], [scale]
            elif scale != scales[-1]:
                starts.append(tick)
                scales.append(scale)

        # The time each tempo starts at
        start_seconds = [0]
        for index in range(1, len(starts)):
            start_seconds.append(start_seconds[-1] + scales[index - 1] * (starts[index] - starts[index - 1]))

        def seconds_of(tick: int) -> float:
            index = bisect_right(starts, tick) - 1
            return start_seconds[index] + scales[index] * (tick - starts[index])

        return seconds_of

    def get_tatum(self) -> list:
        milli_seconds_per_quarter = self._meta.tempo / 1_000
        milli_per_sub_beat = self.get_millis_per_sub_beat(milli_seconds_per_quarter, self._meta.time_signature)
        file_duration = int(self._meta.seconds * 1_000)

        tatums = list()
        current_time = 0.0
        while current_time <= file_duration:
            tatums.append(Tatum(current_time))
            current_time += milli_per_sub_beat
        return tatums

    def get_millis_per_sub_beat(self, milli_seconds_per_quarter: float, time_signature: TimeSignature) -> float:
        return milli_seconds_per_quarter / self.sub_beats_per_quarter(time_signature)

    def sub_beats_per_quarter(self, time_signature: TimeSignature) -> float:
        if self._is_compound(time_signature):
            return time_signature.denominator / 4
        return time_signature.denominator / 2

    def get_key_signature(self) -> list:
        return self._meta.keys

    def get_hierarchy(self) -> Hierarchy:
        time_signature = self._meta.time_signature
        if self._is_compound(time_signature):
            # 6/8, 9/8, 12/8...: each beat is 3 sub beats
            return Hierarchy(time_signature.numerator // 3, 3, 1, 0, 0)
        return Hierarchy(time_signature.numerator, 2, 1, 0, 0)

    @staticmethod
    def _is_compound(time_signature: TimeSignature) -> bool:
        return time_signature.numerator > 3 and time_signature.numerator % 3 == 0
