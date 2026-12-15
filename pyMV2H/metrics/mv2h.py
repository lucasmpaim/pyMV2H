from pyMV2H.metrics.harmony import harmony_score
from pyMV2H.metrics.meter import meter_score
from pyMV2H.metrics.multi_pitch import multi_pitch_accuracy
from pyMV2H.metrics.note_value import note_value_score
from pyMV2H.metrics.voice import voice_score
from pyMV2H.utils.music import Music
from pyMV2H.utils.mv2h import MV2H
from pyMV2H.utils.types import MV2HWeights


def mv2h(
        reference: Music,
        transcription: Music,
        weights: MV2HWeights = MV2HWeights()
) -> MV2H:
    """
    Compute the MV2H of a transcription against its reference. Both must be on the same clock.

    :param weights: the weight of each score in the average
    :return: the five scores and their average
    """
    multi_pitch = multi_pitch_accuracy(reference.notes, transcription.notes)
    voice, voice_match = voice_score(reference, transcription, True)
    harmony = harmony_score(reference, transcription)
    meter = meter_score(reference, transcription)
    note_value = note_value_score(reference, transcription, voice_match)

    # The raw scores: MV2H applies the weights.
    return MV2H(
        multi_pitch, voice, harmony, meter, note_value, weights
    )
