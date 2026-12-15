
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
# Convert a MIDI file to the text format which is compared
pyMV2H midi_converter -i <midi_file> -o <output_file>

# Compare a transcription with its reference
pyMV2H compare_files -g <reference_file> -t <transcription_file> [-a] [-p <penalty>]

pyMV2H --help
pyMV2H --version
```

Options of `compare_files`:

| option | meaning |
|---|---|
| `-g <reference_file>` | The reference (ground truth) file |
| `-t <transcription_file>` | The transcription file |
| `-a` | Align both files first, for a transcription which is not on the clock of the reference |
| `-p <penalty>` | The DTW insertion and deletion penalty of the alignment (default: 1.0) |

Example, from two MIDI files to the scores:

```shell
pyMV2H midi_converter -i reference.mid -o reference.txt
pyMV2H midi_converter -i transcription.mid -o transcription.txt
pyMV2H compare_files -g reference.txt -t transcription.txt -a
```

```
Multi-pitch:    0.9130260521042083
Voice:          0.9826958105646629
Meter:          0.9505494505494505
Value:          0.9936389915476848
Harmony:        1.0
MV2H:           0.9679820609532012
WEIGHTS:        MV2HWeights(multi_pitch=1.0, voice=1.0, metrical=1.0, note_value=1.0, harmonic=1.0)
```

## Using by python code

Convert midi files:

```python
from pyMV2H.converter.midi_converter import MidiConverter as Converter
reference_midi_file = '<midi dir>'
reference_file = '<reference txt output>'

converter = Converter(file=reference_midi_file, output=reference_file)
converter.convert_file()
```

Compare files:

```python
from pyMV2H.utils.music import Music
from pyMV2H.metrics.mv2h import mv2h

reference_file = Music.from_file('<reference_file_dir>')
transcription_file = Music.from_file('<transcription_file_dir>')

result = mv2h(reference_file, transcription_file)
print(result)       # every score, as the shell prints
print(result.mv2h)  # only the average
```

The result has each score as a property: `multi_pitch`, `voice`, `meter`, `note_value`, `harmony` and `mv2h`.

For a transcription which is not on the clock of the reference (another tempo, or a performance), align it first:

```python
from pyMV2H.utils.align_files import align_files

aligned_transcription, result = align_files(reference_file, transcription_file)
print(result.mv2h)
```

To give a different weight to each score in the average:

```python
from pyMV2H.utils.types import MV2HWeights

result = mv2h(reference_file, transcription_file, MV2HWeights(multi_pitch=2., harmonic=0.))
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

f1 = multi_pitch_accuracy(reference_file.notes, transcription_file.notes)
f1, precision, recall = multi_pitch_accuracy(reference_file.notes, transcription_file.notes, return_f1_detail=True)
```

The reference comes first. By default the end of the notes is not compared (in MV2H the note value score does
that). To also require that a note ends within some time of the reference note, give an `offset_tolerance`;
the tolerance of the onset can be changed too. Both are in milliseconds:

```python
# Right pitch, start within 50 ms and end within 50 ms
f1 = multi_pitch_accuracy(reference_file.notes, transcription_file.notes, offset_tolerance=50)

# Stricter start, looser end
f1 = multi_pitch_accuracy(reference_file.notes, transcription_file.notes, onset_tolerance=30, offset_tolerance=100)
```

These parameters only change this function: `mv2h()` and the command line always use the definition of MV2H.

### Which notes are right and which are wrong

`multi_pitch_accuracy` can write its decision for each note in a csv file, to plot which notes a model gets right (`tp`), misses (`fn`) or invents (`fp`):

```python
from pyMV2H.metrics.multi_pitch import multi_pitch_accuracy

multi_pitch_accuracy(
    reference_file.notes,
    transcription_file.notes,
    details_line_prefix='my-piece',
    export_details_in_file='details.csv',
)
```

Each call adds one line for each note to the file: `prefix,pitch,onset,offset,tp|fn|fp`, like `my-piece,49,0,1999,tp`.

## The text format

The files which are compared have one item in each line, with the times in milliseconds:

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
