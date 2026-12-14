from bisect import bisect_left, bisect_right

from .f1 import f1_score
from pyMV2H.utils.music import Music
from ..utils.algorithm_config import GROUPING_EPSILON
from ..utils.matches import grouping_match
from ..utils.pojos import GROUPING, HIERARCHY, TATUM
from ..utils.remove_duplicates import remove_duplicates_tatums, remove_duplicates_hierarchy


def meter_score(p_music: Music, t_music: Music):
    p_music.read_if_needed()
    t_music.read_if_needed()

    t_groupings = _get_groupings(t_music)
    p_groupings = _get_groupings(p_music)

    # The groupings are created in the order of their end time, so the ground truth groupings that
    # can match a transcription grouping are next to each other.
    p_end_times = [p_group.end_time for p_group in p_groupings]
    p_matched = [False] * len(p_groupings)
    true_positives = 0

    for t_group in t_groupings:
        first = bisect_left(p_end_times, t_group.end_time - GROUPING_EPSILON)
        last = bisect_right(p_end_times, t_group.end_time + GROUPING_EPSILON, first)
        for p_index in range(first, last):
            if not p_matched[p_index] and grouping_match(t_group, p_groupings[p_index]):
                p_matched[p_index] = True
                true_positives += 1
                break

    false_positives = len(t_groupings) - true_positives
    false_negatives = len(p_groupings) - true_positives

    return f1_score(true_positives, false_positives, false_negatives)


def _get_groupings(music: Music) -> [GROUPING]:
    # Remove any duplicated key or tatum and sort them
    remove_duplicates_tatums(music)
    remove_duplicates_hierarchy(music)

    groups = list()

    tatums_iter = iter(music.__tatums__)
    hierarchies_iter = iter(music.__hierarchy__)

    current_tatum: TATUM = next(tatums_iter, None)
    current_hierarchy: HIERARCHY = next(hierarchies_iter, None)

    if current_tatum is None or current_hierarchy is None:
        return list()

    next_tatum = next(tatums_iter, None)
    next_hierarchy = next(hierarchies_iter, None)

    while next_hierarchy is not None and next_hierarchy.time <= current_tatum.time:
        current_hierarchy = next_hierarchy
        next_hierarchy = next(hierarchies_iter, None)

    tatums_per_sub_beat = current_hierarchy.tpsb
    tatums_per_beat = tatums_per_sub_beat * current_hierarchy.sbpb
    tatums_per_bar = tatums_per_beat * current_hierarchy.bpb

    tatum_num = 0 if current_hierarchy.al == 0 else tatums_per_bar - current_hierarchy.al
    sub_beat_start = current_tatum.time if (tatum_num % tatums_per_sub_beat == 0) else -1
    beat_start = current_tatum.time if (tatum_num % tatums_per_beat == 0) else -1
    bar_start = current_tatum.time if (tatum_num % tatums_per_bar == 0) else -1

    while next_tatum is not None:
        current_tatum = next_tatum
        next_tatum = next(tatums_iter, None)
        tatum_num += 1
        while next_hierarchy is not None and next_hierarchy.time <= current_tatum.time:
            current_hierarchy = next_hierarchy
            next_hierarchy = next(hierarchies_iter, None)

            tatums_per_sub_beat = current_hierarchy.tpsb
            tatums_per_beat = tatums_per_sub_beat * current_hierarchy.sbpb
            tatums_per_bar = tatums_per_beat * current_hierarchy.bpb
            tatum_num = 0 if current_hierarchy.al == 0 else tatums_per_bar - current_hierarchy.al

        # Check for grouping starts/ends

        # Sub beat
        if tatum_num % tatums_per_sub_beat == 0:
            if sub_beat_start != -1:
                # Already started
                groups.append(GROUPING(sub_beat_start, current_tatum.time))
            sub_beat_start = current_tatum.time

        # Beat
        if tatum_num % tatums_per_beat == 0:
            if beat_start != -1:
                # Already started
                groups.append(GROUPING(beat_start, current_tatum.time))
            beat_start = current_tatum.time

        # Bar
        if tatum_num % tatums_per_bar == 0:
            if bar_start != -1:
                # Already started
                groups.append(GROUPING(bar_start, current_tatum.time))
            bar_start = current_tatum.time

    return groups
