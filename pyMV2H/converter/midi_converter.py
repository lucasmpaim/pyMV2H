from pyMV2H.converter.base import BaseConverter
import pretty_midi
from mido import MidiFile
from pyMV2H.utils.types import Tatum, Note, TimeSignature, Hierarchy, Key


def key_tonic(key_name: str) -> int:
    """
    The pitch class of the tonic (0 for C, up to 11 for B) of a key as mido names it: 'C', 'F#m', 'Bb', ...
    """
    natural = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}[key_name[0]]
    accidental = {'#': 1, 'b': -1}.get(key_name[1:2], 0)
    return (natural + accidental) % 12


class MidiConverter(BaseConverter):

    def is_valid_file(self) -> bool:
        try:
            pretty_midi.PrettyMIDI(midi_file=self.file)
            return True
        except OSError:
            return False

    def get_tatum(self) -> list:
        mido_midi = MidiFile(self.file)
        micro_seconds_per_quarter = 500000  # Midi default value

        for event in mido_midi:
            if event.type == 'set_tempo':
                micro_seconds_per_quarter = event.tempo

        time_signature = self._midi_time_signature

        milli_seconds_per_quarter = micro_seconds_per_quarter / 1_000
        milli_per_sub_beat = self.get_millis_per_sub_beat(milli_seconds_per_quarter, time_signature)
        current_time = 0.0
        file_duration = int(mido_midi.length * 1_000)
        tatums = list()
        while current_time <= file_duration:
            tatums.append(
                Tatum(current_time)
            )
            current_time += milli_per_sub_beat
        return tatums

    def get_notes(self) -> list:
        midi = pretty_midi.PrettyMIDI(midi_file=self.file)
        notes = list()
        for voice, instrument in enumerate(midi.instruments):
            for note in instrument.notes:
                notes.append(
                    Note(note.pitch,
                         note.start * 1_000,
                         note.start * 1_000,
                         note.end * 1_000,
                         voice)
                )
        return notes

    def get_millis_per_sub_beat(self,
                               milli_seconds_per_quarter: float,
                               time_signature: TimeSignature) -> float:
        return milli_seconds_per_quarter / self.sub_beats_per_quarter(time_signature)

    def sub_beats_per_quarter(self, time_signature: TimeSignature) -> float:
        return (
            time_signature.denominator / 2
            if time_signature.numerator < 4 or time_signature.numerator % 3 != 0
            else
            time_signature.denominator / 4
        )

    @property
    def _midi_time_signature(self) -> TimeSignature:
        time_signature = TimeSignature(4, 4)  # create default time signature 4/4
        mido_midi = MidiFile(self.file)
        for event in mido_midi:
            if event.type == 'time_signature':
                return TimeSignature(event.numerator, event.denominator)
        return time_signature

    def get_key_signature(self) -> list:
        mido_midi = MidiFile(self.file)
        # One key for each time: the tracks of a file usually repeat the key signature
        keys_by_time = dict()
        seconds = 0.
        for event in mido_midi:
            # The time of an event is the time since the event before it
            seconds += event.time
            if event.type == 'key_signature':
                time = round(seconds * 1_000)
                keys_by_time[time] = Key(key_tonic(event.key), not event.key.endswith('m'), time)
        return list(keys_by_time.values())

    def get_hierarchy(self) -> Hierarchy:
        time_signature = self._midi_time_signature
        beats_per_measure = time_signature.numerator
        sub_beats_per_beat = 2
        if time_signature.numerator > 3 and time_signature.numerator % 3 == 0:
            beats_per_measure = time_signature.numerator / 3
            sub_beats_per_beat = 3
        return Hierarchy(beats_per_measure, sub_beats_per_beat, 1, 0, 0)
