from collections import defaultdict, deque
from typing import Optional

from pyMV2H.utils import algorithm_config
from pyMV2H.utils.types import Grouping, Note, seconds_of


#: The smallest offset tolerance when it is a part of the duration of a note: the default of mir_eval
OFFSET_MIN_TOLERANCE = 50
#: mir_eval rounds the difference between two times, in seconds, to this many decimals
MIR_EVAL_DECIMALS = 4


def note_match(note_a: Note, note_b: Note) -> bool:
    """
    Return if both notes match using ONSET_DELTA tolerance
    :param note_a: first note to check
    :param note_b: second note to check
    :return: a boolean that indicates if both notes are a match
    """
    return note_a.pitch == note_b.pitch and times_match(note_a.onset, note_b.onset, algorithm_config.ONSET_DELTA)


def times_match(time_a: float, time_b: float, tolerance: float) -> bool:
    """
    Whether two times, in milliseconds, are within a tolerance of each other, as mir_eval decides it:
    in seconds, with the difference rounded to 4 decimals (a tenth of a millisecond) before it is compared.

    For whole milliseconds it is the plain comparison. For other times it is not: two notes 50.02 ms
    apart are within 50 ms, because 0.05002 rounds to 0.05, and two notes written 50 ms apart which are
    0.05000000000000071 s apart as floats are within 50 ms too.
    """
    difference = abs(time_a - time_b)
    # The rounding moves the difference by a twentieth of a millisecond at most: further than this from
    # the tolerance, it cannot change the answer, and most comparisons end here
    if difference <= tolerance - 0.1:
        return True
    if difference > tolerance + 0.1:
        return False
    return round(abs(seconds_of(time_a) - seconds_of(time_b)), MIR_EVAL_DECIMALS) <= tolerance / 1000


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
    reference_notes: list,
    transcription_notes: list,
    onset_tolerance: Optional[float] = None,
    offset_tolerance: Optional[float] = None,
    offset_ratio: Optional[float] = None
) -> tuple:
    """
    Match the notes of a transcription with the notes of the reference. Each note is matched at most
    once, with a note of the same pitch which starts within onset_tolerance of it and, when
    offset_tolerance or offset_ratio is given, also ends close enough to it.

    As many notes as possible are matched: it is the matching of mir_eval, which is the reference for
    it. Only with the onsets, each transcription note takes the first free reference note in the given
    order, as in the original MV2H, and that is already the most there can be when the notes are in the
    order of their onsets; otherwise, and with the offsets, the largest set of matches is searched for.

    :param reference_notes: the notes of the reference (the ground truth)
    :param transcription_notes: the notes of the transcription
    :param onset_tolerance: the largest difference between the onsets of two matching notes, in milliseconds.
     When it is not given it is algorithm_config.ONSET_DELTA: 50
    :param offset_tolerance: the largest difference between their offsets, in milliseconds
    :param offset_ratio: the largest difference between their offsets, as a part of the duration of the
     reference note. With it, the tolerance of each reference note is the largest of that part of its
     duration and offset_tolerance (50 ms when it is not given), which is the rule of mir_eval:
     offset_ratio=0.2 is its default, 50 ms or 20% of the duration of the note.
     The offsets are not compared when neither offset_tolerance nor offset_ratio is given
    :return: the matches as a list of (transcription note, reference note) in the order of the
     transcription, the reference notes without a match and the transcription notes without a match
    """
    reference_index_of = _match_indexes(
        reference_notes, transcription_notes, onset_tolerance, offset_tolerance, offset_ratio
    )
    matched_reference_indexes = set(reference_index_of.values())

    matches = [
        (note, reference_notes[reference_index_of[index]])
        for index, note in enumerate(transcription_notes) if index in reference_index_of
    ]
    unmatched_reference_notes = [
        note for index, note in enumerate(reference_notes) if index not in matched_reference_indexes
    ]
    unmatched_transcription_notes = [
        note for index, note in enumerate(transcription_notes) if index not in reference_index_of
    ]
    return matches, unmatched_reference_notes, unmatched_transcription_notes


