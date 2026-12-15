
## 2.5 - To the last bit

Which notes are right is now decided exactly as [mir_eval](https://github.com/mir-evaluation/mir_eval) decides it, everywhere in the library. On real recordings (5 models, 33 pieces), 35 of 165 comparisons had another number of right notes than mir_eval with pretty_midi; they are now all equal, for the F1 with and without the offsets and for the Multi-pitch score of MV2H. mir_eval is the reference for the notes: where the original MV2H does something else, it is the original which is not followed.

### Changes in the scores

* A MIDI file is read with the exact times of its notes, tatums and keys, as pretty_midi reads it. The times were rounded to whole milliseconds, as the text files of the original MV2H have them, so a note 50.4 ms after its reference (wrong for mir_eval) was 50 ms after it, and right. This is for `pyMV2H.compare`, `pyMV2H.note_f1`, the command line, `Music.from_file` and `Music.from_midi`;
  * On those recordings the Multi-pitch score changed for 35 comparisons, and with it the Voice score (by 0.066 at most); the note value score, which is a ratio of durations, moves by up to 0.019, and MV2H by up to 0.0085;
  * `round_times=True` (`Music.from_file`, `Music.from_midi`, `MidiConverter.to_music`) gives the rounded times back, and so the scores of the original MV2H for a MIDI file;
* A converted text file has the exact times too, with their decimals (`Note 68 0 0 498.95833333333334 0`): it is the same music as the MIDI file, to the last bit, and gives the same scores. The original MV2H only reads whole milliseconds, so:
  * `MidiConverter.convert_file(round_times=True)` and `pyMV2H midi_converter --round-times` write a file as the original does. For 9 of the 11 MIDI files of the tests it is, line for line, the file the original writes;
  * Files with whole milliseconds are read as before;
* Two times are compared as mir_eval compares them: in seconds, with the difference rounded to a tenth of a millisecond. Nothing changes for whole milliseconds, but two notes 50.02 ms apart are within 50 ms;
* The exact times keep the seconds they were computed from (`pyMV2H.utils.types.TimeFromSeconds`), because mir_eval's answer for a note which is off by exactly its tolerance depends on the last bit of those seconds;
* As many notes as possible are matched also when only the onsets are compared, as in mir_eval. Giving each note the first free one, as the original does, is the same when the notes are in the order of their onsets, as in any MIDI file; in another order it could leave out a note which had a match.

### Tests

* MIDI files at five resolutions against mir_eval on the seconds pretty_midi gives for them; the notes which are off by exactly their tolerance on the ticks of a file; notes in any order; and the comparison of two times on its own.

## 2.4 - Back on the grid

* The notes of a transcription can be put back on the frames of the model which wrote them. A MIDI file counts in ticks, and at 480 ticks per beat a frame of 32 ms is 30.72 ticks: each time is stored at the nearest tick and some are read back one millisecond off, which changes the "onset + offset" F1 of the notes which are off by exactly their tolerance:
  * New `transcription_frame_size` parameter of `pyMV2H.compare` and `pyMV2H.note_f1`, and `--transcription-frame-size` option of `pyMV2H compare_files` and `pyMV2H f1`: the time between two frames of the model, in milliseconds;
  * New `Music.quantized(frame_size)`, to do the same to any piece (a reference which was made from frames, for example);
  * With it, the F1 of a transcription which went through a MIDI file is the one mir_eval gives for the notes the model wrote.

## 2.3 - On + off

* The F1 score of the notes can compare the offsets as mir_eval does, with a tolerance which grows with the duration of the note:
  * New `offset_ratio` parameter of `pyMV2H.note_f1` and `multi_pitch_accuracy`, and `--offset-ratio` option of `pyMV2H f1`. The end of a note can be off by that part of the duration of the reference note, or by 50 ms, whichever is larger: `offset_ratio=0.2` is the "onset + offset" F1 of mir_eval with its defaults;
  * With `offset_ratio`, `offset_tolerance` is the smallest tolerance (instead of 50 ms). Alone it is still a fixed tolerance;
  * The score is the same number mir_eval gives, also for a note whose end is off by exactly its tolerance, which happens often when the times come from frames.
* New tests for a note which is off by exactly each tolerance, and by one millisecond less and more: on their own, and against mir_eval.

## 2.2 - Double checked

This version removes the alignment and renames part of the python API (see "Breaking changes").

### Breaking changes

* The alignment of a transcription which is not on the clock of its reference is removed: it tried every possible alignment, so it could take very long, and the original MV2H itself recommends a dedicated aligner (like [Parangonar](https://github.com/sildater/parangonar)) instead. Align the files before comparing them. What is gone:
  * The `-a` and `-p` options of `pyMV2H compare_files`;
  * The `align` parameter of `pyMV2H.compare`;
  * `pyMV2H.utils.align_files`, `pyMV2H.utils.alignment_node` and `pyMV2H.utils.convert_time`, `Music.align`, `Music.get_notes_grouped_by_onset` and `algorithm_config.NON_ALIGNMENT_PENALTY`;
* `tqdm` is no longer a dependency: `mido` is the only one;
* Names:
  * `Note`: `on`, `on_val` and `off_val` are now `onset`, `score_onset` and `score_offset`;
  * `Hierarchy`: `bpb`, `sbpb`, `tpsb` and `al` are now `beats_per_bar`, `sub_beats_per_beat`, `tatums_per_sub_beat` and `anacrusis_length`;
  * The arguments `p_music`, `t_music`, `p_notes` and `t_notes` are now `reference`, `transcription`, `reference_notes` and `transcription_notes` (the reference is still the first one);
  * The last argument of `Music` is `hierarchies`;
  * The text format of the files does not change;
* `voice_score(..., return_match_mapping=True)` returns pairs (transcription note, reference note), and `note_value_score` takes them as its only optional argument;
* `pyMV2H.utils.matches.match_note_list` is removed: use `match_notes`;
* The text of a result (`str(result)`, what the command line prints) has no blank line before it.

### New

* The main names can be imported from the package: `from pyMV2H import Music, mv2h, multi_pitch_accuracy, Note, Key, Tatum, Hierarchy, MV2HWeights, MV2H, MidiConverter`;
* `pyMV2H.note_f1(reference, transcription, onset_tolerance=None, offset_tolerance=None)`: the F1 score, precision and recall of the notes, straight from MIDI files, converted files or `Music`;
* Command line:
  * New `pyMV2H f1` command, with `--onset-tolerance` and `--offset-tolerance`;
  * `--json` prints the scores as JSON;
  * `-g` and `-t` can be two folders: each piece is compared with the file of the same name, and the scores of each piece are printed with their mean;
* The tolerances of `pyMV2H.utils.algorithm_config` can be changed: they are read when a score is computed (changing them did nothing before);
* The package has type hints (`py.typed`).

### Fixes

The scores were compared with the original Java implementation on many generated pieces, which found these differences:

* Harmony:
  * The score is the share of the time from the first key of the reference to the end of the piece. It was the share of the whole piece, so a piece whose first key is not at time 0 could not reach 1;
  * Relative keys (0.3) were only recognized in one direction, and a wrong pair of keys was taken as relative;
  * A piece with keys and no notes raised `ZeroDivisionError`;
* Meter: a piece without `Hierarchy` line, or before its first one, is in 4/4 as in the original. It had no meter at all, and a meter score of 0;
* Voice and note value:
  * Two equal notes (same pitch, times and voice) were counted as one;
  * The notes of a voice are grouped by their onset in the score, not by their performed onset (they are the same in a converted MIDI file).

Nothing changes for a pair of converted MIDI files with one key and one time signature from the start: the scores of all the test files are the same.

### Tests

* The scores are checked against the Java implementation on 36 more cases, with pieces generated to have what the real test files do not (several keys, an anacrusis, changes of meter, repeated notes...);
* The F1 score of the notes is checked against [mir_eval](https://github.com/mir-evaluation/mir_eval), with and without the offsets;
* The CI also runs flake8 and mypy, and requires a test coverage of 95%.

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
