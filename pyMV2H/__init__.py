"""
pyMV2H: the MV2H metric for automatic music transcription.

    import pyMV2H

    result = pyMV2H.compare('reference.mid', 'transcription.mid')
    f1, precision, recall = pyMV2H.note_f1('reference.mid', 'transcription.mid', offset_ratio=0.2)
"""
import importlib

__version__ = '2.4.0'

# The public names and the module each one lives in. They are imported when they are first used,
# so that `import pyMV2H` (and the command line) only loads what it needs.
_EXPORTS = {
    'Music': 'pyMV2H.utils.music',
    'MV2H': 'pyMV2H.utils.mv2h',
    'Note': 'pyMV2H.utils.types',
    'Key': 'pyMV2H.utils.types',
    'Tatum': 'pyMV2H.utils.types',
    'Hierarchy': 'pyMV2H.utils.types',
    'MV2HWeights': 'pyMV2H.utils.types',
    'F1Score': 'pyMV2H.utils.types',
    'mv2h': 'pyMV2H.metrics.mv2h',
    'multi_pitch_accuracy': 'pyMV2H.metrics.multi_pitch',
    'MidiConverter': 'pyMV2H.converter.midi_converter',
}

__all__ = ['__version__', 'compare', 'note_f1', *_EXPORTS]


def __getattr__(name):
    if name in _EXPORTS:
        value = getattr(importlib.import_module(_EXPORTS[name]), name)
        globals()[name] = value
        return value
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')


def __dir__():
    return sorted(set(globals()) | set(_EXPORTS))


def _as_music(piece, frame_size=None, round_times=True):
    """
    The Music of a piece given as a Music, or as the path of a MIDI file or of a converted text file,
    with its notes on the frames of the model which wrote them when the size of a frame is given.

    :param round_times: for a MIDI file, round the times of its notes to whole milliseconds
    """
    from .utils.music import Music

    music = piece if isinstance(piece, Music) else Music.from_file(piece, round_times)
    return music if frame_size is None else music.quantized(frame_size)


def compare(reference, transcription, weights=None, transcription_frame_size=None):
    """
    Compute the MV2H of a transcription against its reference. Both must be on the same clock.

    :param reference: the reference, as the path of a MIDI file or of a converted text file, or a Music
    :param transcription: the transcription, in any of the same forms
    :param weights: the MV2HWeights of each score in the average
    :param transcription_frame_size: the time between two frames of the model which made the transcription,
     in milliseconds (1000 / frames per second). The notes of the transcription are moved to the nearest
     frame, which is where the model put them before they went through a MIDI file: see Music.quantized
    :return: the MV2H, with each score as a property
    """
    from .metrics.mv2h import mv2h
    from .utils.types import MV2HWeights

    return mv2h(
        _as_music(reference), _as_music(transcription, transcription_frame_size),
        weights if weights is not None else MV2HWeights()
    )


def note_f1(
        reference, transcription, onset_tolerance=None, offset_tolerance=None, offset_ratio=None,
        transcription_frame_size=None
):
    """
    Compute the F1 score of the notes of a transcription against its reference.

    A transcribed note is right when the reference has a note of the same pitch which starts within
    onset_tolerance of it and, when offset_tolerance or offset_ratio is given, also ends close enough to it.

    The score is the one of mir_eval (mir_eval.transcription.precision_recall_f1_overlap) for the same notes.
    A MIDI file is read with the exact times of its notes, as pretty_midi reads it, and not with the times
    rounded to milliseconds that compare() and Music.from_file() use: give a Music to choose.

    :param reference: the reference, as the path of a MIDI file or of a converted text file, or a Music
    :param transcription: the transcription, in any of the same forms
    :param onset_tolerance: in milliseconds; 50 when it is not given
    :param offset_tolerance: in milliseconds
    :param offset_ratio: a part of the duration of the reference note. The end of a note can then be as far as
     the largest of that part of the duration and offset_tolerance (50 ms when it is not given):
     offset_ratio=0.2 is the default rule of mir_eval, 50 ms or 20% of the duration of the note.
     The ends of the notes are not compared when neither offset_tolerance nor offset_ratio is given
    :param transcription_frame_size: the time between two frames of the model which made the transcription,
     in milliseconds (1000 / frames per second). The notes of the transcription are moved to the nearest
     frame, which is where the model put them before they went through a MIDI file: see Music.quantized
    :return: an F1Score, which unpacks as (f1, precision, recall)
    """
    from .metrics.multi_pitch import multi_pitch_accuracy
    from .utils.types import F1Score

    # The exact times of a MIDI file, as mir_eval gets them from pretty_midi: not rounded to milliseconds
    reference_notes = _as_music(reference, round_times=False).notes
    transcription_notes = _as_music(transcription, transcription_frame_size, round_times=False).notes

    return F1Score(*multi_pitch_accuracy(
        reference_notes, transcription_notes, return_f1_detail=True,
        onset_tolerance=onset_tolerance, offset_tolerance=offset_tolerance, offset_ratio=offset_ratio
    ))
