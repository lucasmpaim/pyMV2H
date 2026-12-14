from operator import attrgetter

from pyMV2H.utils.music import Music


def _one_per_time(items: list) -> list:
    """
    Keep one item for each time, ordered by time.
    When several items share a time the last one wins, like in the original MV2H.
    """
    return sorted({item.time: item for item in items}.values(), key=attrgetter('time'))


def remove_duplicates_keys(music: Music):
    """
    Remove duplicate keys based on time and sort them
    :param music: Music to remove the duplicate keys
    """
    music.__keys__ = _one_per_time(music.__keys__)


def remove_duplicates_tatums(music: Music):
    """
    Remove duplicate tatums based on time and sort them
    :param music: Music to remove the duplicate tatums
    """
    music.__tatums__ = _one_per_time(music.__tatums__)


def remove_duplicates_hierarchy(music: Music):
    """
    Remove duplicate hierarchies based on time and sort them
    :param music: Music to remove the duplicate hierarchies
    """
    music.__hierarchy__ = _one_per_time(music.__hierarchy__)