def count_matches(
    reference_notes: list,
    transcription_notes: list,
    onset_tolerance: Optional[float] = None,
    offset_tolerance: Optional[float] = None,
    offset_ratio: Optional[float] = None
) -> int:
    """
    The number of matches match_notes finds, without building them.
    """
    return len(_match_indexes(reference_notes, transcription_notes, onset_tolerance, offset_tolerance, offset_ratio))


def _match_indexes(
    reference_notes: list,
    transcription_notes: list,
    onset_tolerance: Optional[float],
    offset_tolerance: Optional[float],
    offset_ratio: Optional[float] = None
) -> dict:
    """
    The matches of match_notes, as the index of the reference note of each matched transcription note index.
    """
    if onset_tolerance is None:
        # Read now and not when the module is imported, so that the value of algorithm_config can be changed
        onset_tolerance = algorithm_config.ONSET_DELTA

    # The position of the reference notes of each pitch, in the given order
    indexes_by_pitch: dict = defaultdict(list)
    for index, note in enumerate(reference_notes):
        indexes_by_pitch[note.pitch].append(index)

    if offset_tolerance is None and offset_ratio is None:
        reference_index_of = _first_free_matches(reference_notes, transcription_notes, indexes_by_pitch, onset_tolerance)
        # In the order of the onsets, taking the first free note already matches as many notes as can be
        if not (_in_onset_order(reference_notes) and _in_onset_order(transcription_notes)):
            _match_what_is_left(reference_notes, transcription_notes, indexes_by_pitch, onset_tolerance, reference_index_of)
        return reference_index_of

    if offset_ratio is None:
        fixed_tolerance = offset_tolerance or 0

        def offsets_match(index: int, note: Note) -> bool:
            return times_match(reference_notes[index].score_offset, note.score_offset, fixed_tolerance)
    else:
        offsets_match = _mir_eval_offsets_match(reference_notes, offset_tolerance, offset_ratio)

    # The reference notes each transcription note could be matched with
    candidates = [
        [
            index for index in indexes_by_pitch.get(note.pitch, ())
            if times_match(reference_notes[index].onset, note.onset, onset_tolerance) and offsets_match(index, note)
        ]
        for note in transcription_notes
    ]
    return _maximum_matching(candidates)


def _mir_eval_offsets_match(reference_notes: list, offset_tolerance: Optional[float], offset_ratio: float):
    """
    Create the function which says if the end of a transcription note is close enough to the end of a
    reference note, when the tolerance is a part of the duration of the reference note.

    This is the rule of mir_eval, and it is computed as mir_eval computes it, in seconds: the tolerance
    is the product of two floats and the difference is rounded to 4 decimals. A note whose end is off by
    exactly its tolerance can so be rejected (20% of 0.32 s is a little less than 0.064 in floats), where
    whole milliseconds would accept it. That only makes a difference for such a note, but the times of a
    transcription which comes from frames are on a grid, where it happens: the score is then the same
    number mir_eval gives for the same notes.

    :return: a function of the index of a reference note and a transcription note
    """
    minimum = (OFFSET_MIN_TOLERANCE if offset_tolerance is None else offset_tolerance) / 1000
    offsets = [seconds_of(note.score_offset) for note in reference_notes]
    tolerances = [
        max(offset_ratio * abs(offset - seconds_of(note.onset)), minimum)
        for offset, note in zip(offsets, reference_notes)
    ]

    def offsets_match(index: int, note: Note) -> bool:
        return round(abs(offsets[index] - seconds_of(note.score_offset)), MIR_EVAL_DECIMALS) <= tolerances[index]

    return offsets_match


def _first_free_matches(
    reference_notes: list,
    transcription_notes: list,
    indexes_by_pitch: dict,
    onset_tolerance: float
) -> dict:
    """
    Give each transcription note, in order, the first reference note of its pitch which is still free
    and starts within onset_tolerance of it.

    :param indexes_by_pitch: the indexes of the reference notes of each pitch
    :return: the index of the reference note of each matched transcription note index
    """
    # The lists lose their notes as they are matched
    free_indexes = {pitch: list(indexes) for pitch, indexes in indexes_by_pitch.items()}
    reference_index_of: dict = dict()

    for transcription_index, note in enumerate(transcription_notes):
        candidates = free_indexes.get(note.pitch, [])
        for position, reference_index in enumerate(candidates):
            if times_match(reference_notes[reference_index].onset, note.onset, onset_tolerance):
                reference_index_of[transcription_index] = reference_index
                del candidates[position]
                break

    return reference_index_of


