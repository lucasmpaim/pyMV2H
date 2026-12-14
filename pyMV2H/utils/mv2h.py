from functools import total_ordering

from pyMV2H.utils.pojos import MV2H_WEIGHTS


@total_ordering
class MV2H:

    def __init__(self, multi_pitch, voice, harmony, meter, note_value, weights=MV2H_WEIGHTS()):
        self.__multi_pitch__ = multi_pitch
        self.__voice__ = voice
        self.__harmony__ = harmony
        self.__meter__ = meter
        self.__note_value__ = note_value
        self.__weights__ = weights

    def __sum_weights__(self) -> float:
        return (
                self.__weights__.multi_pitch +
                self.__weights__.voice +
                self.__weights__.harmonic +
                self.__weights__.metrical +
                self.__weights__.note_value
        )

    def update_weights(self, weights: MV2H_WEIGHTS):
        self.__weights__ = weights

    @property
    def multi_pitch(self) -> float:
        return self.__multi_pitch__ * self.__weights__.multi_pitch

    @property
    def voice(self) -> float:
        return self.__voice__ * self.__weights__.voice

    @property
    def harmony(self) -> float:
        return self.__harmony__ * self.__weights__.harmonic

    @property
    def meter(self) -> float:
        return self.__meter__ * self.__weights__.metrical

    @property
    def note_value(self) -> float:
        return self.__note_value__ * self.__weights__.note_value

    @property
    def mv2h(self) -> float:
        return (
                       self.meter +
                       self.voice +
                       self.harmony +
                       self.note_value +
                       self.multi_pitch
               ) / self.__sum_weights__()

    def __ordering_key__(self) -> tuple:
        # The overall score first, then each score breaks the ties of the ones before
        return self.mv2h, self.multi_pitch, self.voice, self.meter, self.note_value, self.harmony

    def __eq__(self, other):
        if not isinstance(other, MV2H):
            return NotImplemented
        return self.__ordering_key__() == other.__ordering_key__()

    def __lt__(self, other):
        if not isinstance(other, MV2H):
            return NotImplemented
        return self.__ordering_key__() < other.__ordering_key__()

    def __repr__(self):
        return (
            f'MV2H(multi_pitch={self.__multi_pitch__!r}, voice={self.__voice__!r}, harmony={self.__harmony__!r}, '
            f'meter={self.__meter__!r}, note_value={self.__note_value__!r}, weights={self.__weights__!r})'
        )

    def __str__(self):
        return f'''
Multi-pitch:    {self.multi_pitch}
Voice:          {self.voice}
Meter:          {self.meter}
Value:          {self.note_value}
Harmony:        {self.harmony}
MV2H:           {self.mv2h}
WEIGHTS:        {self.__weights__}
        '''
