# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

pyMV2H is a pure-Python port of the Java [MV2H](https://github.com/apmcleod/MV2H) metric (McLeod & Steedman, ISMIR 2018) for evaluating polyphonic music transcription. It is published on PyPI; the version lives in `pyMV2H/__init__.py` and release notes in `CHANGELOG.md`.

## Commands

Packaging is plain `setup.py` (no `pyproject.toml`, no lock file, no checked-in venv). The package must be installed before testing, because the tests shell out to the `pyMV2H` console script and need it on `PATH`.

```bash
uv venv --python 3.12 venv            # `venv/` is git-ignored; the Homebrew default python3 (3.15) is too new for the deps
uv pip install --python venv/bin/python -e '.[test]'
source venv/bin/activate

pytest                                 # 13 tests, a few seconds
pytest tests/commands/test_mv2h_metrics.py::TestCompareFiles::test_same_music_midi_should_return_a_perfect_match
pytest --cov=pyMV2H --cov-report=term-missing

# what CI runs as lint (only the first is blocking)
flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics
flake8 . --count --exit-zero --max-complexity=10 --max-line-length=127 --statistics

pyMV2H midi_converter -i in.mid -o out.txt
pyMV2H compare_files -g reference.txt -t transcription.txt [-a] [-p <penalty>]
```

CI (`.github/workflows/python-package.yml`) runs flake8 and pytest on every push for Python 3.10–3.14 (the oldest and newest the `ubuntu-latest` runner offered when it was last updated), so keep the code free of syntax newer than 3.10 unless the matrix is updated too.

## Architecture

There are two stages, and they only communicate through a text file:

1. **Convert** (`converter/`): `MidiConverter` reads a MIDI file with `pretty_midi` (notes; each instrument becomes a voice) and `mido` (tempo, time signature, key signature) and writes the MV2H text format. `BaseConverter.convert_file` owns the output format; a new input format (MusicXML is on the README's to-do list) subclasses it and implements the `get_*` methods.
2. **Score** (`utils/music.py`, `metrics/`): `Music.from_file` lazily parses that text format, and `metrics/mv2h.py::mv2h(reference, transcription)` computes the five sub-scores and returns an `MV2H` object (`utils/mv2h.py`).

The text format, one record per line, all times in integer milliseconds:

```
Note <pitch> <on> <on_val> <off_val> <voice>
Tatum <time>
Hierarchy <beats_per_bar>,<sub_beats_per_beat> <tatums_per_sub_beat> a=<anacrusis_length> [<time>]
Key <tonic 0-11> <Maj|Min> <time>
```

These map to the namedtuples in `utils/pojos.py` (`NOTE`, `TATUM`, `HIERARCHY`, `KEY`), which are the data model everywhere; they are hashable on purpose (used as dict keys and cache keys).

How the pieces of the score fit together:

- `mv2h()` calls the five metrics in `metrics/` (`multi_pitch`, `voice`, `meter`, `note_value`, `harmony`). `note_value_score` depends on the note matches returned by `multi_pitch_accuracy` and `voice_score`, so those two run first and also return their matches.
- `MV2H` holds the sub-scores and an `MV2H_WEIGHTS`; `.mv2h` is the weighted mean. It defines an ordering (overall score, then multi-pitch, voice, meter, value, harmony as tie-breakers) that alignment relies on to pick the best candidate. Its `__repr__` is the CLI output.
- **Alignment** (`utils/align_files.py`, the `-a` flag): for transcriptions that are not on the reference's clock. Notes are grouped by onset, a DTW matrix is built over the groups (cost is `1 - F1` of the pitch multisets, plus `NON_ALIGNMENT_PENALTY` for insertions/deletions), *every* minimum-cost path is enumerated as a tree of `AlignmentNode`s, each one is used to re-time the transcription (`Music.align` → `utils/convert_time.py`), and the full `mv2h()` is evaluated on each. The best-scoring one wins. This is why `-a` can be very slow on long or ambiguous pieces (a tqdm bar shows candidates evaluated) and why slow cases were dropped from the tests.
- Matching tolerances (`ONSET_DELTA` 50 ms, `DURATION_DELTA` 100 ms, `GROUPING_EPSILON` 50 ms) are module constants in `utils/algorithm_config.py`.
- The CLI (`cli.py`) is docopt-driven: the subcommand name in the usage string is matched to a module of the same name in `commands/`, and the first non-`Base` class found in that module is instantiated and run. Adding a subcommand means a usage line, a module with that exact name, and an import in `commands/__init__.py`.

## Things to know before changing behaviour

- **The Java implementation is the oracle.** `tests/input_files/output_java/output_test_cases.txt` holds command lines plus the exact numbers the original Java tool printed; `test_mv2h_output_from_python_and_java_should_be_equal` runs each through the `pyMV2H` CLI and compares the printed values as *strings*. Any change to a metric, to float arithmetic order, or to the `MV2H.__repr__` layout (`Name: value` lines) can break parity. New cases are added to that file, blank-line separated, with `${TRANSCRIPTION_DIR}` standing for `tests/input_files/transcription_files`.
- **Metrics are deliberately not memoised.** `multi_pitch_accuracy` and `voice_score` used to be `lru_cache`d, which returned stale scores for a `Music` that was read again and skipped the `export_details_in_file` CSV (per-note `prefix,pitch,on_val,off_val,tp|fp|fn`, opened in append mode) on a repeated call. The caches never hit during alignment, where every candidate is a new `Music`, so removing them cost nothing there; do not add them back without handling both cases (`tests/test_metrics_not_cached.py`).
- **Tolerances are imported by value.** `utils/matches.py` and `metrics/note_value.py` do `from ...algorithm_config import ONSET_DELTA` (etc.), so reassigning those on the `algorithm_config` module at runtime has no effect. `NON_ALIGNMENT_PENALTY` is the exception: `align_files.py` reads it from the module at call time, which is how the CLI's `-p <penalty>` reaches the DTW.
- **Known scope limits (from the README):** a single tempo and a single time signature are assumed (the converter uses the last `set_tempo` and the first `time_signature` it sees), and chords are not supported, so the harmony score only reflects key and is 0 when the reference has no `Key` line. `Music` attributes use `__dunder__` names (`__notes__`, `__voices__`, …) and are read directly by the metrics and tests; call `read_if_needed()` before touching them on a `Music.from_file` instance.
- `local.py` is just a shim that calls `main()` so the CLI can be run from a checkout without installing.
