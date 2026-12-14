from functools import total_ordering

from pyMV2H.utils.pojos import MV2H_WEIGHTS


@total_ordering
class MV2H:

    def __init__(self, multi_pitch, voice, harmony, meter, note_value, weights=MV2H_WEIGHTS()):
        self._multi_pitch = multi_pitch
        self._voice = voice
        self._harmony = harmony
        self._meter = meter
        self._note_value = note_value
        self.weights = weights

    def _sum_weights(self) -> float:
        return (
                self.weights.multi_pitch +
                self.weights.voice +
                self.weights.harmonic +
                self.weights.metrical +
                self.weights.note_value
        )

    def update_weights(self, weights: MV2H_WEIGHTS):
        self.weights = weights

    @property
    def multi_pitch(self) -> float:
        return self._multi_pitch * self.weights.multi_pitch

    @property
    def voice(self) -> float:
        return self._voice * self.weights.voice

    @property
    def harmony(self) -> float:
        return self._harmony * self.weights.harmonic

    @property
    def meter(self) -> float:
        return self._meter * self.weights.metrical

    @property
    def note_value(self) -> float:
        return self._note_value * self.weights.note_value

    @property
    def mv2h(self) -> float:
        return (
                       self.meter +
                       self.voice +
                       self.harmony +
                       self.note_value +
                       self.multi_pitch
               ) / self._sum_weights()

    def _ordering_key(self) -> tuple:
        # The overall score first, then each score breaks the ties of the ones before
        return self.mv2h, self.multi_pitch, self.voice, self.meter, self.note_value, self.harmony

    def __eq__(self, other):
        if not isinstance(other, MV2H):
            return NotImplemented
        return self._ordering_key() == other._ordering_key()

    def __lt__(self, other):
        if not isinstance(other, MV2H):
            return NotImplemented
        return self._ordering_key() < other._ordering_key()

    def __repr__(self):
        return (
            f'MV2H(multi_pitch={self._multi_pitch!r}, voice={self._voice!r}, harmony={self._harmony!r}, '
            f'meter={self._meter!r}, note_value={self._note_value!r}, weights={self.weights!r})'
        )

    def __str__(self):
        return f'''
Multi-pitch:    {self.multi_pitch}
Voice:          {self.voice}
Meter:          {self.meter}
Value:          {self.note_value}
Harmony:        {self.harmony}
MV2H:           {self.mv2h}
WEIGHTS:        {self.weights}
        '''
