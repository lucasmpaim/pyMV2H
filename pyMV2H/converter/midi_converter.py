from functools import cached_property

import pretty_midi
from mido import MidiFile

from pyMV2H.converter.base import BaseConverter
from pyMV2H.utils.types import Tatum, Note, TimeSignature, Hierarchy, Key

# The tempo of a MIDI file which does not set one, in microseconds per quarter note
DEFAULT_TEMPO = 500_000


def key_tonic(key_name: str) -> int:
    """
    The pitch class of the tonic (0 for C, up to 11 for B) of a key as mido names it: 'C', 'F#m', 'Bb', ...
    """
    natural = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}[key_name[0]]
    accidental = {'#': 1, 'b': -1}.get(key_name[1:2], 0)
    return (natural + accidental) % 12


class MidiConverter(BaseConverter):
    """
    Converts a MIDI file. Each instrument is a voice.
    One tempo and one time signature are assumed for the whole file: the last tempo and the first
    time signature it sets.
    """

    @cached_property
    def _pretty_midi(self) -> pretty_midi.PrettyMIDI:
        return pretty_midi.PrettyMIDI(midi_file=self.file)

    @cached_property
    def _meta(self) -> dict:
        """
        The tempo, time signature, keys and length of the file, from one pass over its events.
        """
        meta = dict(tempo=DEFAULT_TEMPO, time_signature=None, keys=dict(), seconds=0.)

        # Iterating a MidiFile merges its tracks; the time of an event is the time since the one before it
        for event in MidiFile(self.file):
            meta['seconds'] += event.time
            if event.type == 'set_tempo':
                meta['tempo'] = event.tempo
            elif event.type == 'time_signature' and meta['time_signature'] is None:
                meta['time_signature'] = TimeSignature(event.numerator, event.denominator)
            elif event.type == 'key_signature':
                # One key for each time: the tracks of a file usually repeat the key signature
                time = round(meta['seconds'] * 1_000)
                meta['keys'][time] = Key(key_tonic(event.key), not event.key.endswith('m'), time)

        if meta['time_signature'] is None:
            meta['time_signature'] = TimeSignature(4, 4)
        return meta

    def is_valid_file(self) -> bool:
        try:
            self._pretty_midi
            return True
        except OSError:
            return False

    def get_notes(self) -> list:
        return [
            Note(note.pitch, note.start * 1_000, note.start * 1_000, note.end * 1_000, voice)
            for voice, instrument in enumerate(self._pretty_midi.instruments)
            for note in instrument.notes
        ]

    def get_tatum(self) -> list:
        milli_seconds_per_quarter = self._meta['tempo'] / 1_000
        milli_per_sub_beat = self.get_millis_per_sub_beat(milli_seconds_per_quarter, self._meta['time_signature'])
        file_duration = int(self._meta['seconds'] * 1_000)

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
        return list(self._meta['keys'].values())

    def get_hierarchy(self) -> Hierarchy:
        time_signature = self._meta['time_signature']
        if self._is_compound(time_signature):
            # 6/8, 9/8, 12/8...: each beat is 3 sub beats
            return Hierarchy(time_signature.numerator // 3, 3, 1, 0, 0)
        return Hierarchy(time_signature.numerator, 2, 1, 0, 0)

    @staticmethod
    def _is_compound(time_signature: TimeSignature) -> bool:
        return time_signature.numerator > 3 and time_signature.numerator % 3 == 0
