import math
from collections import Counter

from tqdm import tqdm

from pyMV2H.metrics.f1 import f1_score
from pyMV2H.metrics.mv2h import mv2h
from pyMV2H.utils import algorithm_config
from pyMV2H.utils.alignment_node import AlignmentNode
from pyMV2H.utils.music import Music
from pyMV2H.utils.mv2h import MV2H


def align_files(provided_file: Music, transcription_file: Music):
    """
    Align the transcription with the ground truth, for a transcription which is not on the same clock.

    Every alignment with the lowest DTW distance is tried, and the one with the best MV2H is kept.

    :return: the aligned transcription and its MV2H
    """
    alignment_nodes = _get_possible_alignments(provided_file, transcription_file)
    best = MV2H(0., 0., 0., 0., 0.)
    best_music = None

    with tqdm(total=sum(node.count for node in alignment_nodes)) as progress_bar:
        for node in alignment_nodes:
            for index in range(node.count):
                shifted_music = transcription_file.align(provided_file, node.get_alignment(index))
                candidate = mv2h(provided_file, shifted_music)
                if candidate > best:
                    best = candidate
                    best_music = shifted_music
                progress_bar.update()

    return best_music, best


def _get_possible_alignments(provided_file: Music, transcription_file: Music):
    previous_cells = _get_align_matrix(provided_file, transcription_file)
    cache_matrix = [[list() for _ in row] for row in previous_cells]
    return _get_possible_alignments_from_matrix(
        len(previous_cells) - 1,
        len(previous_cells[0]) - 1,
        previous_cells,
        cache_matrix
    )


def _get_possible_alignments_from_matrix(i: int, j: int, matrix: list, cache: list):
    """
    Get the alignments which end at the cell (i, j) of the matrix, as a list of AlignmentNode.

    Each cell is built from the cells before it. They are visited with an explicit stack instead of
    recursion: a path through the matrix is as long as the two pieces together, which is more than
    the recursion limit of Python for any piece with around a thousand onsets.
    """
    solved = set()
    stack = [(i, j)]

    while stack:
        i, j = stack[-1]
        if (i, j) in solved:
            stack.pop()
            continue

        moves = () if (i == 0 and j == 0) else matrix[i][j]
        # -1: back in the transcription, 1: back in the ground truth, 0: back in both
        previous_cells = {move: (i - (move != 1), j - (move != -1)) for move in moves}

        missing = [cell for cell in previous_cells.values() if cell not in solved]
        if missing:
            # Come back to this cell when the cells it is built from are ready
            stack.extend(missing)
            continue

        alignments = cache[i][j]
        for move, (previous_i, previous_j) in previous_cells.items():
            previous_alignments = cache[previous_i][previous_j]
            if move == -1:
                # This transcription note was aligned with nothing in the ground truth.
                alignments.append(AlignmentNode(previous_alignments, -1))
            elif move == 1:
                # This ground truth note was aligned with nothing in the transcription.
                alignments.extend(node for node in previous_alignments if node.value != -1)
            else:
                # The current transcription and ground truth notes were aligned.
                alignments.append(AlignmentNode(previous_alignments, j - 1))

        solved.add((i, j))
        stack.pop()

    return cache[i][j]


def _get_align_matrix(provided_file: Music, transcription_file: Music):
    """
    Fill the DTW matrix between the onsets of the ground truth (rows) and of the transcription (columns).

    :return: for each cell, the moves which reach it with the lowest distance: -1 from the row before
     (the ground truth onset is aligned with nothing), 1 from the column before (the transcription onset
     is aligned with nothing) and 0 from both (the two onsets are aligned).
    """
    # The pitches of each group of notes which share an onset, with how many times each one occurs
    p_pitches = [Counter(note.pitch for note in notes) for notes in provided_file.get_notes_grouped_by_onset()]
    t_pitches = [Counter(note.pitch for note in notes) for notes in transcription_file.get_notes_grouped_by_onset()]

    rows, columns = len(p_pitches) + 1, len(t_pitches) + 1
    # Read at call time, so a penalty set after import (the CLI's -p) takes effect.
    penalty = algorithm_config.NON_ALIGNMENT_PENALTY

    previous_cells = [[list() for _ in range(columns)] for _ in range(rows)]
    distances = [[math.inf] * columns] + [[math.inf] + [0] * (columns - 1) for _ in range(rows - 1)]
    distances[0][0] = 0.

    for j in range(1, columns):
        for i in range(1, rows):
            distance_i_1 = distances[i - 1][j] + penalty
            distance_j_1 = distances[i][j - 1] + penalty
            distance_i_j_1 = distances[i - 1][j - 1] + get_distance(p_pitches[i - 1], t_pitches[j - 1])

            min_distance = min(distance_j_1, distance_i_1, distance_i_j_1)
            previous_cell = previous_cells[i][j]
            if distance_i_1 == min_distance:
                previous_cell.append(-1)
            if distance_j_1 == min_distance:
                previous_cell.append(1)
            if distance_i_j_1 == min_distance:
                previous_cell.append(0)
            distances[i][j] = min_distance
    return previous_cells


def get_distance(p_pitches: Counter, t_pitches: Counter) -> float:
    """
    Get the distance between a given ground truth note set and a possible transcription note set.

    :param p_pitches: The count of each pitch of a ground truth note set.
    :param t_pitches: The count of each pitch of a possible transcription note set.
    :return: The alignment score. 1 - its F-measure.
    """
    # This runs once for each cell of the DTW matrix: a plain loop is faster here than `p_pitches & t_pitches`
    true_positives = 0
    for pitch, t_count in t_pitches.items():
        p_count = p_pitches.get(pitch, 0)
        true_positives += t_count if t_count < p_count else p_count

    if true_positives == 0:
        return 1.0

    false_positives = sum(t_pitches.values()) - true_positives
    false_negatives = sum(p_pitches.values()) - true_positives
    return 1 - f1_score(true_positives, false_positives, false_negatives)
