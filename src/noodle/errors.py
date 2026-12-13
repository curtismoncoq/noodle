class NoodleError(Exception):
    """A user-facing error: the CLI prints the message and exits non-zero."""


class BrowserNotFound(NoodleError):
    """No Chromium browser could be launched; `capture.install_browser()` fetches one."""


class NoodleWarning(UserWarning):
    """A recoverable problem worth telling the user about (e.g. a failed merge)."""
