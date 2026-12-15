"""
The command line of pyMV2H:

    pyMV2H compare_files -g <reference> -t <transcription> [--transcription-frame-size <ms>] [--json]
    pyMV2H f1 -g <reference> -t <transcription> [--onset-tolerance <ms>] [--offset-tolerance <ms>]
              [--offset-ratio <ratio>] [--transcription-frame-size <ms>] [--json]
    pyMV2H midi_converter -i <midi_file> -o <output_file> [--round-times]

<reference> and <transcription> are two files (MIDI, or converted text files), or two folders:
then each file of the reference folder is compared with the file of the same name of the other folder.
"""
import argparse
import json
import os
import sys

from . import __version__

# What a piece can end with. The name of a piece is its file name without it.
EXTENSIONS = ('.mid.txt', '.midi.txt', '.mid', '.midi', '.txt')

MV2H_COLUMNS = {
    'multi_pitch': 'Multi-pitch', 'voice': 'Voice', 'meter': 'Meter',
    'note_value': 'Value', 'harmony': 'Harmony', 'mv2h': 'MV2H',
}
F1_COLUMNS = {'f1': 'F1', 'precision': 'Precision', 'recall': 'Recall'}


def convert_midi(args):
    # Imported here: reading MIDI is not needed, and is slow to import, for the other commands
    from .converter.midi_converter import MidiConverter

    MidiConverter(file=args.input, output=args.output).convert_file(round_times=args.round_times)


def compare_files(args):
    from . import compare

    def scores(reference, transcription):
        result = compare(reference, transcription, transcription_frame_size=args.transcription_frame_size)
        return {name: getattr(result, name) for name in MV2H_COLUMNS}, str(result)

    _run(args, scores, MV2H_COLUMNS)


def f1(args):
    from . import note_f1

    def scores(reference, transcription):
        score = note_f1(
            reference, transcription, args.onset_tolerance, args.offset_tolerance, args.offset_ratio,
            args.transcription_frame_size
        )
        text = '\n'.join(f'{title + ":":<12}{value}' for title, value in zip(F1_COLUMNS.values(), score))
        return score._asdict(), text

    _run(args, scores, F1_COLUMNS)


def _run(args, scores, columns: dict):
    """
    Score two files, or every pair of files of two folders, and print the result.

    :param scores: the function which scores a pair: it returns the scores by name, and their text
    :param columns: the title of each score
    """
    if not os.path.isdir(args.reference) and not os.path.isdir(args.transcription):
        values, text = scores(args.reference, args.transcription)
        print(json.dumps(values, indent=2) if args.json else text)
        return

    pairs = _pair_files(args.reference, args.transcription)
    by_piece = {name: scores(reference, transcription)[0] for name, reference, transcription in pairs}
    mean = {column: sum(values[column] for values in by_piece.values()) / len(by_piece) for column in columns}

    if args.json:
        print(json.dumps({'pieces': by_piece, 'mean': mean}, indent=2))
        return

    width = max(len(name) for name in [*by_piece, 'mean'])
    print(' '.join([' ' * width, *(f'{title:>11}' for title in columns.values())]))
    for name, values in [*by_piece.items(), ('mean', mean)]:
        print(' '.join([f'{name:<{width}}', *(f'{values[column]:>11.4f}' for column in columns)]))


def _pair_files(reference_folder: str, transcription_folder: str) -> list:
    """
    Pair each piece of the reference folder with the piece of the same name of the transcription folder.

    :return: a list of (name of the piece, reference file, transcription file), ordered by name
    """
    for folder in (reference_folder, transcription_folder):
        if not os.path.isdir(folder):
            sys.exit(f'pyMV2H: error: {folder} is not a folder: give two files or two folders')

    references, transcriptions = _pieces(reference_folder), _pieces(transcription_folder)
    for name in sorted(set(references) - set(transcriptions)):
        print(f'pyMV2H: warning: no transcription of {name} in {transcription_folder}', file=sys.stderr)

    pairs = [(name, references[name], transcriptions[name]) for name in sorted(references) if name in transcriptions]
    if len(pairs) == 0:
        sys.exit(f'pyMV2H: error: no piece of {reference_folder} has a file of the same name in {transcription_folder}')
    return pairs


