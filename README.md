
[![tests](https://github.com/lucasmpaim/pyMV2H/actions/workflows/python-package.yml/badge.svg)](https://github.com/lucasmpaim/pyMV2H/actions/workflows/python-package.yml)
[![PyPI version](https://img.shields.io/pypi/v/pyMV2H.svg)](https://pypi.org/project/pyMV2H/)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

# pyMV2H

A pure-python implementation of the MV2H metric for automatic music transcription. The original (Java) repo can be found [here](https://github.com/apmcleod/MV2H).

We implement this repo for an easier use with python frameworks, like PyTorch and Tensorflow.

MV2H compares a transcription with its reference and gives five scores between 0 and 1, and their average:

| score | what it measures |
|---|---|
| **M**ulti-pitch | The notes: right pitch at the right time |
| **V**oice | The separation of the notes in voices |
| Meter | The metrical structure: bars, beats and sub beats |
| Note **V**alue | The duration of the notes |
| **H**armony | The key |

# Install

```shell
pip install pyMV2H
```

Python 3.10 or newer is required.

> Coming from 1.x? The python API changed in 2.0 (the command line did not): see the "Breaking changes" of the [changelog](CHANGELOG.md).

# Usage

## Using by shell

```shell
# Compare a transcription with its reference, straight from the MIDI files
pyMV2H compare_files -g <reference_file> -t <transcription_file> [-a] [-p <penalty>]

pyMV2H --help
pyMV2H --version
```

Options of `compare_files`:

| option | meaning |
|---|---|
| `-g <reference_file>` | The reference (ground truth): a MIDI file, or a converted text file |
| `-t <transcription_file>` | The transcription: a MIDI file, or a converted text file |
| `-a` | Align both files first, for a transcription which is not on the clock of the reference |
| `-p <penalty>` | The DTW insertion and deletion penalty of the alignment (default: 1.0) |

Example:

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

A MIDI file is converted each time it is compared. To compare the same file many times (a reference against
many transcriptions, for example), convert it once to a text file and compare that one, which is read faster:

```shell
pyMV2H midi_converter -i reference.mid -o reference.txt
pyMV2H compare_files -g reference.txt -t transcription.mid
```

## Using by python code

```python
import pyMV2H

result = pyMV2H.compare('reference.mid', 'transcription.mid')
print(result)       # every score, as the shell prints
print(result.mv2h)  # only the average
```

The result has each score as a property: `multi_pitch`, `voice`, `meter`, `note_value`, `harmony` and `mv2h`.

`compare` takes each piece as a MIDI file, as a converted text file or as a `Music`. For a transcription which
is not on the clock of the reference (another tempo, or a performance), ask it to align them first:

```python
result = pyMV2H.compare('reference.mid', 'transcription.mid', align=True)
```

To give a different weight to each score in the average:

```python
from pyMV2H.utils.types import MV2HWeights

result = pyMV2H.compare('reference.mid', 'transcription.mid', weights=MV2HWeights(multi_pitch=2., harmonic=0.))
```

### Reading a piece once

A `Music` is a piece which was already read. When the same piece is compared many times, read it once:

```python
from pyMV2H.utils.music import Music

reference = Music.from_file('reference.mid')  # a MIDI file or a converted text file
for transcription_file in transcription_files:
    print(pyMV2H.compare(reference, transcription_file).mv2h)
```

To keep the converted piece between runs, write it to a text file, which is read faster than the MIDI file:

```python
from pyMV2H.converter.midi_converter import MidiConverter

MidiConverter(file='reference.mid', output='reference.txt').convert_file()
reference = Music.from_file('reference.txt')
```

The functions behind `compare` can also be called with two `Music`:

```python
from pyMV2H.metrics.mv2h import mv2h
from pyMV2H.utils.align_files import align_files

result = mv2h(reference, transcription)
aligned_transcription, result = align_files(reference, transcription)
```

A `Music` can also be created from values, without a file:

```python
from pyMV2H.utils.music import Music
from pyMV2H.utils.types import Note, Key

# Note(pitch, onset, score onset, score offset, voice), with the times in milliseconds
music = Music(tatums=[], keys=[Key(0, True)], notes=[Note(60, 0, 0, 500, 0)], hierarchy=[])
```

### The F1 score of the notes

`multi_pitch_accuracy` is the F1 score of the notes, the Multi-pitch score of MV2H: a transcribed note is right
when the reference has a note of the same pitch which starts within 50 ms of it.

```python
from pyMV2H.metrics.multi_pitch import multi_pitch_accuracy
from pyMV2H.utils.music import Music

reference = Music.from_file('reference.mid')
transcription = Music.from_file('transcription.mid')

f1 = multi_pitch_accuracy(reference.notes, transcription.notes)
f1, precision, recall = multi_pitch_accuracy(reference.notes, transcription.notes, return_f1_detail=True)
```

The reference comes first. By default the end of the notes is not compared (in MV2H the note value score does
that). To also require that a note ends within some time of the reference note, give an `offset_tolerance`;
the tolerance of the onset can be changed too. Both are in milliseconds:

```python
# Right pitch, start within 50 ms and end within 50 ms
f1 = multi_pitch_accuracy(reference.notes, transcription.notes, offset_tolerance=50)

# Stricter start, looser end
f1 = multi_pitch_accuracy(reference.notes, transcription.notes, onset_tolerance=30, offset_tolerance=100)
```

These parameters only change this function: `compare`, `mv2h` and the command line always use the definition of MV2H.

### Which notes are right and which are wrong

`multi_pitch_accuracy` can write its decision for each note in a csv file, to plot which notes a model gets right (`tp`), misses (`fn`) or invents (`fp`):

```python
from pyMV2H.metrics.multi_pitch import multi_pitch_accuracy

multi_pitch_accuracy(
    reference.notes,
    transcription.notes,
    details_line_prefix='my-piece',
    export_details_in_file='details.csv',
)
```

Each call adds one line for each note to the file: `prefix,pitch,onset,offset,tp|fn|fp`, like `my-piece,49,0,1999,tp`.

## The text format

The text files, which a MIDI file is converted to, have one item in each line, with the times in milliseconds:

```
Note <pitch> <onset> <score onset> <score offset> <voice>
Tatum <time>
Hierarchy <beats per bar>,<sub beats per beat> <tatums per sub beat> a=<anacrusis length> <time>
Key <tonic, from 0 (C) to 11 (B)> <Maj|Min> <time>
```

It is the format of the original MV2H, so the files of both can be used with each other.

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
pip install -e '.[test]'
pytest
```

Some tests compare the scores with the ones of the original Java implementation, which are in `tests/input_files/output_java/output_test_cases.txt`.

To release a version: change `__version__` in `pyMV2H/__init__.py`, add it to the [changelog](CHANGELOG.md) and publish a GitHub release with the version as its tag. A workflow then publishes it to PyPI.

## Next Step's

- [ ] Support for multi-tempo

- [ ] Add support to chords

- [ ] MusicXML parser

- [x] Write unit tests

- [x] Increase the number of Unit Tests

- [x] Refactor code to be more pythonic

- [x] Reduce the number of dependencies (`docopt`, `pretty_midi` and, with it, `numpy` are gone; `mido` and `tqdm` remain)
