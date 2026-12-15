"""
The command line of pyMV2H:

    pyMV2H midi_converter -i <midi_file> -o <output_file>
    pyMV2H compare_files -g <reference_file> -t <transcription_file> [-a] [-p <penalty>]
"""
import argparse

from . import __version__


def convert_midi(args):
    # Imported here: reading MIDI is not needed, and is slow to import, for the other commands
    from .converter.midi_converter import MidiConverter

    MidiConverter(file=args.input, output=args.output).convert_file()


def compare_files(args):
    from .metrics.mv2h import mv2h
    from .utils import algorithm_config
    from .utils.align_files import align_files
    from .utils.music import Music

    reference = Music.from_file(args.reference)
    transcription = Music.from_file(args.transcription)
    algorithm_config.NON_ALIGNMENT_PENALTY = args.penalty

    if args.align:
        _, result = align_files(reference, transcription)
    else:
        result = mv2h(reference, transcription)
    print(result)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='pyMV2H',
        description='A python implementation of the MV2H metric for music transcription.',
        epilog='For help using this tool, please open an issue on the Github repository: '
               'https://github.com/lucasmpaim/pyMV2H',
    )
    parser.add_argument('--version', action='version', version=__version__)
    commands = parser.add_subparsers(dest='command', metavar='<command>', required=True)

    converter = commands.add_parser(
        'midi_converter', help='convert a MIDI file to a text file, which compare_files reads faster'
    )
    converter.add_argument('-i', dest='input', metavar='<midi_file>', required=True, help='the MIDI file')
    converter.add_argument('-o', '--output', metavar='<output_file>', required=True, help='the output file')
    converter.set_defaults(run=convert_midi)

    compare = commands.add_parser('compare_files', help='score a transcription against its reference')
    compare.add_argument('-g', dest='reference', metavar='<reference_file>', required=True,
                         help='the reference: a MIDI file or a converted text file')
    compare.add_argument('-t', dest='transcription', metavar='<transcription_file>', required=True,
                         help='the transcription: a MIDI file or a converted text file')
    compare.add_argument('-a', dest='align', action='store_true', help='align both files')
    compare.add_argument('-p', dest='penalty', metavar='<penalty>', type=float, default=1.0,
                         help='the DTW insertion and deletion penalty (default: %(default)s)')
    compare.set_defaults(run=compare_files)

    return parser


def main(argv=None):
    """Main CLI entrypoint."""
    args = build_parser().parse_args(argv)
    args.run(args)
