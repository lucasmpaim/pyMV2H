from pyMV2H.utils.convert_time import TimeConverter
from pyMV2H.utils.comparators import note_sort_key
from pyMV2H.utils.pojos import NOTE, TATUM, KEY, HIERARCHY
from pyMV2H.utils.voice import Voice


def need_read(fn):
    def inner(*args, **kwargs):
        music_instance = args[0]
        music_instance.read_if_needed()
        return fn(*args, **kwargs)

    return inner


class Music:

    @classmethod
    def from_file(cls, file_name):
        music = cls(list(), list(), list(), list())
        music.file_name = file_name
        music._has_read = False
        return music

    def __init__(self, tatums, keys, notes, hierarchy):
        self.file_name = None
        self.tatums = tatums
        self.keys = keys
        self.notes = notes
        self.hierarchies = hierarchy
        self._has_read = True
        self.duration = 0.
        self.voices = list()
        self._post_process()
        self._notes_by_onset = list()

    def read_if_needed(self):
        if not self._has_read:
            self.read()

    def read(self):
        self.tatums = list()
        self.keys = list()
        self.notes = list()
        self.hierarchies = list()
        self.voices = list()
        self.duration = 0.
        self._notes_by_onset = list()

        with open(self.file_name, 'r') as file:
            all_lines = file.readlines()
            for line in all_lines:
                self.parse_line(line)
        self._has_read = True
        self._post_process()

    def parse_line(self, line):
        if line.startswith('Note'):
            self._parse_note(line)
        if line.startswith('Key'):
            self._parse_key(line)
        if line.startswith('Hierarchy'):
            self._parse_hierarchy(line)
        if line.startswith('Tatum'):
            self._parse_tatum(line)

    def _parse_note(self, line):
        # Note 47 46000 46000 46474 1
        args = [int(x) for x in line.split(' ')[1:]]
        note = NOTE(*args)
        self.notes.append(note)

    def _parse_tatum(self, line):
        # Tatum 3750
        args = [int(x) for x in line.split(' ')[1:]]
        self.tatums.append(TATUM(*args))

    def _parse_key(self, line):
        # Key 0 Maj 0
        args = line.split(' ')[1:]
        key_to_add = KEY(int(args[0]), args[1].lower() == 'maj', int(args[2]))
        if key_to_add not in self.keys:
            self.keys.append(
                key_to_add
            )

    def _parse_hierarchy(self, line):
        # Hierarchy 3,2 1 a=0 0
        args = [int(x) for x in line.replace(',', ' ').replace('a=', '').split(' ')[1:]]
        if len(args) == 3:
            # time is optional on original description, set it to zero by default
            args.append(0)
        self.hierarchies.append(HIERARCHY(*args))

    @need_read
    def get_notes_grouped_by_onset(self):

        if len(self._notes_by_onset) != 0:
            return self._notes_by_onset

        notes = list()

        most_recent_list = list()
        most_recent_value_onset_time = self.notes[0].on
        most_recent_list.append(self.notes[0])
        notes.append(most_recent_list)

        for note in self.notes[1:]:
            if note.on == most_recent_value_onset_time:
                most_recent_list.append(note)
            else:
                most_recent_list = list()
                most_recent_value_onset_time = note.on
                most_recent_list.append(note)
                notes.append(most_recent_list)
        self._notes_by_onset = notes
        return notes

    def _post_process(self):
        """
        Create music structure
        """
        if self.notes is None:
            return

        self.notes.sort(key=note_sort_key)
        for note in self.notes:
            self.duration = max(self.duration, note.off_val)
            # Create music voices
            while note.voice >= len(self.voices):
                self.voices.append(Voice())
            # add note to voice
            self.voices[note.voice].add_note(note)

        if len(self.keys) > 0:
            self.duration = max(self.duration, max(self.keys, key=lambda item: item.time).time)
        if len(self.tatums) > 0:
            self.duration = max(self.duration, max(self.tatums, key=lambda item: item.time).time)

        for voice in self.voices:
            voice.create_connections()

    def align(self, p_music, alignment: list):
        convert_time = TimeConverter(p_music, self, alignment)

        # Convert each note into a new note
        new_notes = [
            NOTE(
                note.pitch,
                convert_time(note.on),
                convert_time(note.on_val),
                convert_time(note.off_val),
                note.voice
            ) for note in self.notes
        ]

        # Convert each hierarchy
        new_hierarchies = [
            HIERARCHY(
                hierarchy.bpb,
                hierarchy.sbpb,
                hierarchy.tpsb,
                hierarchy.al,
                convert_time(hierarchy.time),
            ) for hierarchy in self.hierarchies
        ]

        # Convert each tatum
        new_tatums = [
            TATUM(
                convert_time(tatum.time),
            ) for tatum in self.tatums
        ]

        new_keys = [
            KEY(
                key.tonic,
                key.is_major,
                convert_time(key.time),
            ) for key in self.keys
        ]

        return Music(new_tatums, new_keys, new_notes, new_hierarchies)
