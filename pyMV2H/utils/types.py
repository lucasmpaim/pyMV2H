"""
The values a piece of music is made of. All the times are in milliseconds.
"""
from typing import NamedTuple


class Note(NamedTuple):
    pitch: int
    #: The time the note starts in the performance
    onset: int
    #: The time the note starts in the score (quantized)
    score_onset: int
    #: The time the note ends in the score (quantized)
    score_offset: int
    voice: int


class Tatum(NamedTuple):
    time: int


class Hierarchy(NamedTuple):
    beats_per_bar: int
    sub_beats_per_beat: int
    tatums_per_sub_beat: int
    #: The length of the anacrusis (the incomplete first bar), in tatums
    anacrusis_length: int
    time: int = 0


class Key(NamedTuple):
    #: The pitch class of the tonic, from 0 (C) to 11 (B)
    tonic: int
    is_major: bool
    time: int = 0


class Grouping(NamedTuple):
    """A sub beat, a beat or a bar."""
    start_time: int
    end_time: int


class TimeSignature(NamedTuple):
    numerator: int
    denominator: int


class MV2HWeights(NamedTuple):
    """The weight of each score in the MV2H average."""
    multi_pitch: float = 1.
    voice: float = 1.
    metrical: float = 1.
    note_value: float = 1.
    harmonic: float = 1.


class F1Score(NamedTuple):
    """The F1 score of the notes, with the precision and the recall it is made of."""
    f1: float
    #: The share of the transcribed notes which are right
    precision: float
    #: The share of the reference notes which were transcribed
    recall: float
