# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

pyMV2H is a pure-Python port of the Java [MV2H](https://github.com/apmcleod/MV2H) metric (McLeod & Steedman, ISMIR 2018) for evaluating polyphonic music transcription. It is published on PyPI; the version lives in `pyMV2H/__init__.py` (read from there by `pyproject.toml`) and release notes in `CHANGELOG.md`.

The owner uses it to compare MIDI files that are already time-aligned and have a single time signature, and considers the note F1 score the most important number it produces. Multi-tempo support, chords, MusicXML and alignment are deliberately out of scope.

## Commands

Packaging is `pyproject.toml` with setuptools (no lock file, no checked-in venv). The package must be installed before testing, because a few tests shell out to the `pyMV2H` console script and need it on `PATH`.

```bash
uv venv --python 3.12 venv            # `venv/` is git-ignored
uv pip install --python venv/bin/python -e '.[test,lint]'
source venv/bin/activate

pytest                                 # ~110 tests, about 10 s (most of it is the mir_eval comparison)
pytest tests/test_meter.py::TestGroupings::test_groupings_start_after_an_anacrusis
pytest --cov=pyMV2H --cov-report=term-missing --cov-fail-under=95   # what CI runs

flake8 .                               # settings in .flake8 (127 columns, complexity 10); any warning fails CI
mypy                                   # settings in pyproject.toml

pyMV2H compare_files -g reference.mid -t transcription.mid [--json]     # files or two folders
pyMV2H f1 -g reference.mid -t transcription.mid [--offset-ratio 0.2] [--onset-tolerance 50] [--offset-tolerance 50] [--json]
pyMV2H midi_converter -i in.mid -o out.txt
```

CI (`.github/workflows/python-package.yml`) runs flake8, mypy and pytest with coverage on every push for Python 3.10–3.14, and `pyproject.toml` requires 3.10, so keep the code free of syntax newer than 3.10 unless both are updated. It also fails if `mir_eval` is not importable, because the tests that compare against it skip themselves when it is missing.

Releasing: bump `__version__`, head the `CHANGELOG.md` section with the version, push, then publish a GitHub release whose tag is that version (`2.0.0`, no `v` needed). `.github/workflows/publish.yml` then builds, tests the wheel and uploads to PyPI through trusted publishing (no token; the `pypi` environment and the publisher entry on PyPI must exist). It refuses a tag that differs from `__version__`.

## Architecture

There are two stages. They can be chained in memory or through a text file: `pyMV2H.compare()` and `pyMV2H.note_f1()` (in `pyMV2H/__init__.py`) and the CLI accept a MIDI file, a text file or a `Music` for each piece. `Music.from_file` sniffs the `MThd` header and goes through `Music.from_midi` → `BaseConverter.to_music()`, which must stay equal to writing the text file and reading it back (same rounding; `tests/test_midi_shortcut.py` checks it for every fixture). The text file remains as a cache for pieces compared many times.

1. **Convert** (`converter/`): `MidiConverter` reads a MIDI file with `mido` (the only runtime dependency) and writes the MV2H text format. `get_notes` pairs note-ons with note-offs track by track and converts ticks to seconds through the file's tempo map; it reproduces what `pretty_midi` returned (same float arithmetic, same voice numbering: one voice per program/channel/track in order of first note), which was checked note for note on random files when `pretty_midi` was dropped, so change it with care. The tempo, time signature, key signatures and length come from one pass over mido's merged events (`MidiMeta`). `BaseConverter.convert_file` owns the output format; a new input format subclasses it and implements the `get_*` methods.
2. **Score** (`utils/music.py`, `metrics/`): `Music.from_file` parses the text format into a complete `Music`, and `metrics/mv2h.py::mv2h(reference, transcription)` computes the five sub-scores and returns an `MV2H` object (`utils/mv2h.py`).

The text format, one record per line, times in milliseconds:

```
Note <pitch> <onset> <score_onset> <score_offset> <voice>
Tatum <time>
Hierarchy <beats_per_bar>,<sub_beats_per_beat> <tatums_per_sub_beat> a=<anacrusis_length> [<time>]
Key <tonic 0-11> <Maj|Min> [<time>]
```

Times are written exactly by default, with decimals (`time_to_text` / `text_to_time` in `utils/types.py`): a note time is written as the digits of its seconds with the point moved three places, so reading it back restores the `TimeFromSeconds` bit for bit, and a converted file is the same `Music` as its MIDI (tested for every fixture and five tick resolutions, and on the owner's corpus: identical scores for all 165 pairs). `convert_file(round_times=True)` / `midi_converter --round-times` writes whole milliseconds instead, which is the only thing the Java tool reads and what the fixtures in `tests/input_files/transcription_files` are; integer times are read back as `int`. `round_times=True` on `Music.from_file` rounds whatever it reads. A note time with a decimal point is always read as seconds-derived, so a hand-written `500.5` becomes the float next to it.

These map to the `NamedTuple` classes in `utils/types.py` (`Note`, `Tatum`, `Hierarchy`, `Key`), which are the data model everywhere; they are hashable on purpose. The public names are re-exported lazily from the top-level package through a module `__getattr__` (`_EXPORTS` in `__init__.py`), so `import pyMV2H` and the CLI load neither `mido` nor the metrics until they are used; a test asserts that. Add new public names to `_EXPORTS`.

How the pieces of the score fit together:

- The argument order everywhere is reference (ground truth) first, transcription second.
- `Music` is built once and then only read: its constructor sorts the notes, keeps one key, tatum and hierarchy per time (the last one wins, as in Java), splits the notes into `Voice`s and links each voice's `NoteCluster`s (notes sharing score onset and score offset) to the clusters that follow them. The metrics do not modify it.
- `mv2h()` calls the five metrics in `metrics/` (`multi_pitch`, `voice`, `meter`, `note_value`, `harmony`). `voice_score` returns the (transcription note, reference note) pairs whose voice connections were right, and `note_value_score` is computed on those pairs. The metrics return raw scores; `MV2H` applies the `MV2HWeights`.
- **Note matching** (`utils/matches.py::match_notes`) is the base of multi-pitch, voice and note value. It has two modes. Onset only (the default, and the only one `mv2h()` uses): each transcription note takes the first free reference note of its pitch within `onset_tolerance`, in order, exactly as the Java does; which note pairs with which matters downstream, so do not replace it with another matching. With `offset_tolerance` and/or `offset_ratio` (options of `multi_pitch_accuracy` / `note_f1` / `pyMV2H f1` only): the offsets must agree too, and a maximum bipartite matching is used because first-free can then miss matches. (Onset only is also completed to a maximum matching when the notes are not in onset order.) `offset_ratio` is mir_eval's rule (tolerance = max(ratio x reference duration, 50 ms or `offset_tolerance`)), and `_mir_eval_offsets_match` deliberately computes it the way mir_eval does, in float seconds with the difference rounded to 4 decimals, instead of in exact milliseconds: on a frame grid (the owner's models work on 32 ms frames) an offset error often equals the tolerance exactly, mir_eval's float product then lands just below it about a quarter of the time, and the owner wants mir_eval's number. Do not "fix" it to exact arithmetic; `test_pieces_on_a_grid_of_frames` guards it.
- **Frame grid** (`Music.quantized`, `transcription_frame_size` on `compare` / `note_f1` / the CLI): moves note times to the nearest multiple of a model's frame size, undoing what a MIDI file's tick resolution did to them (480 ticks per beat at 120 BPM cannot hold a 32 ms grid; about 4% of times come back 1 ms off after the converter's rounding to milliseconds). The owner's transcriptions come from 32 ms frames, and asked for this in pyMV2H rather than changing the tick resolution where the MIDI is written (in sanfonaai). It only matters for `offset_ratio`, where grid offsets land exactly on the tolerance. `test_pieces_on_a_grid_of_frames_through_midi_files` checks the whole path against mir_eval. Only the transcription is snapped by the parameter; the reference is left alone unless the caller quantizes it.
- **Note times are exact, and compared as mir_eval compares them.** A MIDI file is read with the exact tick times (`TimeFromSeconds` floats in `utils/types.py`: milliseconds that remember the seconds they came from), by `compare`, `note_f1`, the CLI and `Music.from_file` alike; `round_times=True` gives the whole milliseconds of the MV2H text format instead. A text file converted with the default settings holds the same exact times. All time comparisons in matching go through `times_match` / `seconds_of` (seconds, difference rounded to 4 decimals); for integer milliseconds that is a plain `<=`. The reasons, all measured: rounding turned a 50.4 ms onset error into 50 ms; `(s * 1000) / 1000 != s` for some tick times, which flips mir_eval's verdict on exact ties (3% of them at 500 ticks per beat); and two notes 50.02 ms apart are within 50 ms for mir_eval. Do not replace any of this with plain comparisons or rounding.
- **Equal notes are distinct notes.** Two notes with the same pitch, times and voice are two notes, as in Java, where notes are compared by identity. Count matches from the list `match_notes` returns and look partners up by `id()` (as `voice_score` does), never through a `dict` keyed by the note, in which they collapse.
- `MV2H` holds the sub-scores and the weights; `.mv2h` is the weighted mean. Its `__str__` is the CLI output.
- Matching tolerances (`ONSET_DELTA` 50 ms, `DURATION_DELTA` 100 ms, `GROUPING_EPSILON` 50 ms) live in `utils/algorithm_config.py` and are read from that module at call time, so they can be changed at runtime; never `from ... import ONSET_DELTA`, which would freeze the value.
- The CLI (`cli.py`) is an `argparse` parser with one sub-parser and one function per subcommand; the heavy imports happen inside those functions. `_run` handles both two files and two folders (pieces paired by file name without extension, text file preferred over MIDI for the same piece).

## Things to know before changing behaviour

- **mir_eval is the oracle for the notes; Java is a regression reference for the rest.** The owner decided (2026-12) that whatever decides which notes match must do what `mir_eval` does, across the whole library and not only in `note_f1`, and that where the Java implementation disagrees it is Java that is wrong.
  - *`mir_eval`*: `tests/test_mir_eval_parity.py` requires F1, precision and recall equal to `mir_eval.transcription.precision_recall_f1_overlap` (onset only, its default 50 ms / 20% offset rule, fixed offset tolerances) on every fixture pair, random pieces, notes in any order, a 32 ms frame grid, MIDI files at five tick resolutions (against the seconds pretty_midi would give, computed in the test) and exact-tie sweeps. `mv2h()`'s multi-pitch is that onset-only F1. On the owner's 165 real recording pairs (`extract_analytics/data`, 5 models x 33 pieces) both are identical to mir_eval + pretty_midi.
  - *The Java implementation*: `tests/test_java_parity.py` reads `tests/input_files/output_java/*.txt` (command lines plus the numbers the Java tool printed; the README there says how to regenerate, Java 17 was at `/usr/bin/java`). It still pins voice, meter, note value and harmony, which mir_eval does not have, and it passes because those cases are text files with whole-millisecond times in onset order, where the mir_eval rules and Java's coincide. If a change needed for mir_eval parity breaks one of these cases, mir_eval wins and the case is updated or dropped.
- **Where Java and this port differ, on purpose.** (1) MIDI files are not rounded to milliseconds, so every score of a MIDI pair can differ from Java's, which only sees the rounded text file. (2) Notes are matched with a maximum matching: first-free (Java's rule) is kept when notes are in onset order, where it is already maximum, and completed by augmenting paths otherwise (`_match_what_is_left`); Java can also miss matches by stopping its search early when onsets differ from score onsets. (3) In the converter, 9 of the 11 MIDI fixtures convert to exactly Java's lines; the two Bach-italian-concerto files differ in 16 lines.
- **Float arithmetic order matters** for parity in the last digits (e.g. how `harmony_score` sums its overlaps, how `voice_score` accumulates its counts).
- **The hot paths rely on sorted data.** `match_notes` indexes notes by pitch, and `Voice.create_connections` and `meter_score` use `bisect` on clusters sorted by onset and groupings sorted by end time. They replaced quadratic scans; keep the "first free match in order" semantics if you touch them, since the scores depend on it.
- **Metrics are deliberately not memoised.** `multi_pitch_accuracy` and `voice_score` used to be `lru_cache`d, which returned stale scores and skipped the `export_details_in_file` CSV (per-note `prefix,pitch,score_onset,score_offset,tp|fp|fn`, opened in append mode) on a repeated call.
- **No alignment.** Both pieces must be on the same clock. The DTW alignment of the original (`-a`, `-p`) was ported and then removed in 2.2 at the owner's request: it enumerated every minimum-cost path and could run practically forever, and the Java README itself recommends an external aligner (Parangonar). Do not bring it back.
- **Known scope limits:** a single tempo and a single time signature are assumed by the converter (the last `set_tempo` and the first `time_signature` it sees; a `1/1` at tick 0 is MuseScore's "no time signature" and is read as 4/4, as Java does), and chords are not supported, so the harmony score only reflects key and is 0 when the reference has no `Key` line.
- `local.py` is just a shim that calls `main()` so the CLI can be run from a checkout without installing.
