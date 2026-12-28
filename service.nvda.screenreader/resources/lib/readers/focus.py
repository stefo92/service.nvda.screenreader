"""What a reader reports about the focused element."""


class Focus:
    """label: name of the element. role: already translated ('button'), or ''.
    value: the part that can change while focus stays put ('checked', '50%').
    description: extra text spoken after everything else.
    position: 'n of m' or ''. key: identity; a different key means that focus moved,
    the same key with another value means that only the value is to be spoken."""
    __slots__ = ('label', 'role', 'value', 'description', 'position', 'key')

    def __init__(self, label='', role='', value='', description='', position='', key=None):
        self.label, self.role, self.value = label, role, value
        self.description, self.position = description, position
        self.key = key if key is not None else (label, position)

    def texts(self):
        return [t for t in (self.label, self.role, self.value, self.description, self.position) if t]
