from .f1 import f1_score
from pyMV2H.utils.music import Music
from ..utils.matches import count_matches, match_notes, note_match
from ..utils.voice import Voice


def voice_score(p_music: Music, t_music: Music, return_match_mapping=False):
    """
    Computes the voice separation score: how many of the connections between consecutive notes of a voice
    are the same in the transcription and in the ground truth, among the notes which were matched.

    :param return_match_mapping: also return the transcription notes whose next notes were right, each with
     its ground truth note: the pairs the note value score is computed on
    """
    matches, _, _ = match_notes(p_music.notes, t_music.notes)
    # By identity and not by value: two equal notes are still two notes, each with its own match
    p_note_of = {id(t_note): p_note for t_note, p_note in matches}

    # The voices of both pieces with only the matched notes
    provided_voices = [Voice() for _ in p_music.voices]
    transcription_voices = [Voice() for _ in t_music.voices]
    for t_note, p_note in matches:
        provided_voices[p_note.voice].add_note(p_note)
        transcription_voices[t_note.voice].add_note(t_note)

    for voice in provided_voices + transcription_voices:
        voice.create_connections()

    match_mapping = list()
    true_positives = 0
    false_positives = 0
    false_negatives = 0

    for voice in transcription_voices:
        for note_cluster in voice.note_clusters.values():
            # The notes which are linked to in the transcription
            next_transcription_notes = note_cluster.next_notes()

            for t_note in note_cluster.notes:
                # Find the matching ground truth note and the notes which are linked to in the ground truth
                p_note = p_note_of[id(t_note)]
                next_p_notes = provided_voices[p_note.voice].get_cluster(p_note).next_notes()

                # Count how many tp, fp, and fn for these connection sets
                connection_true_positives = count_matches(next_transcription_notes, next_p_notes)
                connection_false_positives = abs(connection_true_positives - len(next_transcription_notes))
                connection_false_negatives = abs(connection_true_positives - len(next_p_notes))

                # Normalize counts before adding to totals, so that each connection is weighted equally
                out_weight = (len(next_p_notes) + len(next_transcription_notes)) / 2.
                if out_weight > 0:
                    true_positives += (connection_true_positives / (out_weight * len(note_cluster.notes)))
                    false_positives += (connection_false_positives / (out_weight * len(note_cluster.notes)))
                    false_negatives += (connection_false_negatives / (out_weight * len(note_cluster.notes)))

                if return_match_mapping:
                    # The notes which are linked to in the original ground truth (including multi-pitch non-TPs)
                    next_original_p_notes = p_music.voices[p_note.voice].get_cluster(p_note).next_notes()

                    if len(next_original_p_notes) == 0 and len(next_transcription_notes) == 0:
                        # Both are the end of a voice
                        match_mapping.append((t_note, p_note))
                    elif any(
                        note_match(p_next_note, t_next_note)
                        for p_next_note in next_original_p_notes
                        for t_next_note in next_transcription_notes
                    ):
                        # At least one original ground truth connection was correct
                        match_mapping.append((t_note, p_note))

    score = f1_score(true_positives, false_positives, false_negatives)
    return (score, match_mapping) if return_match_mapping else score
