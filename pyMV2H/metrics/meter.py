from bisect import bisect_left, bisect_right

from .f1 import f1_score
from pyMV2H.utils.music import Music
from ..utils import algorithm_config
from ..utils.matches import grouping_match
from ..utils.types import Grouping, Hierarchy

DEFAULT_HIERARCHY = Hierarchy(4, 2, 4, 0, 0)


def meter_score(reference: Music, transcription: Music):
    transcription_groupings = _get_groupings(transcription)
    reference_groupings = _get_groupings(reference)

    # The groupings are created in the order of their end time, so the reference groupings that
    # can match a transcription grouping are next to each other.
    reference_end_times = [grouping.end_time for grouping in reference_groupings]
    matched = [False] * len(reference_groupings)
    true_positives = 0
    epsilon = algorithm_config.GROUPING_EPSILON

    for grouping in transcription_groupings:
        first = bisect_left(reference_end_times, grouping.end_time - epsilon)
        last = bisect_right(reference_end_times, grouping.end_time + epsilon, first)
        for index in range(first, last):
            if not matched[index] and grouping_match(grouping, reference_groupings[index]):
                matched[index] = True
                true_positives += 1
                break

    false_positives = len(transcription_groupings) - true_positives
    false_negatives = len(reference_groupings) - true_positives

    return f1_score(true_positives, false_positives, false_negatives)


def _get_groupings(music: Music) -> list:
    """
    The sub beats, beats and bars of a piece: a Grouping from each tatum which starts one to the next.
    """
    tatums, hierarchies = music.tatums, music.hierarchies
    if len(tatums) == 0:
        return list()
    if len(hierarchies) == 0 or hierarchies[0].time != 0:
        # Until a hierarchy is given the meter is 4/4 with 4 tatums in each sub beat, as in the original MV2H
        hierarchies = [DEFAULT_HIERARCHY] + hierarchies

    groups = list()
    # The time the current sub beat, beat and bar started at
    starts: list = [None, None, None]
    hierarchy_index = 0
    # Tatums in a sub beat, a beat and a bar
    sizes: tuple = ()
    tatum_num = 0

    for tatum in tatums:
        # The first hierarchy holds from the start; a later one from the first tatum at or after its time
        new_hierarchy = len(sizes) == 0
        while hierarchy_index + 1 < len(hierarchies) and hierarchies[hierarchy_index + 1].time <= tatum.time:
            hierarchy_index += 1
            new_hierarchy = True

        if new_hierarchy:
            hierarchy = hierarchies[hierarchy_index]
            tatums_per_beat = hierarchy.tatums_per_sub_beat * hierarchy.sub_beats_per_beat
            tatums_per_bar = tatums_per_beat * hierarchy.beats_per_bar
            sizes = (hierarchy.tatums_per_sub_beat, tatums_per_beat, tatums_per_bar)
            # The position of this tatum in its bar
            tatum_num = 0 if hierarchy.anacrusis_length == 0 else tatums_per_bar - hierarchy.anacrusis_length
        else:
            tatum_num += 1

        for level, size in enumerate(sizes):
            if tatum_num % size == 0:
                if starts[level] is not None:
                    # Already started
                    groups.append(Grouping(starts[level], tatum.time))
                starts[level] = tatum.time

    return groups
