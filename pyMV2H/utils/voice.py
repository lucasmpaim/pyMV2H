from bisect import bisect_left, bisect_right
from typing import Optional

from pyMV2H.utils.comparators import note_sort_key
from pyMV2H.utils.pojos import NOTE


class NoteCluster:
    """
    The notes of a voice which share an onset and an offset time.
    """

    def __init__(self, onset_time, offset_time):
        self.onset_time = onset_time
        self.offset_time = offset_time
        self.notes = list()
        self.next_clusters = list()

    def __repr__(self):
        return f'NoteCluster({self.onset_time}, {self.offset_time})'


class Voice:

    def __init__(self):
        self.__notes__ = list()
        # The clusters by (onset time, offset time)
        self.__note_clusters__ = dict()
        self.__connection_created__ = False

    def create_connections(self):
        """
        Link each cluster to the clusters which follow it in the voice.
        """
        if self.__connection_created__:
            return

        self.__notes__.sort(key=note_sort_key)
        # Order the clusters by onset, then offset. The keys are unique, so the clusters are never compared.
        self.__note_clusters__ = dict(sorted(self.__note_clusters__.items()))

        clusters = list(self.__note_clusters__.values())
        onsets = [cluster.onset_time for cluster in clusters]

        for base_cluster in clusters:
            # Every note cluster which begins at this one's offset time.
            start = bisect_left(onsets, base_cluster.offset_time)
            end = bisect_right(onsets, base_cluster.offset_time, start)
            next_clusters = [cluster for cluster in clusters[start:end] if cluster is not base_cluster]

            if len(next_clusters) == 0 and end < len(clusters):
                # Otherwise, all note clusters at the earliest time after this one's offset time.
                start, end = end, bisect_right(onsets, onsets[end], end)
                next_clusters = [cluster for cluster in clusters[start:end] if cluster is not base_cluster]

            base_cluster.next_clusters = next_clusters

        self.__connection_created__ = True

    def get_cluster(self, note: NOTE) -> Optional[NoteCluster]:
        cluster = self.__note_clusters__.get((note.on, note.off_val))
        if cluster is not None and note in cluster.notes:
            return cluster
        return None

    def add_note(self, note: NOTE):
        self.__notes__.append(note)
        key = (note.on, note.off_val)
        cluster = self.__note_clusters__.get(key)
        if cluster is None:
            cluster = self.__note_clusters__[key] = NoteCluster(*key)
        cluster.notes.append(note)
        self.__connection_created__ = False
