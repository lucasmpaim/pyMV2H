"""
The tolerances of MV2H, in milliseconds. They are the values of the original MV2H.

They are read each time a score is computed, so they can be changed:

    from pyMV2H.utils import algorithm_config
    algorithm_config.ONSET_DELTA = 30

A score computed with other values is not the MV2H other people report.
"""

#: The largest difference between the onsets of two notes for them to be counted as a match.
ONSET_DELTA = 50

#: The largest difference between the starts, and between the ends, of two groupings
#: (a sub beat, a beat or a bar) for them to be counted as a match.
GROUPING_EPSILON = 50

#: The largest difference between the durations of two notes for their value to be counted as a match.
DURATION_DELTA = 100
