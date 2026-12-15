__version__ = '2.1.0'


def compare(reference, transcription, align=False, weights=None):
    """
    Compute the MV2H of a transcription against its reference.

    :param reference: the reference, as the path of a MIDI file or of a converted text file, or a Music
    :param transcription: the transcription, in any of the same forms
    :param align: align the transcription with the reference first, for a transcription which is not on
     the clock of the reference. It is slower.
    :param weights: the MV2HWeights of each score in the average (the alignment is always chosen with
     equal weights)
    :return: the MV2H, with each score as a property
    """
    # Imported here so that importing the package stays light
    from .metrics.mv2h import mv2h
    from .utils.align_files import align_files
    from .utils.music import Music
    from .utils.types import MV2HWeights

    if not isinstance(reference, Music):
        reference = Music.from_file(reference)
    if not isinstance(transcription, Music):
        transcription = Music.from_file(transcription)

    if align:
        _, result = align_files(reference, transcription)
        if weights is not None:
            result.update_weights(weights)
        return result
    return mv2h(reference, transcription, weights if weights is not None else MV2HWeights())
