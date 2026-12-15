import math
from operator import attrgetter

from pyMV2H.utils.comparators import note_sort_key
from pyMV2H.utils.types import Note, Tatum, Key, Hierarchy, text_to_time
from pyMV2H.utils.voice import Voice


def round_half_up(value) -> int:
    """
    Round to the nearest integer, and a half up as the original MV2H does: round() gives the even
    neighbour, so 12812.5 would be 12812 where the files of the original have 12813.
    """
    return math.floor(value + 0.5)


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

    def __init__(self, tatums, keys, notes, hierarchies):
        self.file_name = None
        self.tatums = _one_per_time(tatums)
        self.keys = _one_per_time(keys)
        self.notes = sorted(notes, key=note_sort_key)
        self.hierarchies = _one_per_time(hierarchies)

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
            [note.score_offset for note in self.notes] +
            [key.time for key in self.keys] +
            [tatum.time for tatum in self.tatums]
        )

    @classmethod
    def from_file(cls, file_name, round_times: bool = False):
        """
        Read a file in the MV2H text format, as written by the converters, or a MIDI file.
        In a text file, the lines which are not a Note, a Tatum, a Key or a Hierarchy are ignored.

        :param round_times: round the times to whole milliseconds, as the original MV2H has them: see
         from_midi. A text file which was written with whole milliseconds has them already.

        A MIDI file is converted each time it is read. To compare the same file many times it is faster
        to convert it once (`pyMV2H midi_converter`, or MidiConverter.convert_file) and read the text file.
        """
        with open(file_name, 'rb') as file:
            # Every MIDI file starts with these four bytes
            if file.read(4) == b'MThd':
                return cls.from_midi(file_name, round_times)

        tatums, keys, notes, hierarchies = list(), list(), list(), list()

        with open(file_name, 'r') as file:
            for line in file:
                fields = line.split()
                if len(fields) == 0:
                    continue
                kind, values = fields[0], fields[1:]

                if kind == 'Note':
                    # Note 47 46000 46000 46474 1
                    pitch, onset, score_onset, score_offset, voice = values
                    notes.append(Note(
                        int(pitch), text_to_time(onset, True), text_to_time(score_onset, True),
                        text_to_time(score_offset, True), int(voice)
                    ))
                elif kind == 'Tatum':
                    # Tatum 3750
                    tatums.append(Tatum(text_to_time(values[0])))
                elif kind == 'Key':
                    # Key 0 Maj 0
                    keys.append(cls._parse_key(values))
                elif kind == 'Hierarchy':
                    hierarchies.append(cls._parse_hierarchy(values))

        if round_times:
            tatums = [Tatum(round_half_up(tatum.time)) for tatum in tatums]
            keys = [key._replace(time=round_half_up(key.time)) for key in keys]
            notes = [Note(*[round_half_up(value) for value in note]) for note in notes]
            hierarchies = [hierarchy._replace(time=round_half_up(hierarchy.time)) for hierarchy in hierarchies]

        music = cls(tatums, keys, notes, hierarchies)
        music.file_name = file_name
        return music

    @classmethod
    def from_midi(cls, file_name, round_times: bool = False):
        """
        Convert a MIDI file, without writing the converted file.

        The notes have the exact times of the MIDI file, the ones pretty_midi gives. That is what the F1
        score of the notes needs to be the one of mir_eval, for which a note 50.4 ms away from its
        reference is wrong.

        :param round_times: round the times to whole milliseconds, as a converted text file and the
         original MV2H have them. That note is then 50 ms away, and right.
        """
        # Imported here: reading MIDI is not needed for the text files
        from pyMV2H.converter.midi_converter import MidiConverter

        music = MidiConverter(file=file_name).to_music(round_times)
        music.file_name = file_name
        return music

    def quantized(self, frame_size: float) -> 'Music':
        """
        Create a copy of this music with the times of its notes moved to the nearest frame.

        The notes of a model which works on frames start and end on a grid: every 32 ms for frames of
        32 ms. A MIDI file cannot always hold those times. It counts in ticks, and at 480 ticks per beat
        and 120 BPM a tick is 1.0417 ms: 32 ms is 30.72 ticks, the note is written at the nearest tick,
        and it is read back up to a millisecond away from where the model put it. That is enough to
        change the F1 score of a note which is off by exactly its tolerance, as happens on a grid.
        Giving the size of the frame puts each note back on the frame it came from.

        :param frame_size: the time between two frames of the model, in milliseconds
         (1000 / frames per second: 32 for 16 kHz audio with a hop of 512 samples)
        :return: a new Music; this one does not change
        """
        if not frame_size > 0:
            raise ValueError(f'The frame size must be over 0 milliseconds, not {frame_size}')

        def nearest_frame(time):
            return math.floor(time / frame_size + 0.5) * frame_size

        notes = [
            Note(note.pitch, nearest_frame(note.onset), nearest_frame(note.score_onset),
                 nearest_frame(note.score_offset), note.voice)
            for note in self.notes
        ]
        music = Music(self.tatums, self.keys, notes, self.hierarchies)
        music.file_name = self.file_name
        return music

    @staticmethod
    def _parse_key(values: list) -> Key:
        # Key 0 Maj 0 (the time is optional)
        time = text_to_time(values[2]) if len(values) > 2 else 0
        return Key(int(values[0]), values[1].lower() == 'maj', time)

    @staticmethod
    def _parse_hierarchy(values: list) -> Hierarchy:
        # Hierarchy 3,2 1 a=0 0 (the time is optional)
        beats_per_bar, sub_beats_per_beat = values[0].split(',')
        time = text_to_time(values[3]) if len(values) > 3 else 0
        return Hierarchy(
            int(beats_per_bar), int(sub_beats_per_beat), int(values[1]), int(values[2].replace('a=', '')), time
        )
