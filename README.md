
![badge](https://github.com/lucasmpaim/pyMV2H/workflows/pyMV2H/badge.svg)
![PyPI license](https://img.shields.io/pypi/l/pyMV2H.svg)
![PyPI version fury.io](https://badge.fury.io/py/pyMV2H.svg)

# pyMV2H

A pure-python implementation of MV2H metric, the original repo can be found [here](https://github.com/apmcleod/MV2H).

For a more easily use with python frameworks, like PyTorch and Tensorflow we implement this repo.


# Usage

Using by shell:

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

Example:

```shell
pyMV2H compare_files -g reference.txt -t transcription.txt -a -p 2.35
```

Using by python code:

```shell
pip install pyMV2H
```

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

print(mv2h(reference_file, transcription_file))
```

The result has each score as a property (`multi_pitch`, `voice`, `meter`, `note_value`, `harmony` and `mv2h`).
For a transcription which is not on the clock of the reference, align it first:

```python
from pyMV2H.utils.align_files import align_files

aligned_transcription, result = align_files(reference_file, transcription_file)
print(result.mv2h)
```

A `Music` can also be created from values, without a file:

```python
from pyMV2H.utils.music import Music
from pyMV2H.utils.types import Note, Key

# Note(pitch, onset, score onset, score offset, voice), with the times in milliseconds
music = Music(tatums=[], keys=[Key(0, True)], notes=[Note(60, 0, 0, 500, 0)], hierarchy=[])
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

# Important
For convenience at this point, python version doesn't include support for multi-tempo or chords, this repo is implemented for MIDI AMT's algorithms research, and the original repo doesn't extract this info from MIDI files. [ref.](https://github.com/apmcleod/MV2H/blame/master/README.md#L63)


## Next Step's

- [ ] Support for multi-tempo

- [ ] Reduce the number of dependencies

- [ ] Add support to chords

- [ ] MusicXML parser

- [x] Write unit tests

- [ ] Increase the number of Unit Tests

- [ ] Refactor code to be more pythonic
