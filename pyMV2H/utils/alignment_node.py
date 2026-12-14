
class AlignmentNode:
    """
    The last step of a set of alignments which share it: `value` after any of the alignments
    of the nodes in `prev_list`.
    """

    def __init__(self, prev_list, value):
        self.prev_list = prev_list
        self.value = value
        # The number of alignments which end with this node
        self.count = max(sum(prev.count for prev in prev_list or ()), 1)

    def get_alignment(self, index: int) -> list:
        """
        Get one of the `count` alignments which end with this node.
        """
        if not 0 <= index < self.count:
            raise IndexError(f'alignment {index} of {self.count}')

        values = list()
        node = self
        while True:
            values.append(node.value)
            if not node.prev_list:
                break
            # Find the previous node which holds this index
            for previous in node.prev_list:
                if index < previous.count:
                    node = previous
                    break
                index -= previous.count

        values.reverse()
        return values
