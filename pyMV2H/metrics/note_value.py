from pyMV2H.metrics.voice import voice_score
from pyMV2H.utils.music import Music
from pyMV2H.utils import algorithm_config
from pyMV2H.utils.types import Note


def note_value_score(reference: Music, transcription: Music, voice_match=None) -> float:
    """
    Computes the note value score: how close the duration of the transcribed notes is to the ground truth,
    among the notes with the right pitch, onset and voice connections.

    :param voice_match: the pairs (transcription note, ground truth note) returned by
     voice_score(..., return_match_mapping=True), when it was already computed
    """
    if voice_match is None:
        _, voice_match = voice_score(reference, transcription, return_match_mapping=True)

    if len(voice_match) == 0:
        # No note has both its pitch and its voice right
        return 0.

    score_sum = 0.
    for transcription_note, reference_note in voice_match:
        score_sum += _get_note_score(reference_note, transcription_note)
    return score_sum / len(voice_match)


def _get_note_score(reference_note: Note, transcription_note: Note) -> float:
    reference_duration = abs(reference_note.score_onset - reference_note.score_offset)
    transcription_duration = abs(transcription_note.score_onset - transcription_note.score_offset)

    diff = abs(reference_duration - transcription_duration)
    if diff <= algorithm_config.DURATION_DELTA:
        return 1.

    if reference_duration == 0:
        return 0.

    return max(0.0, 1. - diff / reference_duration)
