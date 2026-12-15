
[![tests](https://github.com/lucasmpaim/pyMV2H/actions/workflows/python-package.yml/badge.svg)](https://github.com/lucasmpaim/pyMV2H/actions/workflows/python-package.yml)
[![PyPI version](https://img.shields.io/pypi/v/pyMV2H.svg)](https://pypi.org/project/pyMV2H/)
![Python versions](https://img.shields.io/pypi/pyversions/pyMV2H.svg)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

# pyMV2H

A pure-python implementation of the MV2H metric for automatic music transcription. The original (Java) repo can be found [here](https://github.com/apmcleod/MV2H).

We implement this repo for an easier use with python frameworks, like PyTorch and Tensorflow.

MV2H compares a transcription with its reference and gives five scores between 0 and 1, and their average:

| score | what it measures |
|---|---|
| **M**ulti-pitch | The notes: right pitch at the right time. It is the F1 score of the notes |
| **V**oice | The separation of the notes in voices |
| Meter | The metrical structure: bars, beats and sub beats |
| Note **V**alue | The duration of the notes |
| **H**armony | The key |

Which notes of a transcription are right is decided as [mir_eval](https://github.com/mir-evaluation/mir_eval)
decides it: the F1 score of the notes is the one of mir_eval, to the last digit, and that is tested. The other
scores are tested against the original implementation. Where the two do not agree, mir_eval is the reference.

# Install

```shell
pip install pyMV2H
```

Python 3.10 or newer is required. The only dependency is [mido](https://github.com/mido/mido), to read MIDI files.

> Coming from an older version? The python API changed in 2.0 and in 2.2: see the "Breaking changes" of the
> [changelog](CHANGELOG.md).

# Usage

## Using by python code

```python
import pyMV2H

result = pyMV2H.compare('reference.mid', 'transcription.mid')
print(result)       # every score
print(result.mv2h)  # only the average
```

The result has each score as a property: `multi_pitch`, `voice`, `meter`, `note_value`, `harmony` and `mv2h`.

To give a different weight to each score in the average:

```python
from pyMV2H import MV2HWeights

result = pyMV2H.compare('reference.mid', 'transcription.mid', weights=MV2HWeights(multi_pitch=2., harmonic=0.))
```

### The F1 score of the notes

`note_f1` gives the F1 score of the notes, with its precision and recall. A transcribed note is right when the
reference has a note of the same pitch which starts within 50 ms of it:

```python
f1, precision, recall = pyMV2H.note_f1('reference.mid', 'transcription.mid')
```

This is the Multi-pitch score of MV2H, which does not compare the end of the notes (the note value score does
that). It is the "onset only" F1 of mir_eval.

To also require the end of a note to be right, as in the "onset + offset" F1 of mir_eval, give an
`offset_ratio`: the end of a note can then be off by that part of the duration of the reference note, or by
50 ms, whichever is larger. `0.2` is the default of mir_eval, and the usual one in the literature:

```python
# Right pitch, start within 50 ms and end within 50 ms or 20% of the duration of the note
score = pyMV2H.note_f1('reference.mid', 'transcription.mid', offset_ratio=0.2)
print(score.f1, score.precision, score.recall)
```

The tolerances can also be given in milliseconds: `onset_tolerance`, and `offset_tolerance`, which alone is a
fixed tolerance for the end of every note, and with `offset_ratio` is the smallest tolerance (instead of 50 ms):

```python
# The end within 50 ms, whatever the duration of the note
score = pyMV2H.note_f1('reference.mid', 'transcription.mid', offset_tolerance=50)

# Stricter start, and the end within 30 ms or 10% of the duration
score = pyMV2H.note_f1('reference.mid', 'transcription.mid', onset_tolerance=30, offset_tolerance=30, offset_ratio=0.1)
```

| | `note_f1(...)` | the same score in mir_eval (`precision_recall_f1_overlap`) |
|---|---|---|
| Onset only | no option | `offset_ratio=None` |
| Onset + offset | `offset_ratio=0.2` | the defaults |
| Fixed offset tolerance | `offset_tolerance=50` | `offset_ratio=0, offset_min_tolerance=0.05` |

The scores are the same numbers mir_eval gives for the same files read with pretty_midi: the tests compare
them on thousands of pieces, and they were compared on real recordings. These options only change `note_f1`:
`compare` always compares the onsets only, as MV2H is defined, and its Multi-pitch score is that F1.

### The transcription of a model which works on frames

A model which works on frames writes notes which start and end on a grid: every 32 ms for 16 kHz audio with a
hop of 512 samples. A MIDI file cannot always hold those times, because it counts in ticks: at 480 ticks per
beat and 120 BPM a tick is 1.0417 ms, so 32 ms is 30.72 ticks. Each time is written at the nearest tick, and
some come back a millisecond away from where the model put them. That does not change a tolerance of 50 ms,
but it changes the "onset + offset" F1: a note of 320 ms which ends two frames late is off by exactly its
tolerance of 64 ms, and one millisecond decides if it is right.

`note_f1` gives the score of the notes as they are in the files, which is what mir_eval gives for those files.
To get instead the score of the notes as the model wrote them, give the size of the frame, in milliseconds
(1000 / frames per second), and the notes of the transcription are moved back to the nearest frame before they
are compared:

```python
score = pyMV2H.note_f1('reference.mid', 'transcription.mid', offset_ratio=0.2, transcription_frame_size=32)
result = pyMV2H.compare('reference.mid', 'transcription.mid', transcription_frame_size=32)
```

Only the transcription is moved. If the reference is on the same grid too (labels which were made from frames),
move it yourself with `Music.quantized`:

```python
from pyMV2H import Music

reference = Music.from_file('reference.mid').quantized(32)
score = pyMV2H.note_f1(reference, 'transcription.mid', offset_ratio=0.2, transcription_frame_size=32)
```

### Reading a piece once

`compare` and `note_f1` take each piece as a MIDI file, as a converted text file or as a `Music`, which is a
piece which was already read. When the same piece is compared many times, read it once:

```python
from pyMV2H import Music

reference = Music.from_file('reference.mid')
for transcription_file in transcription_files:
    print(pyMV2H.compare(reference, transcription_file).mv2h)
```

To keep the converted piece between runs, write it to a text file, which is read about ten times faster than
the MIDI file and gives the same scores (see [the text format](#the-text-format)):

```python
from pyMV2H import MidiConverter, Music

MidiConverter(file='reference.mid', output='reference.txt').convert_file()
reference = Music.from_file('reference.txt')
```

A `Music` can also be created from values, without a file:

```python
from pyMV2H import Key, Music, Note

# Note(pitch, onset, onset in the score, offset in the score, voice), with the times in milliseconds
music = Music(tatums=[], keys=[Key(0, True)], notes=[Note(60, 0, 0, 500, 0)], hierarchies=[])
```

### Which notes are right and which are wrong

`multi_pitch_accuracy`, the function behind `note_f1`, can write its decision for each note in a csv file, to
plot which notes a model gets right (`tp`), misses (`fn`) or invents (`fp`):

```python
from pyMV2H import Music, multi_pitch_accuracy

reference = Music.from_file('reference.mid')
transcription = Music.from_file('transcription.mid')

multi_pitch_accuracy(
    reference.notes,
    transcription.notes,
    details_line_prefix='my-piece',
    export_details_in_file='details.csv',
)
```

Each call adds one line for each note to the file: `prefix,pitch,onset,offset,tp|fn|fp`, like `my-piece,49,0,1999,tp`.

## Using by shell

```shell
# The MV2H of a transcription against its reference
pyMV2H compare_files -g <reference> -t <transcription> [--transcription-frame-size <ms>] [--json]

# The F1 score, precision and recall of its notes
pyMV2H f1 -g <reference> -t <transcription> [--offset-ratio <ratio>] [--onset-tolerance <ms>] [--offset-tolerance <ms>] [--transcription-frame-size <ms>] [--json]

# Convert a MIDI file to a text file, which is read faster
pyMV2H midi_converter -i <midi_file> -o <output_file> [--round-times]

pyMV2H --help
pyMV2H --version
```

| option | meaning |
|---|---|
| `-g <reference>` | The reference (ground truth): a MIDI file or a converted text file, or a folder of them |
| `-t <transcription>` | The transcription: a file, or a folder with files of the same names |
| `--transcription-frame-size <ms>` | The time between two frames of the model which made the transcription (1000 / frames per second: `32` for 16 kHz audio with a hop of 512). Its notes are moved to the nearest frame, where the model put them before the MIDI file moved them to its ticks |
| `--json` | Print the scores as JSON |
| `--round-times` | `midi_converter`: write the times as whole milliseconds, the format the original MV2H writes and reads. By default they are written as they are in the MIDI file |
| `--onset-tolerance <ms>` | `f1`: how far the start of a note can be from the reference (default: 50) |
| `--offset-ratio <ratio>` | `f1`: how far the end of a note can be from the reference, as a part of the duration of the reference note, with 50 ms as the least. `0.2` is the rule of mir_eval (default: the ends are not compared) |
| `--offset-tolerance <ms>` | `f1`: how far the end of a note can be from the reference, in milliseconds. With `--offset-ratio`, the least tolerance instead of 50 |

Two files:

```shell
pyMV2H compare_files -g reference.mid -t transcription.mid
```

```
Multi-pitch:    0.9018036072144288
Voice:          0.9824723247232473
Meter:          1.0
Value:          0.9958240867842421
Harmony:        1.0
MV2H:           0.9760200037443838
WEIGHTS:        MV2HWeights(multi_pitch=1.0, voice=1.0, metrical=1.0, note_value=1.0, harmonic=1.0)
```

```shell
pyMV2H f1 -g reference.mid -t transcription.mid --offset-ratio 0.2
```

```
F1:         0.87374749498998
Precision:  0.8790322580645161
Recall:     0.8685258964143426
```

Two folders: each piece of the reference folder is compared with the file of the same name of the
transcription folder (`references/song.mid` with `transcriptions/song.mid`, or with `transcriptions/song.txt`).
The scores of each piece are printed with their mean, as a table or, with `--json`, as JSON:

```shell
pyMV2H compare_files -g references/ -t transcriptions/
```

```
      Multi-pitch       Voice       Meter       Value     Harmony        MV2H
other      0.7116      0.9220      1.0000      0.9423      1.0000      0.9152
song       0.9018      0.9825      1.0000      0.9958      1.0000      0.9760
mean       0.8067      0.9522      1.0000      0.9691      1.0000      0.9456
```

## The two pieces must be on the same clock

A note of the transcription is compared with the notes of the reference which sound at the same time (within
50 ms), so both files must have the same tempo and start at the same time, as the output of a transcription
model for a recording and the reference of that recording have.

pyMV2H does not align a transcription which is on another clock (a score against a performance, for example).
Up to version 2.1 it had the `-a` option of the original MV2H for that, which was removed in 2.2: it tries every
possible alignment, so it could take very long, and the original MV2H itself recommends a dedicated aligner
instead, such as [Parangonar](https://github.com/sildater/parangonar). Align the files first, then compare them.

## The text format

The text files, which a MIDI file is converted to, have one item in each line, with the times in milliseconds:

```
Note <pitch> <onset> <onset in the score> <offset in the score> <voice>
Tatum <time>
Hierarchy <beats per bar>,<sub beats per beat> <tatums per sub beat> a=<anacrusis length> <time>
Key <tonic, from 0 (C) to 11 (B)> <Maj|Min> <time>
```

It is the format of the original MV2H, with one difference: the times.

A MIDI file counts in ticks, and its times are not whole milliseconds (a tick is 1.0417 ms at 480 ticks per beat
and 120 BPM). By default a converted file has the exact times, with their decimals, so it is the same music as
the MIDI file, to the last bit, and it gives the same scores:

```
Note 68 0 0 498.95833333333334 0
```

The original MV2H writes whole milliseconds, and reads nothing else. To write a file as it does, and so
to get the same file and the same scores as with the original, ask for rounded times:

```shell
pyMV2H midi_converter -i piece.mid -o piece.txt --round-times
```

```python
MidiConverter(file='piece.mid', output='piece.txt').convert_file(round_times=True)
```

```
Note 68 0 0 499 0
```

Both kinds of file are read by `Music.from_file` and by the command line. `round_times=True` also rounds what
is read, from a MIDI file or from a text file: `Music.from_file('piece.mid', round_times=True)` is the music of
the rounded file. The scores of rounded times can be a little different from the ones of the exact times: a
note 50.4 ms after its reference is wrong, and right once both are rounded.

## The tolerances

MV2H compares times with fixed tolerances: 50 ms for the onset of a note and for the start and the end of a
beat or a bar, and 100 ms for the duration of a note. They can be changed, for every score, but then the result
is not the MV2H other people report:

```python
from pyMV2H.utils import algorithm_config

algorithm_config.ONSET_DELTA = 30
```

# Citation
Please, cite the original article:


```bibtex
@inproceedings{McLeod:18a,
  title={Evaluating automatic polyphonic music transcription},
  author={McLeod, Andrew and Steedman, Mark},
  booktitle={International Society for Music Information Retrieval Conference (ISMIR)},
  year={2018},
  pages={42--49}
}
```

# License

pyMV2H is released under the [MIT license](LICENSE).

# Important
For convenience at this point, python version doesn't include support for multi-tempo or chords, this repo is implemented for MIDI AMT's algorithms research, and the original repo doesn't extract this info from MIDI files. [ref.](https://github.com/apmcleod/MV2H/blame/master/README.md#L63)

So, when a MIDI file is converted, one tempo and one time signature are used for the whole file, and the harmony score only compares the key.

# Development

```shell
pip install -e '.[test,lint]'
pytest
flake8 .
mypy
```

The scores are compared with the ones of the original Java implementation, which are in
`tests/input_files/output_java` (its README says how they were computed), and the F1 score of the notes with
the one of mir_eval.

To release a version: change `__version__` in `pyMV2H/__init__.py`, add it to the [changelog](CHANGELOG.md) and publish a GitHub release with the version as its tag. A workflow then publishes it to PyPI.
