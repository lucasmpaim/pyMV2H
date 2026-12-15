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

    def __init__(self, file, output):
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

    def convert_file(self):
        hierarchy = self.get_hierarchy()

        with open(self.output, 'w') as output:
            for note in sorted(self.get_notes(), key=note_sort_key):
                output.write(
                    f'Note {round_half_up(note.pitch)} {round_half_up(note.on)} {round_half_up(note.on_val)} '
                    f'{round_half_up(note.off_val)} {round_half_up(note.voice)}\n'
                )
            for tatum in self.get_tatum():
                output.write(f'Tatum {round_half_up(tatum.time)}\n')
            output.write(
                f'Hierarchy {hierarchy.bpb},{hierarchy.sbpb} {hierarchy.tpsb} a={hierarchy.al} {hierarchy.time}\n'
            )
            for key in self.get_key_signature():
                output.write(f'{self._convert_key_to_line(key)}\n')

    def _convert_key_to_line(self, key: Key) -> str:
        tonality = 'Maj' if key.is_major else 'Min'
        return f'Key {key.tonic} {tonality} {key.time}'
