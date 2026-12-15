from collections import defaultdict

from pyMV2H.utils.music import Music
from ..utils.types import Key


def harmony_score(reference: Music, transcription: Music):
    if len(reference.keys) == 0:
        # TODO: return chord progression score
        return 0.

    duration = reference.duration
    # The time from the first key of the ground truth to the end of the piece: what comes before has no key
    total_duration = duration - reference.keys[0].time
    if total_duration <= 0:
        return 0.
    # The time for which each key score occurs
    time_by_score: dict = defaultdict(int)

    for transcription_key, transcription_key_end in _key_spans(transcription.keys, duration):
        for reference_key, reference_key_end in _key_spans(reference.keys, duration):
            overlap = min(transcription_key_end, reference_key_end) - max(transcription_key.time, reference_key.time)
            if overlap > 0:
                time_by_score[_get_key_score(reference_key, transcription_key)] += overlap

    weighted_correct_duration = sum(score * time for score, time in time_by_score.items())
    return weighted_correct_duration / total_duration


def _key_spans(keys: list, duration) -> list:
    """
    Each key with the time it ends at: the time of the next key, or the end of the piece.
    """
    ends = [min(duration, key.time) for key in keys[1:]] + [duration]
    return list(zip(keys, ends))


def _get_key_score(reference_key: Key, transcription_key: Key) -> float:
    """
    Get the score of a transcribed key given the key of the reference.

    :return: The score of the transcribed key. 1 for a perfect match,
     0.5 for correct mode but tonic off by a perfect 5th,
     0.3 for relative major or minor (CM, am),
     0.2 for parallel major or minor (CM, cm), and 0 otherwise.
    """
    same_mode = reference_key.is_major == transcription_key.is_major
    # How many semitones the transcribed tonic is above the reference tonic
    interval = (transcription_key.tonic - reference_key.tonic) % 12

    if same_mode:
        if interval == 0:
            return 1.
        # A perfect fifth higher or lower
        return 0.5 if interval in (7, 5) else 0.

    if interval == 0:
        # Parallel major or minor
        return 0.2

    # Relative major or minor: the tonic of the major key is a minor third above the one of the minor key
    major_above_minor = interval if transcription_key.is_major else (12 - interval) % 12
    return 0.3 if major_above_minor == 3 else 0.
