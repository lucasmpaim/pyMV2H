# Reference output of the original MV2H

The numbers in this folder were printed by the Java implementation (https://github.com/apmcleod/MV2H) and are
what `tests/commands/test_mv2h_metrics.py` expects from pyMV2H.

- `output_test_cases.txt`: pairs of the files of `../transcription_files`, which the Java converter wrote from
  the MIDI files of `../midi`. They have whole milliseconds, the only times the Java tool writes and reads;
  `pyMV2H midi_converter --round-times` writes the same files (pyMV2H writes the exact times by default).
- `generated_test_cases.txt`: pairs of the files of `../generated`, small random pieces made to have what the
  real files do not: several keys, a first key after the start, an anacrusis, a change of meter, no keys, no
  meter, no tatums, repeated notes. As in a converted MIDI file, the onset of a note is its onset in the score.

Each case is a command line (`-g` the reference, `-t` the transcription) followed by the output of the tool,
and the cases are separated by a blank line.

To compute a case again, or a new one, with Java 8 or newer:

```shell
git clone https://github.com/apmcleod/MV2H && cd MV2H
mkdir bin && javac -d bin $(find src -name "*.java")
java -cp bin mv2h.Main -g reference.txt -t transcription.txt
```

The generated cases were computed with the commit 9af5e6e of that repository.

These files pin the scores mir_eval does not have (voice, meter, note value, harmony). For which notes match,
mir_eval is the reference of pyMV2H, and not this tool: the cases here are text files with whole milliseconds
and notes in the order of their onsets, where both decide the same.

One known difference is left out of these files. When the onset of a note is not its onset in the score, the
Java tool can miss matches between notes (it stops its search early, assuming the notes are ordered by onset),
which lowers its multi-pitch score. pyMV2H finds them, and its multi-pitch score is checked against mir_eval.
