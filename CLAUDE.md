# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

pyMV2H is a pure-Python port of the Java [MV2H](https://github.com/apmcleod/MV2H) metric (McLeod & Steedman, ISMIR 2018) for evaluating polyphonic music transcription. It is published on PyPI; the version lives in `pyMV2H/__init__.py` (read from there by `pyproject.toml`) and release notes in `CHANGELOG.md`.

## Commands

Packaging is `pyproject.toml` with setuptools (no lock file, no checked-in venv). The package must be installed before testing, because some tests shell out to the `pyMV2H` console script and need it on `PATH`.

```bash
uv venv --python 3.12 venv            # `venv/` is git-ignored; the Homebrew default python3 (3.15) is too new for the deps
uv pip install --python venv/bin/python -e '.[test]'
source venv/bin/activate

pytest                                 # ~50 tests, a few seconds
pytest tests/test_meter.py::TestGroupings::test_groupings_start_after_an_anacrusis
pytest --cov=pyMV2H --cov-report=term-missing

# what CI runs as lint (only the first is blocking); both are clean, keep them so
flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics
flake8 . --count --exit-zero --max-complexity=10 --max-line-length=127 --statistics

pyMV2H midi_converter -i in.mid -o out.txt
pyMV2H compare_files -g reference.txt -t transcription.txt [-a] [-p <penalty>]
```

CI (`.github/workflows/python-package.yml`) runs flake8 and pytest on every push for Python 3.10–3.14 (the oldest and newest the `ubuntu-latest` runner offered when it was last updated), and `pyproject.toml` requires 3.10, so keep the code free of syntax newer than 3.10 unless both are updated.

Releasing: bump `__version__`, head the `CHANGELOG.md` section with the version, push, then publish a GitHub release whose tag is that version (`2.0.0`, no `v` needed). `.github/workflows/publish.yml` then builds, tests the wheel and uploads to PyPI through trusted publishing (no token; the `pypi` environment and the publisher entry on PyPI must exist). It refuses a tag that differs from `__version__`.

## Architecture

There are two stages. They can be chained in memory or through a text file: `pyMV2H.compare()` (in `pyMV2H/__init__.py`, with lazy imports so that `import pyMV2H` stays light) and the CLI accept a MIDI file, a text file or a `Music` for each piece. `Music.from_file` sniffs the `MThd` header and goes through `Music.from_midi` → `BaseConverter.to_music()`, which must stay equal to writing the text file and reading it back (same rounding; `tests/test_midi_shortcut.py` checks it for every fixture). The text file remains as a cache for pieces compared many times.

1. **Convert** (`converter/`): `MidiConverter` reads a MIDI file with `mido` (the only MIDI dependency) and writes the MV2H text format. `get_notes` pairs note-ons with note-offs track by track and converts ticks to seconds through the file's tempo map; it reproduces what `pretty_midi` returned (same float arithmetic, same voice numbering: one voice per program/channel/track in order of first note), which was checked note for note on random files when `pretty_midi` was dropped, so change it with care. The tempo, time signature, key signatures and length come from one pass over mido's merged events. `BaseConverter.convert_file` owns the output format; a new input format (MusicXML is on the README's to-do list) subclasses it and implements the `get_*` methods.
2. **Score** (`utils/music.py`, `metrics/`): `Music.from_file` parses that text format into a complete `Music`, and `metrics/mv2h.py::mv2h(reference, transcription)` computes the five sub-scores and returns an `MV2H` object (`utils/mv2h.py`).

The text format, one record per line, all times in integer milliseconds:

```
Note <pitch> <on> <on_val> <off_val> <voice>
Tatum <time>
Hierarchy <beats_per_bar>,<sub_beats_per_beat> <tatums_per_sub_beat> a=<anacrusis_length> [<time>]
Key <tonic 0-11> <Maj|Min> [<time>]
```

These map to the `NamedTuple` classes in `utils/types.py` (`Note`, `Tatum`, `Hierarchy`, `Key`), which are the data model everywhere; they are hashable on purpose (notes are dict keys in the match tables).

How the pieces of the score fit together:

- `Music` is built once and then only read: its constructor sorts the notes, keeps one key, tatum and hierarchy per time (the last one wins, as in Java), splits the notes into `Voice`s and links each voice's `NoteCluster`s (notes sharing onset and offset) to the clusters that follow them. The metrics do not modify it.
- `mv2h()` calls the five metrics in `metrics/` (`multi_pitch`, `voice`, `meter`, `note_value`, `harmony`). `note_value_score` depends on the note matches returned by `multi_pitch_accuracy` and `voice_score`, so those two run first and also return their matches. The metrics return raw scores; `MV2H` applies the `MV2HWeights`.
- **Note matching** (`utils/matches.py::match_notes`) is the base of multi-pitch, voice and note value. The argument order everywhere is ground truth (`p_`, "provided") first, transcription (`t_`) second. It has two modes. Onset only (the default, and the only one `mv2h()` uses): each transcription note takes the first free ground-truth note of its pitch within `onset_tolerance`, in order, exactly as the Java does; which note pairs with which matters downstream, so do not replace it with another matching. With `offset_tolerance` (an option of `multi_pitch_accuracy` only): the offsets must agree too, and a maximum bipartite matching is used because first-free can then miss matches. Both modes give the same F1, precision and recall as `mir_eval.transcription.precision_recall_f1_overlap` (with `offset_ratio=None`, or `offset_ratio=0, offset_min_tolerance=<tolerance>`), which is a good oracle if this is touched. True positives are counted from the list of matches, not from the `dict` keyed by note, in which equal notes collapse.
- `MV2H` holds the sub-scores and the weights; `.mv2h` is the weighted mean. It is ordered (overall score, then multi-pitch, voice, meter, value, harmony as tie-breakers), which alignment relies on to pick the best candidate. Its `__str__` is the CLI output.
- **Alignment** (`utils/align_files.py`, the `-a` flag): for transcriptions that are not on the reference's clock. Notes are grouped by onset, a DTW matrix is built over the groups (cost is `1 - F1` of the pitch multisets, plus `NON_ALIGNMENT_PENALTY` for insertions/deletions), *every* minimum-cost path is enumerated as a tree of `AlignmentNode`s, each one is used to re-time the transcription (`Music.align` → `TimeConverter` in `utils/convert_time.py`), and the full `mv2h()` is evaluated on each. The best-scoring one wins. The number of candidates is what makes `-a` slow on long or ambiguous pieces (a tqdm bar shows candidates evaluated).
- Matching tolerances (`ONSET_DELTA` 50 ms, `DURATION_DELTA` 100 ms, `GROUPING_EPSILON` 50 ms) are module constants in `utils/algorithm_config.py`.
- The CLI (`cli.py`) is an `argparse` parser with one sub-parser and one function per subcommand; the heavy imports happen inside those functions.

## Things to know before changing behaviour

- **The Java implementation is the oracle.** `tests/input_files/output_java/output_test_cases.txt` holds command lines plus the exact numbers the original Java tool printed; `test_mv2h_output_from_python_and_java_should_be_equal` runs each through the `pyMV2H` CLI and compares the printed values as *strings*. Any change to a metric, to float arithmetic order (e.g. how `harmony_score` sums its overlaps), or to the `MV2H.__str__` layout (`Name: value` lines) can break parity. New cases are added to that file, blank-line separated, with `${TRANSCRIPTION_DIR}` standing for `tests/input_files/transcription_files`. One case (`target`/`output` with `-a`) does not match Java and is skipped through `KNOWN_DIFFERENCES` in that test; the cause is not known.
- **Known differences from the Java source** that were left alone: Python's `round()` rounds halves to even where Java's `Math.round` rounds up (`TimeConverter`, the converter's output); `harmony_score` divides by the piece duration where Java subtracts the time of the first key; a piece without a `Hierarchy` line gets no groupings where Java assumes 4/4; onsets are grouped by `on` where Java uses the score onset. The converted fixtures in `tests/input_files/transcription_files` came from the Java converter; `MidiConverter` reproduces 9 of the 11 exactly (it copies Java's "1/1 at tick 0 means 4/4" rule and its half-up rounding), and the two Bach-italian-concerto files differ in 16 lines (times 1 ms apart, one zero-length note).
- **The hot paths rely on sorted data.** `match_note_list` indexes notes by pitch, `Voice.create_connections` and `meter_score` use `bisect` on clusters sorted by onset and groupings sorted by end time, and `TimeConverter` on anchor times. They replaced quadratic scans (a 35 s alignment became 2 s); keep the "first free match in order" semantics if you touch them, since the scores depend on it.
- **No recursion over the length of a piece.** The alignment enumeration and `AlignmentNode.get_alignment` are loops because a DTW path is as long as both pieces together, past Python's recursion limit at about 1000 onsets.
- **Metrics are deliberately not memoised.** `multi_pitch_accuracy` and `voice_score` used to be `lru_cache`d, which returned stale scores and skipped the `export_details_in_file` CSV (per-note `prefix,pitch,on_val,off_val,tp|fp|fn`, opened in append mode) on a repeated call. The caches never hit during alignment, where every candidate is a new `Music`.
- **Tolerances are imported by value.** `utils/matches.py`, `metrics/meter.py` and `metrics/note_value.py` do `from ...algorithm_config import ONSET_DELTA` (etc.), so reassigning those on the `algorithm_config` module at runtime has no effect. `NON_ALIGNMENT_PENALTY` is the exception: `align_files.py` reads it from the module at call time, which is how the CLI's `-p <penalty>` reaches the DTW.
- **Known scope limits (from the README):** a single tempo and a single time signature are assumed (the converter uses the last `set_tempo` and the first `time_signature` it sees), and chords are not supported, so the harmony score only reflects key and is 0 when the reference has no `Key` line.
- `local.py` is just a shim that calls `main()` so the CLI can be run from a checkout without installing.
