from bisect import bisect_left, bisect_right
from collections import OrderedDict
from typing import Optional

# from orderedset import OrderedSet

from pyMV2H.utils.comparators import note_comparator, cluster_comparator
from pyMV2H.utils.pojos import NOTE
import sys


class NoteCluster:
    def __init__(self, onset_time, offset_time):
        self.onset_time = onset_time
        self.offset_time = offset_time
        self.notes = list()
        self.next_clusters = list()

    @property
    def key_string(self) -> str:
        def format_string(value) -> str:
            max_length = len(f'{sys.maxsize}')
            return f'{value:0{max_length}d}'
        return f'{format_string(self.onset_time)}_{format_string(self.offset_time)}'

    def __repr__(self):
        return self.key_string


class Voice:

    def __init__(self):
        self.__notes__ = list()
        self.__note_clusters__ = OrderedDict()
        self.__connection_created__ = False

    def create_connections(self):

        if self.__connection_created__:
            return

        # remove all previous connections
        for cluster in self.__note_clusters__.values():
            cluster.next_clusters = list()

        _cluster = self.__note_clusters__
        self.__note_clusters__ = OrderedDict(
            sorted(
                _cluster.items(), key=cluster_comparator()
            )
        )

        ordered_notes = list(self.__notes__)
        ordered_notes.sort(key=note_comparator())
        self.__notes__ = ordered_notes
        # create new connections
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
        key = (NoteCluster(note.on, note.off_val)).key_string
        cluster = self.__note_clusters__[key]
        if cluster is not None and note in cluster.notes:
            return cluster
        return None

    def add_note(self, note: NOTE):
        self.__notes__.append(note)
        cluster = NoteCluster(note.on, note.off_val)
        key = cluster.key_string
        if key not in self.__note_clusters__:
            self.__note_clusters__[key] = cluster
        else:
            cluster = self.__note_clusters__[key]
        cluster.notes.append(note)
