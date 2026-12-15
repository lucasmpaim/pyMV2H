from collections import defaultdict, deque
from typing import Optional

from pyMV2H.utils import algorithm_config
from pyMV2H.utils.types import Note, Grouping


def note_match(note_a: Note, note_b: Note) -> bool:
    """
    Return if both notes match using ONSET_DELTA tolerance
    :param note_a: first note to check
    :param note_b: second note to check
    :return: a boolean that indicates if both notes are a match
    """
    return (
            note_a.pitch == note_b.pitch and
            abs(note_a.on - note_b.on) <= algorithm_config.ONSET_DELTA
    )


def grouping_match(group_a: Grouping, group_b: Grouping) -> bool:
    """
    Decide whether this grouping matches the given grouping, using the error threshold
    If both its start and end times are within the epsilon
    of this one's start and end times, it is a match.

    :param group_a: first group to check match
    :param group_b: second group to check the match
    :return: a boolean that indicates if both groups are a match
    """
    return (
        abs(group_a.start_time - group_b.start_time) <= algorithm_config.GROUPING_EPSILON and
        abs(group_a.end_time - group_b.end_time) <= algorithm_config.GROUPING_EPSILON
    )


def match_notes(
    p_notes: list,
    t_notes: list,
    onset_tolerance: Optional[float] = None,
    offset_tolerance: Optional[float] = None
) -> tuple:
    """
    Match the notes of a transcription with the notes of the ground truth. Each note is matched at most
    once, with a note of the same pitch which starts within onset_tolerance of it and, when
    offset_tolerance is given, also ends within offset_tolerance of it.

    Only with the onsets, each transcription note takes the first free ground truth note in the given
    order, which is how MV2H defines its matches. With the offsets too that could leave out notes which
    have a match, so the largest possible set of matches is found.

    :param p_notes: the notes of the ground truth
    :param t_notes: the notes of the transcription
    :param onset_tolerance: the largest difference between the onsets of two matching notes, in milliseconds.
     When it is not given it is algorithm_config.ONSET_DELTA: 50
    :param offset_tolerance: the largest difference between their offsets, in milliseconds, or None
     to not compare the offsets
    :return: the matches as a list of (transcription note, ground truth note) in the order of the
     transcription, the ground truth notes without a match and the transcription notes without a match
    """
    p_index_of_t = _match_indexes(p_notes, t_notes, onset_tolerance, offset_tolerance)

    matches = [(t_note, p_notes[p_index_of_t[t_index]]) for t_index, t_note in enumerate(t_notes)
               if t_index in p_index_of_t]
    matched_p_indexes = set(p_index_of_t.values())
    unmatched_p_notes = [p_note for p_index, p_note in enumerate(p_notes) if p_index not in matched_p_indexes]
    unmatched_t_notes = [t_note for t_index, t_note in enumerate(t_notes) if t_index not in p_index_of_t]
    return matches, unmatched_p_notes, unmatched_t_notes


def count_matches(
    p_notes: list,
    t_notes: list,
    onset_tolerance: Optional[float] = None,
    offset_tolerance: Optional[float] = None
) -> int:
    """
    The number of matches match_notes finds, without building them.
    """
    return len(_match_indexes(p_notes, t_notes, onset_tolerance, offset_tolerance))


def _match_indexes(p_notes: list, t_notes: list, onset_tolerance: float, offset_tolerance: Optional[float]) -> dict:
    """
    The matches of match_notes, as the index of the ground truth note of each matched transcription note index.
    """
    if onset_tolerance is None:
        # Read now and not when the module is imported, so that the value of algorithm_config can be changed
        onset_tolerance = algorithm_config.ONSET_DELTA

    # The position of the ground truth notes of each pitch, in the given order
    p_indexes_by_pitch = defaultdict(list)
    for p_index, p_note in enumerate(p_notes):
        p_indexes_by_pitch[p_note.pitch].append(p_index)

    if offset_tolerance is None:
        return _first_free_matches(p_notes, t_notes, p_indexes_by_pitch, onset_tolerance)

    # The ground truth notes each transcription note could be matched with
    candidates = [
        [
            p_index for p_index in p_indexes_by_pitch.get(t_note.pitch, ())
            if abs(p_notes[p_index].on - t_note.on) <= onset_tolerance
            and abs(p_notes[p_index].off_val - t_note.off_val) <= offset_tolerance
        ]
        for t_note in t_notes
    ]
    return _maximum_matching(candidates)