def _in_onset_order(notes: list) -> bool:
    """
    Whether the notes of each pitch are in the order of their onsets.
    """
    last_onset: dict = dict()
    for note in notes:
        if note.onset < last_onset.get(note.pitch, note.onset):
            return False
        last_onset[note.pitch] = note.onset
    return True


def _match_what_is_left(
    reference_notes: list,
    transcription_notes: list,
    indexes_by_pitch: dict,
    onset_tolerance: float,
    reference_index_of: dict
):
    """
    Complete the matches of _first_free_matches so that no more notes could be matched, as mir_eval counts.

    Taking the first free note is enough when the notes are in the order of their onsets, as the notes of a
    Music whose onsets are the ones of its score, and of any MIDI file. In another order a note can take
    the only reference note a later one could have, and be left with one fewer match than there could be.
    Only then is something changed: the notes which were left out get a match by moving the others.

    :param reference_index_of: the matches so far, which are completed in place
    """
    left_out = [
        index for index, note in enumerate(transcription_notes)
        if index not in reference_index_of and any(
            times_match(reference_notes[reference_index].onset, note.onset, onset_tolerance)
            for reference_index in indexes_by_pitch.get(note.pitch, ())
        )
    ]
    if len(left_out) == 0:
        return

    # Everything the transcription notes of those pitches could be matched with
    pitches = {transcription_notes[index].pitch for index in left_out}
    candidates = {
        index: [
            reference_index for reference_index in indexes_by_pitch.get(note.pitch, ())
            if times_match(reference_notes[reference_index].onset, note.onset, onset_tolerance)
        ]
        for index, note in enumerate(transcription_notes) if note.pitch in pitches
    }
    transcription_index_of = {reference_index: index for index, reference_index in reference_index_of.items()}
    for index in left_out:
        _find_a_match(index, candidates, reference_index_of, transcription_index_of)


def _maximum_matching(candidates: list) -> dict:
    """
    Find the largest set of pairs in which nothing is used twice (a maximum bipartite matching).

    :param candidates: for each item of one side, the items of the other side it can be paired with
    :return: the item of the other side each paired item got
    """
    right_of_left: dict = dict()
    left_of_right: dict = dict()

    for start in range(len(candidates)):
        _find_a_match(start, candidates, right_of_left, left_of_right)

    return right_of_left


def _find_a_match(start, candidates, right_of_left: dict, left_of_right: dict) -> bool:
    """
    Give an item of the left a pair, moving the pairs of other items when that is what it takes.

    :param candidates: for each item of the left, the items of the right it can be paired with
    :param right_of_left: the pairs so far, which are changed in place
    :param left_of_right: the same pairs, the other way around
    :return: whether the item got a pair
    """
    # Look for a free item on the right, breadth first. A taken one can be reached too:
    # the search goes on from the item which holds it, which then has to find another.
    reached_from: dict = dict()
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

    return free_right is not None


def write_note_decisions(
    file_name: str,
    line_prefix,
    matches: list,
    unmatched_reference_notes: list,
    unmatched_transcription_notes: list
):
    """
    Append the decision for each note to a csv file: `prefix,pitch,onset,offset,decision`, where the
    decision is tp for a matched transcription note, fn for a reference note without a match
    and fp for a transcription note without a match.
    """
    with open(file_name, 'a') as csv:
        for note, _ in matches:
            csv.write(f'{line_prefix},{note.pitch},{note.score_onset},{note.score_offset},tp\n')
        for note in unmatched_reference_notes:
            csv.write(f'{line_prefix},{note.pitch},{note.score_onset},{note.score_offset},fn\n')
        for note in unmatched_transcription_notes:
            csv.write(f'{line_prefix},{note.pitch},{note.score_onset},{note.score_offset},fp\n')
