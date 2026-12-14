def note_sort_key(note):
    """
    The key to sort notes with: by value onset, then pitch, onset, voice and value offset.
    """
    return note.on_val, note.pitch, note.on, note.voice, note.off_val
