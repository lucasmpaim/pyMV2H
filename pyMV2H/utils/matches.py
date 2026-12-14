from collections import defaultdict
from typing import Optional

from pyMV2H.utils.algorithm_config import ONSET_DELTA, GROUPING_EPSILON
from pyMV2H.utils.pojos import NOTE, GROUPING
from contextlib import nullcontext


def note_match(note_a: NOTE, note_b: NOTE) -> bool:
    """
    Return if both notes match using ONSET_DELTA tolerance
    :param note_a: first note to check
    :param note_b: second note to check
    :return: a boolean that indicates if both notes are a match
    """
    return (
            note_a.pitch == note_b.pitch and
            abs(note_a.on - note_b.on) <= ONSET_DELTA
    )


def grouping_match(group_a: GROUPING, group_b: GROUPING) -> bool:
    """
    Decide whether this grouping matches the given grouping, using the error threshold
    If both its start and end times are within the epsilon
    of this one's start and end times, it is a match.

    :param group_a: first group to check match
    :param group_b: second group to check the match
    :return: a boolean that indicates if both groups are a match
    """
    return (
        abs(group_a.start_time - group_b.start_time) <= GROUPING_EPSILON and
        abs(group_a.end_time - group_b.end_time) <= GROUPING_EPSILON
    )


def match_note_list(
    p_notes: list,
    t_notes: list,
    export_decisions_in: Optional[str] = None,
    line_prefix: Optional[str] = None
) -> dict:
    """
    Match each note of t_notes with the first note of p_notes, not matched yet, that has the same pitch
    and an onset within ONSET_DELTA.

    :param p_notes: the notes of the ground truth
    :param t_notes: the notes of the transcription
    :param export_decisions_in: a csv file to append the decision for each note to (tp, fn or fp)
    :param line_prefix: the first column of each line of that file
    :return: a dict with the ground truth note for each matched transcription note
    """
    match_notes = dict()

    # The unmatched ground truth notes of each pitch, with their position, in the given order
    p_notes_by_pitch = defaultdict(list)
    for p_index, p_note in enumerate(p_notes):
        p_notes_by_pitch[p_note.pitch].append((p_index, p_note))

    matched_p_indexes = set()
    unmatched_t_notes = list()

    with (open(export_decisions_in, 'a') if export_decisions_in else nullcontext()) as csv:
        for t_note in t_notes:
            candidates = p_notes_by_pitch.get(t_note.pitch, ())
            for position, (p_index, p_note) in enumerate(candidates):
                if abs(p_note.on - t_note.on) <= ONSET_DELTA:
                    # Found a match
                    match_notes[t_note] = p_note
                    matched_p_indexes.add(p_index)
                    del candidates[position]
                    _write_note_decision(csv, t_note, 'tp', line_prefix)
                    break
            else:
                unmatched_t_notes.append(t_note)

        if csv is not None:
            for p_index, p_note in enumerate(p_notes):
                if p_index not in matched_p_indexes:
                    _write_note_decision(csv, p_note, 'fn', line_prefix)

            for t_note in unmatched_t_notes:
                _write_note_decision(csv, t_note, 'fp', line_prefix)

    return match_notes


def _write_note_decision(
    file,
    note: NOTE,
    decision: str,
    line_prefix: str
):
    if file is None:
        return
    line_components = [f'{x}' for x in [
        line_prefix,
        note.pitch,
        note.on_val,
        note.off_val,
        decision
    ]]
    file.write(','.join(line_components) + '\n')
