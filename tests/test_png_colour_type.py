#!/usr/bin/env python3
"""Lossless colour-type reduction (plan 7.8, 2.3.0): PNG optimisation maps
an image to a smaller, pixel-identical colour type when one exists — opaque
RGBA -> RGB, grey -> L, at most 256 distinct colours -> exact P — and keeps
it only when the result is smaller (the usual gate).

Every reduction is pixel-exact (verified by a round trip inside
reduce_colour_type); these tests pin the observable behaviour through both
the CLI and the in-memory API. Images are generated with Pillow under
tmp_path; the CLI runs through run_cli from tests.helpers.
"""
import random
from io import BytesIO

from PIL import Image

from helpers import run_cli
from optimize_images.api import optimize_image_data


def _noise_rgba(size=(140, 140), seed=1, alpha=255):
    """Noisy RGBA image: >256 distinct colours, non-grey."""
    rng = random.Random(seed)
    data = bytearray()
    for _ in range(size[0] * size[1]):
        data += bytes((rng.randint(0, 255), rng.randint(0, 255),
                       rng.randint(0, 255), alpha))
    return Image.frombytes("RGBA", size, bytes(data))


def _grey_rgb(size=(140, 140), seed=2):
    rng = random.Random(seed)
    data = bytearray()
    for _ in range(size[0] * size[1]):
        v = rng.randint(0, 255)
        data += bytes((v, v, v))
    return Image.frombytes("RGB", size, bytes(data))


def _few_colours_rgb(size=(80, 80)):
    img = Image.new("RGB", size)
    for y in range(size[1]):
        for x in range(size[0]):
            img.putpixel((x, y), (255, 0, 0) if x < size[0] // 2 else (0, 0, 255))
    return img


def _png(img):
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _pixels(img):
    return img.convert("RGBA").tobytes()


def test_opaque_rgba_becomes_rgb(tmp_path):
    src = tmp_path / "d"
    src.mkdir()
    img = _noise_rgba(alpha=255)
    img.save(src / "photo.png")
    before = (src / "photo.png").stat().st_size
    proc = run_cli(str(src))
    assert proc.returncode == 0, proc.stderr
    with Image.open(src / "photo.png") as out:
        assert out.mode == "RGB"
        assert _pixels(out) == _pixels(img)
    assert (src / "photo.png").stat().st_size < before


def test_transparent_rgba_keeps_mode(tmp_path):
    # Semi-transparent pixels: dropping the alpha channel would not be
    # pixel-exact, so the mode must stay RGBA.
    src = tmp_path / "d"
    src.mkdir()
    img = _noise_rgba(seed=3, alpha=128)
    img.save(src / "soft.png")
    proc = run_cli(str(src))
    assert proc.returncode == 0, proc.stderr
    with Image.open(src / "soft.png") as out:
        assert out.mode == "RGBA"
        assert _pixels(out) == _pixels(img)


def test_grey_becomes_l(tmp_path):
    src = tmp_path / "d"
    src.mkdir()
    img = _grey_rgb()
    img.save(src / "grey.png")
    before = (src / "grey.png").stat().st_size
    proc = run_cli(str(src))
    assert proc.returncode == 0, proc.stderr
    with Image.open(src / "grey.png") as out:
        assert out.mode == "L"
        assert _pixels(out) == _pixels(img)
    assert (src / "grey.png").stat().st_size < before


def test_few_colours_become_p():
    img = _few_colours_rgb()
    out, result = optimize_image_data(_png(img), name="tri.png")
    assert result.result_mode == "P"
    assert result.final_colors == 2
    assert result.was_optimized
    with Image.open(BytesIO(out)) as p:
        assert _pixels(p) == _pixels(img)


def test_noisy_rgb_mode_unchanged():
    # >256 colours and non-grey: no exact reduction applies, the mode stays.
    img = _noise_rgba(seed=5, alpha=255).convert("RGB")
    out, result = optimize_image_data(_png(img), name="noisy.png")
    assert result.result_mode == "RGB"
    with Image.open(BytesIO(out)) as o:
        assert _pixels(o) == _pixels(img)


def test_inmemory_opaque_rgba_becomes_rgb():
    # The in-memory API shares transform_png: same reduction, bytes out.
    img = _noise_rgba(seed=6, alpha=255)
    out, result = optimize_image_data(_png(img), name="op.png")
    assert result.result_mode == "RGB"
    assert result.was_optimized
    with Image.open(BytesIO(out)) as o:
        assert _pixels(o) == _pixels(img)


def test_fast_mode_still_reduces(tmp_path):
    # The reduction is unconditional: -fm skips the palette rebuild (and the
    # JPEG quality search) but still reduces the colour type.
    src = tmp_path / "d"
    src.mkdir()
    img = _noise_rgba(seed=8, alpha=255)
    img.save(src / "fm.png")
    proc = run_cli(str(src), "-fm")
    assert proc.returncode == 0, proc.stderr
    with Image.open(src / "fm.png") as out:
        assert out.mode == "RGB"


def test_palette_source_stays_p(tmp_path):
    # P sources are already minimal: no further reduction, pixels preserved.
    src = tmp_path / "d"
    src.mkdir()
    img = Image.new("P", (40, 40))
    img.putpalette([(i * 7) % 256 for i in range(768)])
    img.frombytes(bytes((x + y) % 4 for y in range(40) for x in range(40)))
    img.save(src / "pal.png")
    proc = run_cli(str(src))
    assert proc.returncode == 0, proc.stderr
    with Image.open(src / "pal.png") as out:
        assert out.mode == "P"
        assert _pixels(out) == _pixels(img)
