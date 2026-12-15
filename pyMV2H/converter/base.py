import abc
import math
import os

from pyMV2H.utils.comparators import note_sort_key
from pyMV2H.utils.types import Hierarchy, Key


def round_half_up(value) -> int:
    """
    Round to the nearest integer, and a half up as the original MV2H does: round() gives the even
    neighbour, so 12812.5 would be 12812 where the files of the original have 12813.
    """
    return math.floor(value + 0.5)


class BaseConverter(abc.ABC):
    """
    Writes a piece of music in the MV2H text format. A subclass reads it from some other format.
    """

    def __init__(self, file, output=None):
        if not os.path.exists(file):
            raise FileNotFoundError(file)
        self.file = file
        self.output = output

    @abc.abstractmethod
    def is_valid_file(self) -> bool:
        pass

    @abc.abstractmethod
    def get_tatum(self) -> list:
        pass

    @abc.abstractmethod
    def get_notes(self) -> list:
        pass

    @abc.abstractmethod
    def get_hierarchy(self) -> Hierarchy:
        pass

    @abc.abstractmethod
    def get_key_signature(self) -> list:
        pass

    def to_music(self, round_times: bool = True):
        """
        Create the Music of the file directly, without writing it.

        :param round_times: round the times to whole milliseconds, as they are when they are written.
         The Music is then the same that Music.from_file reads from the file convert_file writes, which is
         what the scores of MV2H are defined on. Without it the notes keep the exact times of the file.
        """
        from pyMV2H.utils.music import Music
        from pyMV2H.utils.types import Note, Tatum

        hierarchy = self.get_hierarchy()
        notes = self.get_notes()
        if not round_times:
            # Only the notes: the tatums, which are computed and not read, stay as in the written file
            return Music(
                tatums=[Tatum(round_half_up(tatum.time)) for tatum in self.get_tatum()],
                keys=self.get_key_signature(),
                notes=[Note(round_half_up(note.pitch), note.onset, note.score_onset, note.score_offset, note.voice)
                       for note in notes],
                hierarchies=[hierarchy._replace(time=round_half_up(hierarchy.time))],
            )
        return Music(
            tatums=[Tatum(round_half_up(tatum.time)) for tatum in self.get_tatum()],
            keys=self.get_key_signature(),
            notes=[Note(*[round_half_up(value) for value in note]) for note in notes],
            hierarchies=[hierarchy._replace(time=round_half_up(hierarchy.time))],
        )

    def convert_file(self):
        if self.output is None:
            raise ValueError('No output file was given to the converter')
        hierarchy = self.get_hierarchy()

        with open(self.output, 'w') as output:
            for note in sorted(self.get_notes(), key=note_sort_key):
                output.write(
                    f'Note {round_half_up(note.pitch)} {round_half_up(note.onset)} {round_half_up(note.score_onset)} '
                    f'{round_half_up(note.score_offset)} {round_half_up(note.voice)}\n'
                )
            for tatum in self.get_tatum():
                output.write(f'Tatum {round_half_up(tatum.time)}\n')
            output.write(
                f'Hierarchy {hierarchy.beats_per_bar},{hierarchy.sub_beats_per_beat} '
                f'{hierarchy.tatums_per_sub_beat} a={hierarchy.anacrusis_length} {hierarchy.time}\n'
            )
            for key in self.get_key_signature():
                output.write(f'{self._convert_key_to_line(key)}\n')

    def _convert_key_to_line(self, key: Key) -> str:
        tonality = 'Maj' if key.is_major else 'Min'
        return f'Key {key.tonic} {tonality} {key.time}'
