"""
The values a piece of music is made of. All the times are in milliseconds: whole numbers in a file,
and any number in a piece which is built from values.
"""
from decimal import Decimal
from typing import NamedTuple


class TimeFromSeconds(float):
    """
    A time in milliseconds which remembers the time in seconds it was computed from.

    The times of a MIDI file are computed in seconds, and a note is compared as mir_eval compares it, in
    seconds too. Going through milliseconds does not always give the same float back (for 1 time in 60,
    seconds * 1000 / 1000 is not seconds), and that last bit decides the notes which are off by exactly
    their tolerance. So the seconds are kept. It is a float like any other: a time computed from it
    (rounded, moved to a frame...) is a plain number.
    """
    __slots__ = ('seconds',)
    seconds: float

    def __new__(cls, seconds: float) -> 'TimeFromSeconds':
        time = super().__new__(cls, seconds * 1_000)
        time.seconds = seconds
        return time


def seconds_of(time: float) -> float:
    """
    A time in milliseconds as seconds: the exact ones it came from when it remembers them.
    """
    return time.seconds if type(time) is TimeFromSeconds else time / 1000


def time_to_text(time: float) -> str:
    """
    A time in milliseconds as it is written in a text file: a whole number when it is one, and else a
    decimal number from which text_to_time gets the same time back, to the last bit.
    """
    if type(time) is TimeFromSeconds:
        if float(time).is_integer() and int(time) / 1000 == time.seconds:
            return str(int(time))
        # The digits of the seconds, with the point three places to the right, so that the seconds can be
        # read back. Always with a point: 8.075 s is 8074.999999999999 ms, which is not the 8075 of '8075'
        text = _plain(Decimal(repr(time.seconds)).scaleb(3))
        return text if '.' in text else text + '.0'
    if isinstance(time, int) or float(time).is_integer():
        return str(int(time))
    return _plain(Decimal(repr(float(time))))


def text_to_time(text: str, from_seconds: bool = False) -> float:
    """
    Read a time in milliseconds from a text file.

    :param from_seconds: the time of a note. Written with a decimal point, it is read as the seconds it was
     written from, which it remembers; in milliseconds it can be the float next to the number of the text
     (the 500.49999999999994 of 0.5005 s for '500.5')
    """
    try:
        return int(text)
    except ValueError:
        if from_seconds:
            return TimeFromSeconds(float(Decimal(text).scaleb(-3)))
        return float(text)


def _plain(number: Decimal) -> str:
    """A decimal number without exponent and without zeros at its end."""
    text = format(number, 'f')
    return text.rstrip('0').rstrip('.') if '.' in text else text


class Note(NamedTuple):
    pitch: int
    #: The time the note starts in the performance
    onset: float
    #: The time the note starts in the score (quantized)
    score_onset: float
    #: The time the note ends in the score (quantized)
    score_offset: float
    voice: int


class Tatum(NamedTuple):
    time: float


class Hierarchy(NamedTuple):
    beats_per_bar: int
    sub_beats_per_beat: int
    tatums_per_sub_beat: int
    #: The length of the anacrusis (the incomplete first bar), in tatums
    anacrusis_length: int
    time: float = 0


class Key(NamedTuple):
    #: The pitch class of the tonic, from 0 (C) to 11 (B)
    tonic: int
    is_major: bool
    time: float = 0


class Grouping(NamedTuple):
    """A sub beat, a beat or a bar."""
    start_time: float
    end_time: float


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