def _first_free_matches(p_notes: list, t_notes: list, p_indexes_by_pitch: dict, onset_tolerance: float) -> dict:
    """
    Give each transcription note, in order, the first ground truth note of its pitch which is still free
    and starts within onset_tolerance of it.

    :return: the index of the ground truth note of each matched transcription note index
    """
    # The lists lose their notes as they are matched
    free_p_indexes = {pitch: list(p_indexes) for pitch, p_indexes in p_indexes_by_pitch.items()}
    p_index_of_t = dict()

    for t_index, t_note in enumerate(t_notes):
        candidates = free_p_indexes.get(t_note.pitch, ())
        for position, p_index in enumerate(candidates):
            if abs(p_notes[p_index].on - t_note.on) <= onset_tolerance:
                p_index_of_t[t_index] = p_index
                del candidates[position]
                break

    return p_index_of_t


def _maximum_matching(candidates: list) -> dict:
    """
    Find the largest set of pairs in which nothing is used twice (a maximum bipartite matching).

    :param candidates: for each item of one side, the items of the other side it can be paired with
    :return: the item of the other side each paired item got
    """
    right_of_left = dict()
    left_of_right = dict()

    for start in range(len(candidates)):
        # Look for a free item on the right, breadth first. A taken one can be reached too:
        # the search goes on from the item which holds it, which then has to find another.
        reached_from = dict()
        queue = deque([start])
        free_right = None
        while queue and free_right is None:
            left = queue.popleft()
            for right in candidates[left]:
                if right in reached_from:
                    continue
                reached_from[right] = left
                if right not in left_of_right:
                    free_right = right
                    break
                queue.append(left_of_right[right])

        # Walk back to the start, giving each item the one it was reached through
        right = free_right
        while right is not None:
            left = reached_from[right]
            previous_right = right_of_left.get(left)
            right_of_left[left] = right
            left_of_right[right] = left
            right = previous_right

    return right_of_left


def match_note_list(
    p_notes: list,
    t_notes: list,
    export_decisions_in: Optional[str] = None,
    line_prefix: Optional[str] = None,
    onset_tolerance: Optional[float] = None,
    offset_tolerance: Optional[float] = None
) -> dict:
    """
    Match the notes of a transcription with the notes of the ground truth, as match_notes does.

    :param p_notes: the notes of the ground truth
    :param t_notes: the notes of the transcription
    :param export_decisions_in: a csv file to append the decision for each note to (tp, fn or fp)
    :param line_prefix: the first column of each line of that file
    :param onset_tolerance: the largest difference between the onsets of two matching notes, in milliseconds
    :param offset_tolerance: the largest difference between their offsets, or None to not compare them
    :return: a dict with the ground truth note for each matched transcription note. Transcription notes
     which are equal share one entry: count the matches with match_notes instead.
    """
    if export_decisions_in:
        matches, unmatched_p_notes, unmatched_t_notes = match_notes(p_notes, t_notes, onset_tolerance, offset_tolerance)
        write_note_decisions(export_decisions_in, line_prefix, matches, unmatched_p_notes, unmatched_t_notes)
        return dict(matches)

    # The voice score calls this for every note: only build what is returned
    p_index_of_t = _match_indexes(p_notes, t_notes, onset_tolerance, offset_tolerance)
    return {t_notes[t_index]: p_notes[p_index] for t_index, p_index in p_index_of_t.items()}


def write_note_decisions(file_name: str, line_prefix, matches: list, unmatched_p_notes: list, unmatched_t_notes: list):
    """
    Append the decision for each note to a csv file: `prefix,pitch,onset,offset,decision`, where the
    decision is tp for a matched transcription note, fn for a ground truth note without a match
    and fp for a transcription note without a match.
    """
    with open(file_name, 'a') as csv:
        for t_note, _ in matches:
            _write_note_decision(csv, t_note, 'tp', line_prefix)
        for p_note in unmatched_p_notes:
            _write_note_decision(csv, p_note, 'fn', line_prefix)
        for t_note in unmatched_t_notes:
            _write_note_decision(csv, t_note, 'fp', line_prefix)


def _write_note_decision(
    file,
    note: Note,
    decision: str,
    line_prefix: str
):
    line_components = [f'{x}' for x in [
        line_prefix,
        note.pitch,
        note.on_val,
        note.off_val,
        decision
    ]]
    file.write(','.join(line_components) + '\n')
