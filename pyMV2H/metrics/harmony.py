from collections import defaultdict

from pyMV2H.utils.music import Music
from ..utils.types import Key


def harmony_score(p_music: Music, t_music: Music):
    if len(p_music.keys) == 0:
        # TODO: return chord progression score
        return 0.

    duration = p_music.duration
    # The time from the first key of the ground truth to the end of the piece: what comes before has no key
    total_duration = duration - p_music.keys[0].time
    if total_duration <= 0:
        return 0.
    # The time for which each key score occurs
    time_by_score = defaultdict(int)

    for t_key, t_key_end in _key_spans(t_music.keys, duration):
        for p_key, p_key_end in _key_spans(p_music.keys, duration):
            overlap = min(t_key_end, p_key_end) - max(t_key.time, p_key.time)
            if overlap > 0:
                time_by_score[_get_key_score(p_key, t_key)] += overlap

    weighted_correct_duration = sum(score * time for score, time in time_by_score.items())
    return weighted_correct_duration / total_duration


def _key_spans(keys: list, duration) -> list:
    """
    Each key with the time it ends at: the time of the next key, or the end of the piece.
    """
    ends = [min(duration, key.time) for key in keys[1:]] + [duration]
    return list(zip(keys, ends))


def _get_key_score(p_note: Key, t_note: Key) -> float:
    """
    Get the score of a transcribed key given some ground truth.
    :param p_note:
    :param t_note:
    :return: The score of the transcribed key. 1 for a perfect match,
     0.5 for correct mode but tonic off by a perfect 5th,
      0.3 for relative major or minor(CM, am),
      0.2 for parallel major or minor (CM, cm), and 0 otherwise.
    """
    # Correct
    if p_note.tonic == t_note.tonic and p_note.is_major == t_note.is_major:
        return 1.

    # Perfect fifth higher
    if p_note.is_major == t_note.is_major and p_note.tonic == (t_note.tonic + 7) % 12:
        return 0.5

    # Perfect fifth lower
    if p_note.is_major == t_note.is_major and p_note.tonic == (t_note.tonic + 5) % 12:
        return 0.5

    # Relative major or minor: the tonic of the major key is a minor third above the one of the minor key
    if p_note.is_major != t_note.is_major:
        major, minor = (p_note, t_note) if p_note.is_major else (t_note, p_note)
        if major.tonic == (minor.tonic + 3) % 12:
            return 0.3

    # parallel major or minor
    if p_note.tonic == t_note.tonic and p_note.is_major != t_note.is_major:
        return 0.2

    return 0.
