from bisect import bisect_left, bisect_right
from typing import Optional

from pyMV2H.utils.comparators import note_sort_key
from pyMV2H.utils.types import Note


class NoteCluster:
    """
    The notes of a voice which share an onset and an offset time.
    """

    def __init__(self, onset_time, offset_time):
        self.onset_time = onset_time
        self.offset_time = offset_time
        self.notes = list()
        self.next_clusters = list()

    def next_notes(self) -> list:
        """
        The notes this cluster is linked to: the ones of the clusters which follow it in its voice.
        """
        return [note for cluster in self.next_clusters for note in cluster.notes]

    def __repr__(self):
        return f'NoteCluster({self.onset_time}, {self.offset_time})'


class Voice:

    def __init__(self):
        self.notes = list()
        # The clusters by (onset time, offset time) in the score
        self.note_clusters = dict()
        self._connections_created = False

    def create_connections(self):
        """
        Link each cluster to the clusters which follow it in the voice.
        """
        if self._connections_created:
            return

        self.notes.sort(key=note_sort_key)
        # Order the clusters by onset, then offset. The keys are unique, so the clusters are never compared.
        self.note_clusters = dict(sorted(self.note_clusters.items()))

        clusters = list(self.note_clusters.values())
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

        self._connections_created = True

    def get_cluster(self, note: Note) -> Optional[NoteCluster]:
        cluster = self.note_clusters.get((note.score_onset, note.score_offset))
        if cluster is not None and note in cluster.notes:
            return cluster
        return None

    def add_note(self, note: Note):
        self.notes.append(note)
        key = (note.score_onset, note.score_offset)
        cluster = self.note_clusters.get(key)
        if cluster is None:
            cluster = self.note_clusters[key] = NoteCluster(*key)
        cluster.notes.append(note)
        self._connections_created = False
