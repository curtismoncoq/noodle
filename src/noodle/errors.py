class NoodleError(Exception):
    """A user-facing error: the CLI prints the message and exits non-zero."""


class NoodleWarning(UserWarning):
    """A recoverable problem worth telling the user about (e.g. a failed merge)."""
