
## Unreleased

* Fix the `-p` option of `compare_files`: it now takes a value (`-p <penalty>`) and the penalty is really used by the DTW alignment;
* Fix the harmony score for pieces with more than one key: the reference keys were read from the transcription and the overlap between two keys was over-counted (the score could be greater than 1, or raise an `IndexError`). Scores of pieces with a single key don't change;
* Remove the cache from `multi_pitch_accuracy` and `voice_score`:
  * The multi_pitch details file was not written when the same call was repeated;
  * The voice score was stale when a `Music` was read again;
* Remove `pyMV2H.utils.freeze_args` (only used by the removed cache);
* New unit tests

## 1.1 - We're back

* Add capability to export multi_pitch details in a csv file
  * The idea behind this parameter is write details about the f0-score in a file to be able to plot a histogram from true positives, false negatives and false positives to better analysis from which notes the model are learning and the most common mistakes;

* New unit tests

## 1.0 - Welcome

* Initial release from the library (initial port from Java code)
