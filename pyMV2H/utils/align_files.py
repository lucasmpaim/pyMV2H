import math
from functools import reduce

from tqdm import tqdm

from pyMV2H.metrics import f1
from pyMV2H.utils.music import Music
from pyMV2H.utils import algorithm_config
from pyMV2H.utils.alignment_node import AlignmentNode
from pyMV2H.utils.mv2h import MV2H


def align_files(provided_file: Music, transcription_file: Music):
    """
    Align based on DTW algorithm
    """

    from pyMV2H.metrics.mv2h import mv2h


    alignment_nodes = _get_possible_alignments(provided_file, transcription_file)
    total = 0
    best = MV2H(0., 0., 0., 0., 0.)
    best_music = None

    for node in alignment_nodes:
        total += node.count

    with tqdm(total=total) as pbar:
        for node_alignment in alignment_nodes:
            for j in range(node_alignment.count):
                alignment = node_alignment.get_alignment(j)
                shifted_music = transcription_file.align(provided_file, alignment)
                candidate: MV2H = mv2h(provided_file, shifted_music)
                if candidate > best:
                    best = candidate
                    best_music = shifted_music
                pbar.update()

    return best_music, best


def _get_possible_alignments(provided_file: Music, transcription_file: Music):
    previous_cells = _get_align_matrix(provided_file, transcription_file)
    ARRAY_SIZE = len(previous_cells)
    cache_matrix = create_list_of_size(ARRAY_SIZE, lambda: create_list_of_size(len(previous_cells[0]), list))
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
    provided_notes = provided_file.get_notes_grouped_by_onset()
    transcription_notes = transcription_file.get_notes_grouped_by_onset()

    p_notes_map = _get_note_pitch_maps(provided_notes)
    t_notes_map = _get_note_pitch_maps(transcription_notes)

    ARRAY_SIZE = (len(provided_notes) + 1, len(transcription_notes) + 1)
    # Read at call time, so a penalty set after import (the CLI's -p) takes effect.
    penalty = algorithm_config.NON_ALIGNMENT_PENALTY

    previous_cells = create_list_of_size(ARRAY_SIZE[0], lambda: create_list_of_size(ARRAY_SIZE[1], list))
    distances = [[0 for _ in range(ARRAY_SIZE[1])] for _ in range(ARRAY_SIZE[0])] # create_list_of_size(ARRAY_SIZE[0], lambda: create_list_of_size(ARRAY_SIZE[1], 0))
    distances[0] = [math.inf] * ARRAY_SIZE[1]
    distances[0][0] = 0.

    for i in range(1, ARRAY_SIZE[0]):
        distances[i][0] = math.inf

    for j in range(1, ARRAY_SIZE[1]):
        for i in range(1, ARRAY_SIZE[0]):
            distance = get_distance(p_notes_map[i - 1], t_notes_map[j - 1])

            distance_i_1 = distances[i - 1][j] + penalty
            distance_j_1 = distances[i][j - 1] + penalty
            distance_i_j_1 = distances[i - 1][j - 1] + distance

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


def _get_note_pitch_maps(notes_lists):
    maps = list()
    for note_list in notes_lists:
        notes_dict = dict()
        maps.append(notes_dict)
        for note in note_list:
            if note.pitch in notes_dict.keys():
                notes_dict[note.pitch] = notes_dict[note.pitch] + 1
            else:
                notes_dict[note.pitch] = 1
    return maps


def get_distance(p_note_map, t_note_map):
    """
    Get the distance between a given ground truth note set and a possible transcription note set.

    :param p_note_map: The pitch map of a ground truth note set.
    :param t_note_map: he pitch map of a possible transcription note set.
    :return: The alignment score. 1 - its F-measure.
    """
    true_positives = 0
    false_positives = 0

    for t_key, count in t_note_map.items():
        if t_key in p_note_map:
            p_count = p_note_map[t_key]
            true_positives += min(count, p_count)
            if count > p_count:
                false_positives += count - p_count
        else:
            false_positives += count

    if true_positives == 0:
        return 1.0

    p_count = sum(p_note_map.values())
    false_negatives = p_count - true_positives
    return 1 - f1.f1_score(true_positives, false_positives, false_negatives)


def create_list_of_size(size: int, value) -> list:
    """
    Helper function to create an list of size x with initial value
    Use this method only for dynamic lists, make preference for numpy arrays initializers like:
    np.zeros(SHAPE) etc.
    :param size: size of the list
    :param value: lambda function to initialize the value
    :return: the list of size x with all elements equal to return of value
    """
    return [
        value() if callable(value) else value for _ in range(size)
    ]
