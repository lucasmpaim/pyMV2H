def note_sort_key(note):
    """
    The key to sort notes with: by onset in the score, then pitch, performed onset, voice and offset in the score.
    """
    return note.score_onset, note.pitch, note.onset, note.voice, note.score_offset
