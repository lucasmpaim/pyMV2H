from .f1 import f1_score
from pyMV2H.utils.music import Music
from ..utils.matches import count_matches, match_notes, note_match
from ..utils.voice import Voice


def voice_score(reference: Music, transcription: Music, return_match_mapping=False):
    """
    Computes the voice separation score: how many of the connections between consecutive notes of a voice
    are the same in the transcription and in the ground truth, among the notes which were matched.

    :param return_match_mapping: also return the transcription notes whose next notes were right, each with
     its ground truth note: the pairs the note value score is computed on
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
    true_positives = 0
    false_positives = 0
    false_negatives = 0

    for voice in transcription_voices:
        for note_cluster in voice.note_clusters.values():
            # The notes which are linked to in the transcription
            next_transcription_notes = note_cluster.next_notes()

            for transcription_note in note_cluster.notes:
                # Find the matching ground truth note and the notes which are linked to in the ground truth
                reference_note = reference_note_of[id(transcription_note)]
                next_reference_notes = reference_voices[reference_note.voice].get_cluster(reference_note).next_notes()

                # Count how many tp, fp, and fn for these connection sets
                connection_true_positives = count_matches(next_transcription_notes, next_reference_notes)
                connection_false_positives = abs(connection_true_positives - len(next_transcription_notes))
                connection_false_negatives = abs(connection_true_positives - len(next_reference_notes))

                # Normalize counts before adding to totals, so that each connection is weighted equally
                out_weight = (len(next_reference_notes) + len(next_transcription_notes)) / 2.
                if out_weight > 0:
                    true_positives += (connection_true_positives / (out_weight * len(note_cluster.notes)))
                    false_positives += (connection_false_positives / (out_weight * len(note_cluster.notes)))
                    false_negatives += (connection_false_negatives / (out_weight * len(note_cluster.notes)))

                if return_match_mapping:
                    # The notes which are linked to in the original ground truth (including multi-pitch non-TPs)
                    original_voice = reference.voices[reference_note.voice]
                    next_original_reference_notes = original_voice.get_cluster(reference_note).next_notes()

                    if len(next_original_reference_notes) == 0 and len(next_transcription_notes) == 0:
                        # Both are the end of a voice
                        match_mapping.append((transcription_note, reference_note))
                    elif any(
                        note_match(reference_next_note, transcription_next_note)
                        for reference_next_note in next_original_reference_notes
                        for transcription_next_note in next_transcription_notes
                    ):
                        # At least one original ground truth connection was correct
                        match_mapping.append((transcription_note, reference_note))

    score = f1_score(true_positives, false_positives, false_negatives)
    return (score, match_mapping) if return_match_mapping else score
