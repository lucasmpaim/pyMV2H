
## Unreleased

### Breaking changes

* The alignment of a transcription which is not on the clock of its reference is removed: it tried every possible alignment, so it could take very long, and the original MV2H itself recommends a dedicated aligner (like [Parangonar](https://github.com/sildater/parangonar)) instead. Align the files before comparing them. What is gone:
  * The `-a` and `-p` options of `pyMV2H compare_files`;
  * The `align` parameter of `pyMV2H.compare`;
  * `pyMV2H.utils.align_files`, `pyMV2H.utils.alignment_node` and `pyMV2H.utils.convert_time`, `Music.align`, `Music.get_notes_grouped_by_onset` and `algorithm_config.NON_ALIGNMENT_PENALTY`;
* `tqdm` is no longer a dependency: `mido` is the only one.

## 2.1 - Straight from MIDI

* MIDI files can be compared directly, without converting them to a file first:
  * New `pyMV2H.compare(reference, transcription, align=False, weights=None)`, which takes each piece as a MIDI file, a converted text file or a `Music`;
  * `pyMV2H compare_files` takes MIDI files for `-g` and `-t`;
  * `Music.from_file` reads MIDI files too, and there is a new `Music.from_midi`;
  * The converted text file is now optional: it is still the fastest to read when the same piece is compared many times;
* MIDI converter, to give what the original MV2H gives:
  * A 1/1 time signature at the start of a file (MuseScore writes it for a score without time signature) is taken as 4/4. It was converted as a bar of a single beat, which made the meter score of such a file much lower;
  * Times which end in half a millisecond are rounded up;
* `multi_pitch_accuracy` (the F1 score of the notes) has two new parameters, in milliseconds:
  * `offset_tolerance`: a note is only right if it also ends within this time of the reference note. By default the end of the notes is not compared, as before;
  * `onset_tolerance`: the tolerance of the start of the notes, 50 by default;
  * `mv2h()` and the command line do not use them: the MV2H scores are the same;
* Fix `multi_pitch_accuracy` when the transcription has two equal notes (same pitch, times and voice): only one of them was counted as right, and the other one as a false positive and a false negative;
* The documentation of `multi_pitch_accuracy` had its two lists of notes swapped: the reference is the first one;
* New `pyMV2H.utils.matches.match_notes`, which returns the matched notes and the notes without a match;
* `pretty_midi` is no longer a dependency, and `numpy` goes with it: the MIDI converter reads the notes with `mido`, which was already used for everything else. Only `mido` and `tqdm` are installed with pyMV2H now;
  * The converted files are the same. The only difference is for MIDI files with tempo changes outside of the first track (not valid, but they exist): the notes now follow those tempo changes, as the tatums and the keys already did.

## 2.0.1 - MIT

* The license of the project is MIT: the package said "Unlicense" by mistake, and the repository now has a `LICENSE` file;
* New README.

## 2.0 - Pythonic

This version changes the python API (see "Breaking changes"). The command line is the same.

### Breaking changes

* The data of a `Music` has plain names: `music.notes`, `music.keys`, `music.tatums`, `music.hierarchies`, `music.voices` and `music.duration` instead of `music.__notes__`, `music.__keys__`, ...;
* `Music.from_file` reads the file immediately. `Music.read()` and `Music.read_if_needed()` are removed;
* `pyMV2H.utils.pojos` is now `pyMV2H.utils.types`, with `Note`, `Tatum`, `Hierarchy`, `Key`, `Grouping`, `TimeSignature` and `MV2HWeights` instead of `NOTE`, `TATUM`, `HIERARCHY`, `KEY`, `GROUPING`, `MIDI_TIME_SIGNATURE` and `MV2H_WEIGHTS`;
* `convert_time(...)` is replaced by the `TimeConverter` class;
* Removed modules: `pyMV2H.commands`, `pyMV2H.utils.freeze_args`, `pyMV2H.utils.remove_duplicates`, `pyMV2H.utils.normalize_list_size` and `pyMV2H.utils.midi_meta_tonic_map`; `note_comparator` is now `note_sort_key`;
* The converter raises `FileNotFoundError` for a missing file (it was `ctypes.ArgumentError`);
* Python 3.10 or newer is required, and `docopt` is no longer a dependency.

### Fixes

* `-p` option of `compare_files`: it now takes a value (`-p <penalty>`) and the penalty is really used by the DTW alignment;
* Harmony score for pieces with more than one key: the reference keys were read from the transcription and the overlap between two keys was over-counted (the score could be greater than 1, or raise an `IndexError`). Scores of pieces with a single key don't change;
* The weights of `mv2h(..., weights)` were applied twice (a weight of 2 counted as 4);
* Meter score of pieces with an anacrusis: the beats and bars which do not start on the first tatum were never counted. A change of hierarchy was also applied one tatum early;
* Note value score: comparing two pieces without any matching note raised `ZeroDivisionError`, now it is 0;
* Alignment (`-a`):
  * It raised `RecursionError` for pieces with around 1000 different onsets or more;
  * Times after the last note were converted with the first tempo of the alignment instead of the last, and an alignment with a single aligned onset raised `IndexError`;
* Keys, tatums and hierarchies which share a time were not always removed;
* MIDI converter:
  * It wrote the number of sharps/flats of the key instead of its tonic (A major was `3`, now `9`), and the wrong time for a key change;
  * Files in a compound metre (6/8, 9/8, 12/8) were written with a hierarchy that could not be read back;
* `multi_pitch_accuracy` and `voice_score` are no longer cached: the multi_pitch details file was not written when the same call was repeated, and scores could be stale;
* `cli.main()` could only be called once in a process.

### Performance

* The alignment (`-a`) is about 10 to 20 times faster (35 s -> 2 s and 170 s -> 9 s on the test files), with the same results;
* Comparing files without alignment is also faster for long pieces;
* The MIDI converter reads the file once instead of six times.

### Other

* The command line is built with `argparse`: each command has its own `--help` and the arguments are checked;
* `MV2H` results can be compared with `==`, `<=` and `>=`, and `repr()` shows the scores in one line;
* The packaging moved to `pyproject.toml`;
* The CI runs on Python 3.10 to 3.14;
* Many new unit tests (from 6 to 52).

## 1.1 - We're back

* Add capability to export multi_pitch details in a csv file
  * The idea behind this parameter is write details about the f0-score in a file to be able to plot a histogram from true positives, false negatives and false positives to better analysis from which notes the model are learning and the most common mistakes;

* New unit tests

## 1.0 - Welcome

* Initial release from the library (initial port from Java code)