def _pieces(folder: str) -> dict:
    """
    The file of each piece of a folder, by the name of the piece. A converted text file is preferred
    to the MIDI file of the same piece: it is faster to read.
    """
    # The name of the piece and the kind of each file: its place in EXTENSIONS, text files first
    found = list()
    for file_name in sorted(os.listdir(folder)):
        kind = next((kind for kind, extension in enumerate(EXTENSIONS) if file_name.lower().endswith(extension)), None)
        if kind is not None:
            found.append((file_name[:-len(EXTENSIONS[kind])], '.txt' not in EXTENSIONS[kind], file_name))

    pieces: dict = dict()
    for name, is_midi, file_name in sorted(found):
        pieces.setdefault(name, os.path.join(folder, file_name))
    return pieces


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='pyMV2H',
        description='A python implementation of the MV2H metric for music transcription.',
        epilog='For help using this tool, please open an issue on the Github repository: '
               'https://github.com/lucasmpaim/pyMV2H',
    )
    parser.add_argument('--version', action='version', version=__version__)
    commands = parser.add_subparsers(dest='command', metavar='<command>', required=True)

    # The arguments of the commands which compare two pieces
    pieces = argparse.ArgumentParser(add_help=False)
    pieces.add_argument('-g', dest='reference', metavar='<reference>', required=True,
                        help='the reference: a MIDI file or a converted text file, or a folder of them')
    pieces.add_argument('-t', dest='transcription', metavar='<transcription>', required=True,
                        help='the transcription: a file, or a folder with files of the same names')
    pieces.add_argument('--transcription-frame-size', metavar='<ms>', type=float, default=None,
                        help='the time between two frames of the model which made the transcription, in '
                             'milliseconds (1000 / frames per second). Its notes are moved to the nearest frame, '
                             'where the model put them before a MIDI file moved them to its ticks')
    pieces.add_argument('--json', action='store_true', help='print the scores as JSON')

    compare = commands.add_parser(
        'compare_files', parents=[pieces], help='the MV2H of a transcription against its reference'
    )
    compare.set_defaults(run=compare_files)

    notes = commands.add_parser(
        'f1', parents=[pieces], help='the F1 score, precision and recall of the notes of a transcription'
    )
    notes.add_argument('--onset-tolerance', metavar='<ms>', type=float, default=None,
                       help='how far the start of a note can be from the reference, in milliseconds (default: 50)')
    notes.add_argument('--offset-tolerance', metavar='<ms>', type=float, default=None,
                       help='how far the end of a note can be from the reference, in milliseconds '
                            '(default: the ends are not compared)')
    notes.add_argument('--offset-ratio', metavar='<ratio>', type=float, default=None,
                       help='how far the end of a note can be from the reference, as a part of the duration of the '
                            'reference note. The largest of it and --offset-tolerance (50 when it is not given) is '
                            'used: 0.2 is the rule of mir_eval, 50 ms or 20%% of the duration')
    notes.set_defaults(run=f1)

    converter = commands.add_parser(
        'midi_converter', help='convert a MIDI file to a text file, which the other commands read faster'
    )
    converter.add_argument('-i', dest='input', metavar='<midi_file>', required=True, help='the MIDI file')
    converter.add_argument('-o', '--output', metavar='<output_file>', required=True, help='the output file')
    converter.add_argument('--round-times', action='store_true',
                           help='write the times as whole milliseconds, the format the original MV2H reads. By '
                                'default they are written as they are in the MIDI file, with their decimals')
    converter.set_defaults(run=convert_midi)

    return parser


def main(argv=None):
    """Main CLI entrypoint."""
    args = build_parser().parse_args(argv)
    args.run(args)
