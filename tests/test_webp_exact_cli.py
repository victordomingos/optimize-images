#!/usr/bin/env python3
"""CLI flag tests for the -we/--webp-exact option."""
from PIL import Image

from helpers import run_cli


def _hidden_rgb_png(path):
    """Left half fully transparent but hiding red RGB values; right half an
    opaque blue window."""
    img = Image.new('RGBA', (64, 64))
    px = img.load()
    for y in range(64):
        for x in range(64):
            px[x, y] = (255, 0, 0, 0) if x < 32 else (0, 0, 255, 255)
    img.save(path, 'PNG')
    return path


def test_cli_webp_exact_flag(tmp_path):
    _hidden_rgb_png(tmp_path / 'hidden.png')
    result = run_cli(str(tmp_path), '-ca', '-cf', 'webp', '-wl', '-we',
                     '-nc', '--quiet')
    assert result.returncode == 0, result.stderr
    with Image.open(tmp_path / 'hidden.webp') as img:
        assert img.getpixel((0, 0))[:3] == (255, 0, 0)


if __name__ == "__main__":
    import sys

    import pytest

    sys.exit(pytest.main(["-v", "--color=yes", __file__]))