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

The text format, one record per line, all times in integer milliseconds:

```
Note <pitch> <onset> <score_onset> <score_offset> <voice>
Tatum <time>
Hierarchy <beats_per_bar>,<sub_beats_per_beat> <tatums_per_sub_beat> a=<anacrusis_length> [<time>]
Key <tonic 0-11> <Maj|Min> [<time>]
```

These map to the `NamedTuple` classes in `utils/types.py` (`Note`, `Tatum`, `Hierarchy`, `Key`), which are the data model everywhere; they are hashable on purpose. The public names are re-exported lazily from the top-level package through a module `__getattr__` (`_EXPORTS` in `__init__.py`), so `import pyMV2H` and the CLI load neither `mido` nor the metrics until they are used; a test asserts that. Add new public names to `_EXPORTS`.

How the pieces of the score fit together:

- The argument order everywhere is reference (ground truth) first, transcription second.
- `Music` is built once and then only read: its constructor sorts the notes, keeps one key, tatum and hierarchy per time (the last one wins, as in Java), splits the notes into `Voice`s and links each voice's `NoteCluster`s (notes sharing score onset and score offset) to the clusters that follow them. The metrics do not modify it.
- `mv2h()` calls the five metrics in `metrics/` (`multi_pitch`, `voice`, `meter`, `note_value`, `harmony`). `voice_score` returns the (transcription note, reference note) pairs whose voice connections were right, and `note_value_score` is computed on those pairs. The metrics return raw scores; `MV2H` applies the `MV2HWeights`.
- **Note matching** (`utils/matches.py::match_notes`) is the base of multi-pitch, voice and note value. It has two modes. Onset only (the default, and the only one `mv2h()` uses): each transcription note takes the first free reference note of its pitch within `onset_tolerance`, in order, exactly as the Java does; which note pairs with which matters downstream, so do not replace it with another matching. With `offset_tolerance` and/or `offset_ratio` (options of `multi_pitch_accuracy` / `note_f1` / `pyMV2H f1` only): the offsets must agree too, and a maximum bipartite matching is used because first-free can then miss matches. `offset_ratio` is mir_eval's rule (tolerance = max(ratio x reference duration, 50 ms or `offset_tolerance`)), and `_mir_eval_offsets_match` deliberately computes it the way mir_eval does, in float seconds with the difference rounded to 4 decimals, instead of in exact milliseconds: on a frame grid (the owner's models work on 32 ms frames) an offset error often equals the tolerance exactly, mir_eval's float product then lands just below it about a quarter of the time, and the owner wants mir_eval's number. Do not "fix" it to exact arithmetic; `test_pieces_on_a_grid_of_frames` guards it.
- **Frame grid** (`Music.quantized`, `transcription_frame_size` on `compare` / `note_f1` / the CLI): moves note times to the nearest multiple of a model's frame size, undoing what a MIDI file's tick resolution did to them (480 ticks per beat at 120 BPM cannot hold a 32 ms grid; about 4% of times come back 1 ms off after the converter's rounding to milliseconds). The owner's transcriptions come from 32 ms frames, and asked for this in pyMV2H rather than changing the tick resolution where the MIDI is written (in sanfonaai). It only matters for `offset_ratio`, where grid offsets land exactly on the tolerance. `test_pieces_on_a_grid_of_frames_through_midi_files` checks the whole path against mir_eval. Only the transcription is snapped by the parameter; the reference is left alone unless the caller quantizes it.
- **Two kinds of note times.** `Music.from_file` / `from_midi` / `compare` round MIDI note times to whole milliseconds (the MV2H text format, Java parity). `note_f1` and `pyMV2H f1` read them with `round_times=False`: the exact tick times, as `TimeFromSeconds` floats (`utils/types.py`), which are milliseconds but remember the seconds they came from. That is what makes the F1 equal mir_eval + pretty_midi: rounding turned a 50.4 ms onset error into 50 ms, and `(s * 1000) / 1000 != s` for some tick times, which flips mir_eval's verdict on exact ties. All time comparisons in matching go through `times_match` / `seconds_of` (mir_eval's arithmetic: seconds, difference rounded to 4 decimals); for integer milliseconds that is identical to a plain `<=`, so the MV2H scores are unaffected. Do not replace them with plain comparisons. Verified on the owner's 165 real recording pairs (identical to mir_eval) and guarded by `test_exact_times_of_midi_files` and `test_one_note_off_by_exactly_its_tolerance_on_the_ticks_of_a_file`.
- **Equal notes are distinct notes.** Two notes with the same pitch, times and voice are two notes, as in Java, where notes are compared by identity. Count matches from the list `match_notes` returns and look partners up by `id()` (as `voice_score` does), never through a `dict` keyed by the note, in which they collapse.
- `MV2H` holds the sub-scores and the weights; `.mv2h` is the weighted mean. Its `__str__` is the CLI output.
- Matching tolerances (`ONSET_DELTA` 50 ms, `DURATION_DELTA` 100 ms, `GROUPING_EPSILON` 50 ms) live in `utils/algorithm_config.py` and are read from that module at call time, so they can be changed at runtime; never `from ... import ONSET_DELTA`, which would freeze the value.
- The CLI (`cli.py`) is an `argparse` parser with one sub-parser and one function per subcommand; the heavy imports happen inside those functions. `_run` handles both two files and two folders (pieces paired by file name without extension, text file preferred over MIDI for the same piece).

