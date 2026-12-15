from .f1 import f1_score
from pyMV2H.utils.music import Music
from ..utils.matches import count_matches, match_notes, note_match
from ..utils.voice import Voice


def voice_score(reference: Music, transcription: Music, return_match_mapping=False):
    """
    Computes the voice separation score: how many of the connections between consecutive notes of a voice
    are the same in the transcription and in the reference, among the notes which were matched.

    :param return_match_mapping: also return the transcription notes whose next notes were right, each with
     its reference note: the pairs the note value score is computed on
    """
    matches, _, _ = match_notes(reference.notes, transcription.notes)
    # By identity and not by value: two equal notes are still two notes, each with its own match
    reference_note_of = {id(transcription_note): reference_note for transcription_note, reference_note in matches}

    # The voices of both pieces with only the matched notes
    reference_voices = [Voice() for _ in reference.voices]
    transcription_voices = [Voice() for _ in transcription.voices]
    for transcription_note, reference_note in matches:
        reference_voices[reference_note.voice].add_note(reference_note)
        transcription_voices[transcription_note.voice].add_note(transcription_note)

    for voice in reference_voices + transcription_voices:
        voice.create_connections()

    match_mapping = list()
    # True positives, false positives and false negatives among the connections
    counts = [0., 0., 0.]

    for voice in transcription_voices:
        for note_cluster in voice.note_clusters.values():
            # The notes which are linked to in the transcription
            next_transcription_notes = note_cluster.next_notes()

            for transcription_note in note_cluster.notes:
                # Find the matching reference note and the notes which are linked to in the reference
                reference_note = reference_note_of[id(transcription_note)]
                next_reference_notes = reference_voices[reference_note.voice].get_cluster(reference_note).next_notes()

                _count_connections(counts, next_reference_notes, next_transcription_notes, len(note_cluster.notes))

                if return_match_mapping and _has_a_right_connection(reference, reference_note, next_transcription_notes):
                    match_mapping.append((transcription_note, reference_note))

    score = f1_score(*counts)
    return (score, match_mapping) if return_match_mapping else score


def _count_connections(counts: list, next_reference_notes: list, next_transcription_notes: list, cluster_size: int):
    """
    Add the right, extra and missing connections of one transcription note to the counts.

    :param counts: the true positives, false positives and false negatives so far
    :param cluster_size: how many notes share the connections of this note
    """
    true_positives = count_matches(next_transcription_notes, next_reference_notes)
    false_positives = abs(true_positives - len(next_transcription_notes))
    false_negatives = abs(true_positives - len(next_reference_notes))

    # Normalize counts before adding to totals, so that each connection is weighted equally
    out_weight = (len(next_reference_notes) + len(next_transcription_notes)) / 2.
    if out_weight > 0:
        counts[0] += true_positives / (out_weight * cluster_size)
        counts[1] += false_positives / (out_weight * cluster_size)
        counts[2] += false_negatives / (out_weight * cluster_size)


def _has_a_right_connection(reference: Music, reference_note, next_transcription_notes: list) -> bool:
    """
    Whether a transcription note goes on as its reference note does in the whole reference:
    both end their voice, or at least one of the notes after them is the same.
    """
    # The notes which are linked to in the original reference (including multi-pitch non-TPs)
    next_reference_notes = reference.voices[reference_note.voice].get_cluster(reference_note).next_notes()

    if len(next_reference_notes) == 0 and len(next_transcription_notes) == 0:
        return True
    return any(
        note_match(reference_next_note, transcription_next_note)
        for reference_next_note in next_reference_notes
        for transcription_next_note in next_transcription_notes
    )
