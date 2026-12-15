import abc
import os

from pyMV2H.utils.music import round_half_up
from pyMV2H.utils.types import Hierarchy, time_to_text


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

    def to_music(self, round_times: bool = False):
        """
        Create the Music of the file directly, without writing it.

        :param round_times: round the times to whole milliseconds, as they are when they are written:
         the Music is then the one Music.from_file reads from the file convert_file writes.
         By default the times are the exact ones of the file.
        """
        from pyMV2H.utils.music import Music
        from pyMV2H.utils.types import Note, Tatum

        hierarchy = self.get_hierarchy()
        if not round_times:
            return Music(self.get_tatum(), self.get_key_signature(), self.get_notes(), [hierarchy])

        return Music(
            tatums=[Tatum(round_half_up(tatum.time)) for tatum in self.get_tatum()],
            keys=[key._replace(time=round_half_up(key.time)) for key in self.get_key_signature()],
            notes=[Note(*[round_half_up(value) for value in note]) for note in self.get_notes()],
            hierarchies=[hierarchy._replace(time=round_half_up(hierarchy.time))],
        )

    def convert_file(self, round_times: bool = False):
        """
        Write the music of the file in the MV2H text format, in the output file.

        :param round_times: write the times as whole milliseconds, which is the format the original MV2H
         writes and the only one it reads. By default the times are written as they are, with their
         decimals: Music.from_file reads back the exact music of the file, and the scores of the text file
         are the ones of the file it was converted from.
        """
        if self.output is None:
            raise ValueError('No output file was given to the converter')

        music = self.to_music(round_times)
        with open(self.output, 'w') as output:
            for note in music.notes:
                times = ' '.join(time_to_text(time) for time in (note.onset, note.score_onset, note.score_offset))
                output.write(f'Note {note.pitch} {times} {note.voice}\n')
            for tatum in music.tatums:
                output.write(f'Tatum {time_to_text(tatum.time)}\n')
            for hierarchy in music.hierarchies:
                output.write(
                    f'Hierarchy {hierarchy.beats_per_bar},{hierarchy.sub_beats_per_beat} '
                    f'{hierarchy.tatums_per_sub_beat} a={hierarchy.anacrusis_length} {time_to_text(hierarchy.time)}\n'
                )
            for key in music.keys:
                output.write(f'Key {key.tonic} {"Maj" if key.is_major else "Min"} {time_to_text(key.time)}\n')