## Things to know before changing behaviour

- **There are two oracles, and both are tests.**
  - *The Java implementation*, for all five scores: `tests/test_java_parity.py` reads `tests/input_files/output_java/*.txt`, which hold command lines plus the numbers the Java tool printed. `output_test_cases.txt` is real pieces (compared as strings through the CLI); `generated_test_cases.txt` is 36 pairs of small generated pieces covering several keys, a late first key, an anacrusis, a change of meter, no keys / meter / tatums and repeated notes (compared to 1e-12). The README in that folder says how to build the Java tool and regenerate. Java 17 was available at `/usr/bin/java` on the owner's machine.
  - *`mir_eval`*, for the note F1: `tests/test_mir_eval_parity.py` requires F1, precision and recall equal to `mir_eval.transcription.precision_recall_f1_overlap` (onset only, mir_eval's default 50 ms / 20% offset rule, and fixed offset tolerances) on every fixture pair, on random pieces and on pieces whose times lie on a 32 ms frame grid. The owner trusts `mir_eval` over Java for F1.
- **Where Java and this port still differ, on purpose.** When a note's onset differs from its score onset (never the case for converted MIDI), Java's multi-pitch can be lower: it stops searching for a match early, assuming notes are ordered by onset, and misses some. This port finds them and agrees with `mir_eval`. For MIDI-style data the two agreed on all 121 fixture pairs and 840 generated pairs. In the converter, 9 of the 11 MIDI fixtures convert to exactly Java's lines; the two Bach-italian-concerto files differ in 16 lines (times 1 ms apart, one zero-length note, the last tatum).
- **Float arithmetic order matters** for parity in the last digits (e.g. how `harmony_score` sums its overlaps, how `voice_score` accumulates its counts).
- **The hot paths rely on sorted data.** `match_notes` indexes notes by pitch, and `Voice.create_connections` and `meter_score` use `bisect` on clusters sorted by onset and groupings sorted by end time. They replaced quadratic scans; keep the "first free match in order" semantics if you touch them, since the scores depend on it.
- **Metrics are deliberately not memoised.** `multi_pitch_accuracy` and `voice_score` used to be `lru_cache`d, which returned stale scores and skipped the `export_details_in_file` CSV (per-note `prefix,pitch,score_onset,score_offset,tp|fp|fn`, opened in append mode) on a repeated call.
- **No alignment.** Both pieces must be on the same clock. The DTW alignment of the original (`-a`, `-p`) was ported and then removed in 2.2 at the owner's request: it enumerated every minimum-cost path and could run practically forever, and the Java README itself recommends an external aligner (Parangonar). Do not bring it back.
- **Known scope limits:** a single tempo and a single time signature are assumed by the converter (the last `set_tempo` and the first `time_signature` it sees; a `1/1` at tick 0 is MuseScore's "no time signature" and is read as 4/4, as Java does), and chords are not supported, so the harmony score only reflects key and is 0 when the reference has no `Key` line.
- `local.py` is just a shim that calls `main()` so the CLI can be run from a checkout without installing.
