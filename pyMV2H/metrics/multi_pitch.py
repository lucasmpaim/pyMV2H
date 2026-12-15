from typing import Optional

from .f1 import f1_score
from ..utils.algorithm_config import ONSET_DELTA
from ..utils.matches import match_notes, write_note_decisions


def multi_pitch_accuracy(
    p_notes: list,
    t_notes: list,
    return_match_notes=False,
    return_f1_detail=False,
    details_line_prefix=None,
    export_details_in_file=None,
    onset_tolerance: float = ONSET_DELTA,
    offset_tolerance: Optional[float] = None
):
    """
    Computes the multi-pitch accuracy: the F1 score of the notes of a transcription against the ground truth.

    A transcription note is right (a true positive) when a ground truth note has its pitch and starts
    within onset_tolerance of it. With offset_tolerance, it must also end within offset_tolerance of it.
    Each ground truth note counts for one transcription note only.

    Parameters:
        p_notes (list): List of notes of the ground truth.
        t_notes (list): List of notes of the transcription (the notes predicted by the model).
        return_match_notes (bool, optional): Whether to return the match notes: a dict with the ground truth
            note of each transcription note which is right.
        return_f1_detail (bool, optional): Whether to return the f1 score details (f1 score, precision, recall).
        details_line_prefix (str, optional): A prefix string to prepend to each line of the details file.
        export_details_in_file (path, optional): Write per-note decision of f1_score in format:
            (prefix, note, start, end, [tp, fp, fn])
        onset_tolerance (float, optional): The largest difference between the onsets of two matching notes,
            in milliseconds. 50 by default.
        offset_tolerance (float, optional): The largest difference between the offsets of two matching notes,
            in milliseconds. By default the offsets are not compared, which is how MV2H defines this score.
    """
    matches, unmatched_p_notes, unmatched_t_notes = match_notes(p_notes, t_notes, onset_tolerance, offset_tolerance)
    if export_details_in_file:
        write_note_decisions(export_details_in_file, details_line_prefix, matches, unmatched_p_notes, unmatched_t_notes)

    score = f1_score(
        true_positives=len(matches),
        false_positives=len(unmatched_t_notes),
        false_negatives=len(unmatched_p_notes),
        return_details=return_f1_detail
    )
    return (score, dict(matches)) if return_match_notes else score
