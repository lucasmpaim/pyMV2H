from itertools import groupby
from operator import attrgetter

from pyMV2H.utils.convert_time import TimeConverter
from pyMV2H.utils.comparators import note_sort_key
from pyMV2H.utils.types import Note, Tatum, Key, Hierarchy
from pyMV2H.utils.voice import Voice


def _one_per_time(items) -> list:
    """
    Keep one item for each time, ordered by time.
    When several items share a time the last one wins, like in the original MV2H.
    """
    return sorted({item.time: item for item in items}.values(), key=attrgetter('time'))


class Music:
    """
    A piece of music: its notes (also split in voices), keys, tatums and metrical hierarchies.
    All the times are in milliseconds. There is at most one key, one tatum and one hierarchy
    for each time, and they are ordered by time.
    """

    def __init__(self, tatums, keys, notes, hierarchy):
        self.file_name = None
        self.tatums = _one_per_time(tatums)
        self.keys = _one_per_time(keys)
        self.notes = sorted(notes, key=note_sort_key)
        self.hierarchies = _one_per_time(hierarchy)

        # Create music voices
        self.voices = list()
        for note in self.notes:
            while note.voice >= len(self.voices):
                self.voices.append(Voice())
            self.voices[note.voice].add_note(note)
        for voice in self.voices:
            voice.create_connections()

        # The last time of the piece
        self.duration = max(
            [0.] +
            [note.off_val for note in self.notes] +
            [key.time for key in self.keys] +
            [tatum.time for tatum in self.tatums]
        )
        self._notes_by_onset = None

    @classmethod
    def from_file(cls, file_name):
        """
        Read a file in the MV2H text format, as written by the converters, or a MIDI file.
        In a text file, the lines which are not a Note, a Tatum, a Key or a Hierarchy are ignored.

        A MIDI file is converted each time it is read. To compare the same file many times it is faster
        to convert it once (`pyMV2H midi_converter`, or MidiConverter.convert_file) and read the text file.
        """
        with open(file_name, 'rb') as file:
            # Every MIDI file starts with these four bytes
            if file.read(4) == b'MThd':
                return cls.from_midi(file_name)

        tatums, keys, notes, hierarchies = list(), list(), list(), list()

        with open(file_name, 'r') as file:
            for line in file:
                fields = line.split()
                if len(fields) == 0:
                    continue
                kind, values = fields[0], fields[1:]

                if kind == 'Note':
                    # Note 47 46000 46000 46474 1
                    notes.append(Note(*[int(value) for value in values]))
                elif kind == 'Tatum':
                    # Tatum 3750
                    tatums.append(Tatum(int(values[0])))
                elif kind == 'Key':
                    # Key 0 Maj 0
                    keys.append(cls._parse_key(values))
                elif kind == 'Hierarchy':
                    hierarchies.append(cls._parse_hierarchy(values))

        music = cls(tatums, keys, notes, hierarchies)
        music.file_name = file_name
        return music

    @classmethod
    def from_midi(cls, file_name):
        """
        Convert a MIDI file, without writing the converted file.
        """
        # Imported here: reading MIDI is not needed for the text files
        from pyMV2H.converter.midi_converter import MidiConverter

        music = MidiConverter(file=file_name).to_music()
        music.file_name = file_name
        return music

    @staticmethod
    def _parse_key(values: list) -> Key:
        # Key 0 Maj 0 (the time is optional)
        time = int(values[2]) if len(values) > 2 else 0
        return Key(int(values[0]), values[1].lower() == 'maj', time)

    @staticmethod
    def _parse_hierarchy(values: list) -> Hierarchy:
        # Hierarchy 3,2 1 a=0 0 (the time is optional)
        beats_per_bar, sub_beats_per_beat = values[0].split(',')
        time = int(values[3]) if len(values) > 3 else 0
        return Hierarchy(
            int(beats_per_bar), int(sub_beats_per_beat), int(values[1]), int(values[2].replace('a=', '')), time
        )

    def get_notes_grouped_by_onset(self) -> list:
        """
        The notes in lists of consecutive notes which share an onset time.
        """
        if self._notes_by_onset is None:
            self._notes_by_onset = [list(group) for _, group in groupby(self.notes, key=attrgetter('on'))]
        return self._notes_by_onset

    def align(self, p_music, alignment: list):
        """
        Create a copy of this music with its times converted to the clock of p_music.

        :param p_music: the music to align with
        :param alignment: for each list of p_music.get_notes_grouped_by_onset(), the index of the list of
         this music which it is aligned with, or -1
        """
        convert_time = TimeConverter(p_music, self, alignment)

        new_notes = [
            Note(
                note.pitch,
                convert_time(note.on),
                convert_time(note.on_val),
                convert_time(note.off_val),
                note.voice
            ) for note in self.notes
        ]

        new_hierarchies = [
            Hierarchy(
                hierarchy.bpb,
                hierarchy.sbpb,
                hierarchy.tpsb,
                hierarchy.al,
                convert_time(hierarchy.time),
            ) for hierarchy in self.hierarchies
        ]

        new_tatums = [Tatum(convert_time(tatum.time)) for tatum in self.tatums]

        new_keys = [Key(key.tonic, key.is_major, convert_time(key.time)) for key in self.keys]

        return Music(new_tatums, new_keys, new_notes, new_hierarchies)
