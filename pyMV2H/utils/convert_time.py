from bisect import bisect_left


class TimeConverter:
    """
    Converts times from the clock of a transcription to the clock of the reference, given an alignment.

    An alignment is a list with, for each group of reference notes that share an onset, the index of the
    transcription group it is aligned with, or -1 when it is aligned with nothing. Each aligned pair is
    an anchor: a time on an anchor maps to the reference onset of that anchor, and any other time is
    interpolated between the two anchors around it (or extrapolated from the two nearest ones).
    """

    def __init__(self, p_music, t_music, alignment: list):
        p_groups = p_music.get_notes_grouped_by_onset()
        t_groups = t_music.get_notes_grouped_by_onset()

        # Onset of each anchor on both clocks. Both lists are increasing: an alignment never goes back.
        self._p_times = [p_groups[p_index][0].on for p_index, t_index in enumerate(alignment) if t_index != -1]
        self._t_times = [t_groups[t_index][0].on for t_index in alignment if t_index != -1]
        self._converted = dict()

    def __call__(self, time: int) -> int:
        converted = self._converted.get(time)
        if converted is None:
            converted = self._converted[time] = self._convert(time)
        return converted

    def _convert(self, time: int) -> int:
        anchors = len(self._t_times)
        if anchors == 0:
            # Nothing was aligned
            return time

        # The first anchor which is not before the time
        following = bisect_left(self._t_times, time)
        if following < anchors and self._t_times[following] == time:
            # Exactly on an anchor
            return self._p_times[following]

        if anchors == 1:
            # Only 1 anchor. Just linear shift.
            return time - self._t_times[0] + self._p_times[0]

        # Between two anchors, or else use the rate of the first two or of the last two
        first = min(max(following - 1, 0), anchors - 2)
        second = first + 1

        rate = (self._p_times[second] - self._p_times[first]) / (self._t_times[second] - self._t_times[first])
        return round(rate * (time - self._t_times[first]) + self._p_times[first])
