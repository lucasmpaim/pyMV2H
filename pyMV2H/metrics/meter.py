from bisect import bisect_left, bisect_right

from .f1 import f1_score
from pyMV2H.utils.music import Music
from ..utils import algorithm_config
from ..utils.matches import grouping_match
from ..utils.types import Grouping, Hierarchy

DEFAULT_HIERARCHY = Hierarchy(4, 2, 4, 0, 0)


def meter_score(p_music: Music, t_music: Music):
    t_groupings = _get_groupings(t_music)
    p_groupings = _get_groupings(p_music)

    # The groupings are created in the order of their end time, so the ground truth groupings that
    # can match a transcription grouping are next to each other.
    p_end_times = [p_group.end_time for p_group in p_groupings]
    p_matched = [False] * len(p_groupings)
    true_positives = 0
    epsilon = algorithm_config.GROUPING_EPSILON

    for t_group in t_groupings:
        first = bisect_left(p_end_times, t_group.end_time - epsilon)
        last = bisect_right(p_end_times, t_group.end_time + epsilon, first)
        for p_index in range(first, last):
            if not p_matched[p_index] and grouping_match(t_group, p_groupings[p_index]):
                p_matched[p_index] = True
                true_positives += 1
                break

    false_positives = len(t_groupings) - true_positives
    false_negatives = len(p_groupings) - true_positives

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
    starts = [None, None, None]
    hierarchy_index = 0
    sizes = None

    for tatum in tatums:
        # The first hierarchy holds from the start; a later one from the first tatum at or after its time
        new_hierarchy = sizes is None
        while hierarchy_index + 1 < len(hierarchies) and hierarchies[hierarchy_index + 1].time <= tatum.time:
            hierarchy_index += 1
            new_hierarchy = True

        if new_hierarchy:
            hierarchy = hierarchies[hierarchy_index]
            tatums_per_beat = hierarchy.tpsb * hierarchy.sbpb
            tatums_per_bar = tatums_per_beat * hierarchy.bpb
            # Tatums in a sub beat, a beat and a bar
            sizes = (hierarchy.tpsb, tatums_per_beat, tatums_per_bar)
            # The position of this tatum in its bar
            tatum_num = 0 if hierarchy.al == 0 else tatums_per_bar - hierarchy.al
        else:
            tatum_num += 1

        for level, size in enumerate(sizes):
            if tatum_num % size == 0:
                if starts[level] is not None:
                    # Already started
                    groups.append(Grouping(starts[level], tatum.time))
                starts[level] = tatum.time

    return groups
