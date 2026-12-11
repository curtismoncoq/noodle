from pathlib import Path

import pytest

from noodle import NoodleError
from noodle.config import resolve

URL = "https://www.example.com/fonts"


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A fake HOME so tests never read the real ~/.config."""
    monkeypatch.setenv("HOME", str(tmp_path))
    return tmp_path


def write_config(home: Path, text: str) -> None:
    path = home / ".config" / "noodle" / "config.toml"
    path.parent.mkdir(parents=True)
    path.write_text(text)


def test_missing_config_defaults_to_downloads_and_desktop(home):
    settings = resolve(URL)

    assert settings.dest == home / "Downloads" / "www.example.com"
    assert settings.format == "desktop"


def test_config_out_dir_is_used_with_tilde_expanded(home):
    write_config(home, 'out_dir = "~/Fonts"\n')

    assert resolve(URL).dest == home / "Fonts" / "www.example.com"


def test_out_flag_wins_over_config_out_dir(home, tmp_path):
    write_config(home, 'out_dir = "~/Fonts"\n')

    assert resolve(URL, out="~/Elsewhere").dest == home / "Elsewhere" / "www.example.com"


def test_config_format_web_is_the_default_format(home):
    write_config(home, 'format = "web"\n')

    assert resolve(URL).format == "web"


@pytest.mark.parametrize(
    "text, message",
    [
        ('out_dir = "~/Fonts', "config.toml"),
        ('format = "pdf"\n', "format"),
        ("format = 1\n", "format"),
        ("out_dir = 3\n", "out_dir"),
        ('out_dir = ""\n', "out_dir"),
        ('outdir = "~/Fonts"\n', "outdir"),
    ],
)
def test_invalid_config_raises_a_one_line_error(home, text, message):
    write_config(home, text)

    with pytest.raises(NoodleError) as excinfo:
        resolve(URL)

    assert message in str(excinfo.value)
    assert "\n" not in str(excinfo.value)


def test_config_with_invalid_utf8_raises_a_one_line_error(home):
    path = home / ".config" / "noodle" / "config.toml"
    path.parent.mkdir(parents=True)
    path.write_bytes(b'out_dir = "~/Fonts\xff"\n')

    with pytest.raises(NoodleError) as excinfo:
        resolve(URL)

    assert "config.toml" in str(excinfo.value)
    assert "\n" not in str(excinfo.value)
