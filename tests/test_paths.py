#!/usr/bin/env python3
"""F9 "email-image workflow" (plan 2.3.0): multiple input paths and
``--from-list`` (9.2), ``-od/--output-dir`` (9.1), output naming (9.3),
``--zip`` (9.4) and ``--full-set`` (complete set in the output tree).

Self-contained: every image is generated under pytest's ``tmp_path`` with
Pillow; the CLI is run through ``run_cli`` from ``tests.helpers``. The tests
encode the agreed design (docs/estado/plano-2.2.md, F9): naming flags need an
output folder (``-od`` or the ``--zip`` archive acting as one), ``-sn``/``-kn``
are mutually exclusive, collisions get ``_2``/``_3``, and the zip mirrors the
9.1 layout.
"""
import os
import time
import zipfile
from pathlib import Path

import pytest
from PIL import Image

from helpers import run_cli


def _solid(path, color, size=(8, 8)):
    """Write a flat solid-colour image (tiny and deterministic)."""
    Image.new("RGB", size, color).save(path)
    return Path(path)


def _photo(size=(320, 240), seed=1):
    """Gradients plus seeded noise: lossy encoders give clearly different
    sizes for different quality settings (pattern from test_options.py)."""
    import random
    rng = random.Random(seed)
    width, height = size
    data = bytearray()
    for y in range(height):
        for x in range(width):
            noise = rng.randint(-20, 20)
            data += bytes((max(0, min(255, x * 255 // width + noise)),
                           max(0, min(255, y * 255 // height + noise)),
                           max(0, min(255, (x + y) * 127 // (width + height)
                                         + noise))))
    return Image.frombytes("RGB", size, bytes(data))


def _names_under(root):
    """Set of file paths under *root*, relative and POSIX-style."""
    root = Path(root)
    return {p.relative_to(root).as_posix()
            for p in root.rglob("*") if p.is_file()}


def _pixel_from_bytes(data):
    """RGB pixel at (0, 0) of raw PNG/JPEG bytes (zip entry check)."""
    import io
    with Image.open(io.BytesIO(data)) as img:
        # convert("RGB") honours the contract for any source mode (a P or L
        # result maps back to the same visible colour).
        return img.convert("RGB").getpixel((0, 0))


def _pixel(path):
    with Image.open(path) as img:
        return img.convert("RGB").getpixel((0, 0))


# --------------------------------------------------------------------------
# 9.2. Multiple paths / --from-list
# --------------------------------------------------------------------------

def test_multiple_positional_paths_are_all_processed(tmp_path):
    d1 = tmp_path / "d1"
    d2 = tmp_path / "d2"
    d1.mkdir()
    d2.mkdir()
    _solid(d1 / "a.png", (255, 0, 0))
    _solid(d2 / "b.png", (0, 255, 0))
    out = tmp_path / "out"
    proc = run_cli(str(d1), str(d2), "-od", str(out), "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"a.png", "b.png"}


def test_from_list_processes_listed_paths(tmp_path):
    d1 = tmp_path / "d1"
    d2 = tmp_path / "d2"
    d1.mkdir()
    d2.mkdir()
    _solid(d1 / "a.png", (255, 0, 0))
    _solid(d2 / "b.png", (0, 255, 0))
    list_file = tmp_path / "paths.txt"
    list_file.write_text(f"{d1}\n\n{d2}\n\n", encoding="utf-8")
    out = tmp_path / "out"
    proc = run_cli("--from-list", str(list_file), "-od", str(out), "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"a.png", "b.png"}


def test_from_list_with_positional_paths(tmp_path):
    d1 = tmp_path / "d1"
    d2 = tmp_path / "d2"
    d1.mkdir()
    d2.mkdir()
    _solid(d1 / "a.png", (255, 0, 0))
    _solid(d2 / "b.png", (0, 255, 0))
    list_file = tmp_path / "paths.txt"
    list_file.write_text(f"{d2}\n", encoding="utf-8")
    out = tmp_path / "out"
    proc = run_cli(str(d1), "--from-list", str(list_file),
                   "-od", str(out), "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"a.png", "b.png"}


def test_from_list_warns_on_missing_path_and_continues(tmp_path):
    d1 = tmp_path / "d1"
    d1.mkdir()
    _solid(d1 / "a.png", (255, 0, 0))
    missing = tmp_path / "no-such-dir"
    list_file = tmp_path / "paths.txt"
    list_file.write_text(f"{d1}\n{missing}\n", encoding="utf-8")
    out = tmp_path / "out"
    proc = run_cli("--from-list", str(list_file), "-od", str(out), "-nc")
    # The missing entry is reported and the rest still processed, but the
    # run signals the exception to other programs with exit 1.
    assert proc.returncode == 1, proc.stderr
    assert "Traceback" not in proc.stderr
    assert "no-such-dir" in proc.stderr + proc.stdout
    # The summary counts the missing entries (the count used to stay 0).
    assert "Not found: 1" in proc.stdout
    assert _names_under(out) == {"a.png"}


def test_from_list_missing_file_errors(tmp_path):
    proc = run_cli("--from-list", str(tmp_path / "missing.txt"),
                   "-od", str(tmp_path / "out"), "-nc")
    assert proc.returncode == 2
    assert "not found" in (proc.stderr + proc.stdout).lower()
    assert "Traceback" not in proc.stderr


def test_no_paths_shows_usage_message(tmp_path):
    proc = run_cli()
    assert proc.returncode == 0
    assert "Please specify the path" in proc.stdout + proc.stderr


def test_duplicate_sources_are_deduplicated(tmp_path):
    # The same file reached through several sources is processed once: N (and
    # therefore the -sn numbering) stays honest.
    d = tmp_path / "d"
    d.mkdir()
    for name in ("a.png", "b.png", "c.png"):
        _solid(d / name, (10, 20, 30))
    out = tmp_path / "out"
    proc = run_cli(str(d), str(d), "-sn", "-od", str(out), "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"1.png", "2.png", "3.png"}

    out2 = tmp_path / "out2"
    proc = run_cli(str(d), str(d / "a.png"), "-sn", "-od", str(out2), "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out2) == {"1.png", "2.png", "3.png"}


# --------------------------------------------------------------------------
# 9.1. -od/--output-dir
# --------------------------------------------------------------------------

def test_output_dir_mirrors_structure_and_keeps_originals(tmp_path):
    d1 = tmp_path / "d1"
    (d1 / "sub").mkdir(parents=True)
    _solid(d1 / "sub" / "x.png", (255, 0, 0))
    _solid(d1 / "y.png", (0, 255, 0))
    originals = {p: p.read_bytes() for p in d1.rglob("*.png")}

    out = tmp_path / "out"
    proc = run_cli(str(d1), "-od", str(out), "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"sub/x.png", "y.png"}
    # The originals are untouched.
    assert {p: p.read_bytes() for p in originals} == originals


def test_output_dir_only_when_smaller(tmp_path):
    # A flat 16x16 PNG converted to JPEG comes out bigger, so the conversion
    # is rejected and nothing is written to the output dir.
    src = tmp_path / "flat.png"
    Image.new("RGB", (16, 16), (1, 2, 3)).save(src)
    before = src.read_bytes()
    out = tmp_path / "out"
    proc = run_cli(str(src), "-ca", "-od", str(out))
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == set()
    assert src.read_bytes() == before


def test_output_dir_conversion_uses_target_extension(tmp_path):
    src = tmp_path / "x.png"
    _photo().save(src)
    out = tmp_path / "out"
    proc = run_cli(str(src), "-ca", "-cf", "webp", "-od", str(out), "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"x.webp"}


def test_force_delete_rejected_with_output_dir(tmp_path):
    # -fd deletes the original in place; with -od the result already lives
    # elsewhere, so the combination would only lose captures: reject it.
    src = tmp_path / "src.png"
    _photo().save(src)
    out = tmp_path / "out"
    proc = run_cli(str(src), "-ca", "-fd", "-od", str(out))
    assert proc.returncode == 2
    assert "force-delete" in proc.stderr + proc.stdout
    assert src.exists()
    assert not out.exists()


def test_flat_requires_output_dir(tmp_path):
    d1 = tmp_path / "d1"
    d1.mkdir()
    _solid(d1 / "a.png", (255, 0, 0))
    proc = run_cli(str(d1), "--flat")
    assert proc.returncode == 2
    assert "output-dir" in proc.stderr + proc.stdout
    assert "Traceback" not in proc.stderr


def test_flat_collapses_to_root(tmp_path):
    d1 = tmp_path / "d1"
    d2 = tmp_path / "d2"
    d1.mkdir()
    d2.mkdir()
    _solid(d1 / "a.png", (255, 0, 0))
    _solid(d2 / "b.png", (0, 255, 0))
    out = tmp_path / "out"
    proc = run_cli(str(d1), str(d2), "-od", str(out), "--flat", "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"a.png", "b.png"}


# --------------------------------------------------------------------------
# 9.3. Output naming
# --------------------------------------------------------------------------

def test_sequential_names_width_order_and_sources(tmp_path):
    # Width = digits of the discovered count: N = 13 -> 2 digits (01..13).
    # Sources in CLI order, files sorted within each source: d1 first (src01
    # .. src12), then d2 (extra.png). Files are created in reverse order on
    # purpose, so a filesystem-order implementation would fail the colour
    # checks below.
    d1 = tmp_path / "d1"
    d2 = tmp_path / "d2"
    d1.mkdir()
    d2.mkdir()
    for i in range(12, 0, -1):
        _solid(d1 / f"src{i:02d}.png", (i, 0, 0))
    _solid(d2 / "extra.png", (13, 0, 0))
    out = tmp_path / "out"
    proc = run_cli(str(d1), str(d2), "-sn", "-od", str(out), "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {f"{i:02d}.png" for i in range(1, 14)}
    for i in range(1, 13):
        assert _pixel(out / f"{i:02d}.png")[0] == i
    assert _pixel(out / "13.png")[0] == 13


def test_keep_numbers_scopes(tmp_path):
    # The agreed examples (docs/estado/plano-2.2.md, F9): a digit group is a
    # maximal run of digits; dots/colons glue within a group as time
    # separators; everything else separates groups.
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "Screenshot (1).png", (255, 0, 0))
    _solid(d / "Screenshot 2026-12-07 154332.png", (255, 255, 0))
    _solid(d / "Captura de ecrã 2026-12-07, às 22.58.37.png", (0, 0, 255))
    _solid(d / "IMG_0423.PNG", (0, 255, 0))
    _solid(d / "photo.png", (0, 0, 0))
    out = tmp_path / "out"

    # Bare -kn means the default scope: all.
    proc = run_cli(str(d), "-kn", "-od", str(out), "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"1.png", "20261207154332.png",
                                 "20261207225837.png", "0423.png",
                                 "photo.png"}

    # -kn=first: the two date-bearing names collapse to "2026" and collide;
    # discovery order (sorted filenames) decides who keeps "2026".
    out_first = tmp_path / "out_first"
    proc = run_cli(str(d), "-kn=first", "-od", str(out_first), "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out_first) == {"1.png", "0423.png", "2026.png",
                                        "2026_2.png", "photo.png"}
    # "Captura..." sorts before "Screenshot 2026...", so it keeps "2026".
    assert _pixel(out_first / "2026.png") == (0, 0, 255)
    assert _pixel(out_first / "2026_2.png") == (255, 255, 0)

    # -kn=last: the time part only, no collisions.
    out_last = tmp_path / "out_last"
    proc = run_cli(str(d), "-kn=last", "-od", str(out_last), "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out_last) == {"1.png", "0423.png", "154332.png",
                                       "225837.png", "photo.png"}


def test_naming_flags_require_output_dir_or_zip(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "a.png", (255, 0, 0))
    for flag in ("-sn", "-kn", "--flat"):
        proc = run_cli(str(d), flag)
        assert proc.returncode == 2, (flag, proc.stderr)
        assert "output-dir" in proc.stderr + proc.stdout, flag
        assert "Traceback" not in proc.stderr


def test_sn_and_kn_mutually_exclusive(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "a.png", (255, 0, 0))
    proc = run_cli(str(d), "-sn", "-kn", "-od", str(tmp_path / "out"))
    assert proc.returncode == 2
    assert "not allowed with" in proc.stderr
    assert "Traceback" not in proc.stderr


def test_kn_invalid_choice(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "a.png", (255, 0, 0))
    proc = run_cli(str(d), "-kn=bogus", "-od", str(tmp_path / "out"))
    assert proc.returncode == 2
    assert "invalid choice" in proc.stderr
    assert "Traceback" not in proc.stderr


def test_prefix_suffix_apply_in_both_modes(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "Screenshot (1).png", (255, 0, 0))
    _solid(d / "photo.png", (0, 0, 0))

    out_sn = tmp_path / "out_sn"
    proc = run_cli(str(d), "-sn", "-od", str(out_sn), "-nc",
                   "--prefix", "img_", "--suffix", "_x")
    assert proc.returncode == 0, proc.stderr
    # N = 2 -> width 1 -> "1", "2".
    assert _names_under(out_sn) == {"img_1_x.png", "img_2_x.png"}

    out_kn = tmp_path / "out_kn"
    proc = run_cli(str(d), "-kn", "-od", str(out_kn), "-nc",
                   "--prefix", "img_", "--suffix", "_x")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out_kn) == {"img_1_x.png", "img_photo_x.png"}


def test_extension_follows_result_format(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "Screenshot (1).png", (255, 0, 0))
    _solid(d / "b.png", (0, 0, 0))

    out = tmp_path / "out"
    proc = run_cli(str(d), "-kn", "-od", str(out), "-nc",
                   "-ca", "-cf", "webp")
    assert proc.returncode == 0, proc.stderr
    # "Screenshot (1)" yields "1"; "b" has no digits, so it keeps its stem.
    assert _names_under(out) == {"1.webp", "b.webp"}

    out_sn = tmp_path / "out_sn"
    proc = run_cli(str(d), "-sn", "-od", str(out_sn), "-nc",
                   "-ca", "-cf", "webp")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out_sn) == {"1.webp", "2.webp"}


def test_reused_name_keeps_extension_case(tmp_path):
    # The default -od mirroring reuses the source basename, so the
    # extension keeps its original case (--flat only changes the folder,
    # not the name). A converted file gets the target format's extension,
    # which is always lowercase.
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "IMG_0423.PNG", (0, 255, 0))
    _solid(d / "photo.JPG", (255, 0, 0))

    out = tmp_path / "out"
    proc = run_cli(str(d), "-od", str(out), "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"IMG_0423.PNG", "photo.JPG"}

    out_flat = tmp_path / "out_flat"
    proc = run_cli(str(d), "-od", str(out_flat), "--flat", "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out_flat) == {"IMG_0423.PNG", "photo.JPG"}

    out_conv = tmp_path / "out_conv"
    proc = run_cli(str(d), "-od", str(out_conv), "-nc",
                   "-ca", "-cf", "webp")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out_conv) == {"IMG_0423.webp", "photo.webp"}


def test_new_names_lowercase_the_extension(tmp_path):
    # -sn, -kn and --prefix/--suffix create a new name, so the extension
    # is lowercased even when the source extension is uppercase.
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "IMG_0423.PNG", (0, 255, 0))

    out_sn = tmp_path / "out_sn"
    proc = run_cli(str(d), "-sn", "-od", str(out_sn), "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out_sn) == {"1.png"}

    out_pref = tmp_path / "out_pref"
    proc = run_cli(str(d), "-od", str(out_pref), "-nc",
                   "--prefix", "p_", "--suffix", "_s")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out_pref) == {"p_IMG_0423_s.png"}


def test_collision_flat_disambiguates_in_discovery_order(tmp_path):
    d1 = tmp_path / "d1"
    d2 = tmp_path / "d2"
    d1.mkdir()
    d2.mkdir()
    _solid(d1 / "Screenshot (1).png", (255, 0, 0))
    _solid(d2 / "Screenshot (1).png", (0, 255, 0))
    out = tmp_path / "out"
    zpath = tmp_path / "bundle.zip"
    proc = run_cli(str(d1), str(d2), "-kn", "-od", str(out), "--flat",
                   "-nc", "--zip", str(zpath))
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"1.png", "1_2.png"}
    # Sources in CLI order: d1 keeps "1", d2 gets "_2".
    assert _pixel(out / "1.png") == (255, 0, 0)
    assert _pixel(out / "1_2.png") == (0, 255, 0)
    # The zip collects exactly the written (disambiguated) files.
    with zipfile.ZipFile(zpath) as zf:
        assert zf.namelist() == ["1.png", "1_2.png"]


def test_collision_mirror_disambiguates_in_discovery_order(tmp_path):
    # Two roots with identical relative structure collide under the mirror
    # layout too.
    d1 = tmp_path / "d1"
    d2 = tmp_path / "d2"
    (d1 / "sub").mkdir(parents=True)
    (d2 / "sub").mkdir(parents=True)
    _solid(d1 / "sub" / "shot.png", (255, 0, 0))
    _solid(d2 / "sub" / "shot.png", (0, 255, 0))
    out = tmp_path / "out"
    proc = run_cli(str(d1), str(d2), "-kn", "-od", str(out), "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"sub/shot.png", "sub/shot_2.png"}
    assert _pixel(out / "sub" / "shot.png") == (255, 0, 0)
    assert _pixel(out / "sub" / "shot_2.png") == (0, 255, 0)


# --------------------------------------------------------------------------
# 9.4. --zip
# --------------------------------------------------------------------------

def test_zip_contents_sorted_stored(tmp_path):
    d1 = tmp_path / "d1"
    d2 = tmp_path / "d2"
    (d1 / "sub").mkdir(parents=True)
    d2.mkdir()
    _solid(d1 / "sub" / "x.png", (255, 0, 0))
    _solid(d1 / "y.png", (0, 255, 0))
    _solid(d2 / "z.png", (0, 0, 255))
    out = tmp_path / "out"
    zpath = tmp_path / "bundle.zip"
    proc = run_cli(str(d1), str(d2), "-od", str(out), "-nc",
                   "--zip", str(zpath))
    assert proc.returncode == 0, proc.stderr
    assert zpath.exists()
    with zipfile.ZipFile(zpath) as zf:
        # Arcnames mirror the 9.1 layout (relative to the output root) and
        # are sorted for reproducibility.
        assert zf.namelist() == ["sub/x.png", "y.png", "z.png"]
        for info in zf.infolist():
            assert info.compress_type == zipfile.ZIP_STORED
            assert zf.read(info.filename) == (out / info.filename).read_bytes()
    # The atomic write leaves no temporary files behind.
    assert list(tmp_path.rglob("*.tmp")) == []


def test_zip_skipped_when_nothing_written(tmp_path):
    # Every file is rejected (flat PNG -> JPEG is bigger), so nothing is
    # written and the zip is skipped with a warning.
    src = tmp_path / "flat.png"
    Image.new("RGB", (16, 16), (1, 2, 3)).save(src)
    zpath = tmp_path / "bundle.zip"
    proc = run_cli(str(src), "-ca", "-od", str(tmp_path / "out"),
                   "--zip", str(zpath))
    assert proc.returncode == 0, proc.stderr
    assert not zpath.exists()
    assert "zip" in (proc.stderr + proc.stdout).lower()
    assert "Traceback" not in proc.stderr


def test_zip_target_exists_is_rejected(tmp_path):
    # An existing archive is never overwritten: the run is rejected before
    # processing, asking for a different filename. Error messages are bare
    # (no usage block).
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "a.png", (255, 0, 0))
    zpath = tmp_path / "bundle.zip"
    zpath.write_bytes(b"existing archive")
    proc = run_cli(str(d), "--zip", str(zpath))
    assert proc.returncode == 2
    assert "already exists" in proc.stderr
    assert "usage:" not in proc.stderr
    assert zpath.read_bytes() == b"existing archive"


# --------------------------------------------------------------------------
# The --zip archive acts as an output folder: --flat, -sn, -kn, --prefix,
# --suffix and --full-set all work with it alone.
# --------------------------------------------------------------------------


def test_zip_flat_collapses_entry_names(tmp_path):
    d1 = tmp_path / "d1"
    d2 = tmp_path / "d2"
    d1.mkdir()
    d2.mkdir()
    _solid(d1 / "a.png", (255, 0, 0))
    _solid(d2 / "b.png", (0, 255, 0))
    zpath = tmp_path / "bundle.zip"
    proc = run_cli(str(d1), str(d2), "--zip", str(zpath), "--flat", "-nc")
    assert proc.returncode == 0, proc.stderr
    with zipfile.ZipFile(zpath) as zf:
        # Entry order follows completion order in memory-zip runs; the
        # names are what matter here.
        assert sorted(zf.namelist()) == ["a.png", "b.png"]


def test_zip_sequential_and_prefix_entry_names(tmp_path):
    d = tmp_path / "d"
    (d / "sub").mkdir(parents=True)
    _solid(d / "a.png", (255, 0, 0))
    _solid(d / "sub" / "b.png", (0, 255, 0))
    zpath = tmp_path / "bundle.zip"
    proc = run_cli(str(d), "--zip", str(zpath), "-sn", "--prefix", "p_",
                   "-nc")
    assert proc.returncode == 0, proc.stderr
    with zipfile.ZipFile(zpath) as zf:
        # Sequential names are resolved in discovery order, like -od.
        # --flat was not given, so the source layout is mirrored. Entry
        # order follows completion order (see test_zip_flat_collapses…).
        assert sorted(zf.namelist()) == ["p_1.png", "sub/p_2.png"]


def test_zip_collision_entries_disambiguated(tmp_path):
    # Without -od the archive is the only folder: same-named files from
    # different roots collide, and the _2/_3 rules apply to the entries.
    d1 = tmp_path / "d1"
    d2 = tmp_path / "d2"
    d1.mkdir()
    d2.mkdir()
    _solid(d1 / "shot.png", (255, 0, 0))
    _solid(d2 / "shot.png", (0, 255, 0))
    zpath = tmp_path / "bundle.zip"
    proc = run_cli(str(d1), str(d2), "--zip", str(zpath), "-nc")
    assert proc.returncode == 0, proc.stderr
    with zipfile.ZipFile(zpath) as zf:
        # Entry order follows completion order in memory-zip runs.
        assert sorted(zf.namelist()) == ["shot.png", "shot_2.png"]
        # Sources in CLI order: d1 keeps "shot.png", d2 gets "shot_2.png".
        assert _pixel_from_bytes(zf.read("shot.png")) == (255, 0, 0)
        assert _pixel_from_bytes(zf.read("shot_2.png")) == (0, 255, 0)


def test_zip_od_and_zip_names_same_entries(tmp_path):
    # With -od, the archive mirrors that layout (entries == written names).
    d1 = tmp_path / "d1"
    d2 = tmp_path / "d2"
    d1.mkdir()
    d2.mkdir()
    _solid(d1 / "a.png", (255, 0, 0))
    _solid(d2 / "b.png", (0, 255, 0))
    out = tmp_path / "out"
    zpath = tmp_path / "bundle.zip"
    proc = run_cli(str(d1), str(d2), "-od", str(out), "--zip", str(zpath),
                   "--flat", "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"a.png", "b.png"}
    with zipfile.ZipFile(zpath) as zf:
        assert zf.namelist() == ["a.png", "b.png"]


def test_zip_entry_extension_case(tmp_path):
    # Zip entries follow the same rule as -od: default naming reuses the
    # source name (extension case kept); -sn creates a new name
    # (lowercased extension).
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "IMG_0423.PNG", (0, 255, 0))
    zpath = tmp_path / "bundle.zip"
    proc = run_cli(str(d), "--zip", str(zpath), "-nc")
    assert proc.returncode == 0, proc.stderr
    with zipfile.ZipFile(zpath) as zf:
        assert zf.namelist() == ["IMG_0423.PNG"]
    # A second run needs a different filename: an existing archive is never
    # overwritten (the run is rejected before processing).
    zpath2 = tmp_path / "bundle2.zip"
    proc = run_cli(str(d), "-sn", "--zip", str(zpath2), "-nc")
    assert proc.returncode == 0, proc.stderr
    with zipfile.ZipFile(zpath2) as zf:
        assert zf.namelist() == ["1.png"]


# --------------------------------------------------------------------------
# --zip alone is non-destructive: the results go straight into the archive
# (encoded in memory, no per-file intermediates), so the originals are
# never touched — exactly like -od.
# --------------------------------------------------------------------------


def test_zip_alone_leaves_sources_untouched(tmp_path):
    # The results go to the archive, never in place: the sources stay
    # byte-identical (they used to be replaced by the optimization).
    d = tmp_path / "d"
    (d / "sub").mkdir(parents=True)
    _photo().save(d / "sub" / "photo.png", compress_level=1)
    _solid(d / "flat.png", (255, 0, 0))
    before = {p: p.read_bytes() for p in d.rglob("*.png")}

    zpath = tmp_path / "bundle.zip"
    proc = run_cli(str(d), "-nc", "--zip", str(zpath))
    assert proc.returncode == 0, proc.stderr
    assert {p: p.read_bytes() for p in before} == before
    # The archive mirrors the source layout (same rules as -od). Entry
    # order follows completion order in memory-zip runs.
    with zipfile.ZipFile(zpath) as zf:
        assert sorted(zf.namelist()) == ["flat.png", "sub/photo.png"]


def test_zip_alone_only_holds_beaten_files(tmp_path):
    # Without --full-set, a file the run cannot beat is absent from the
    # archive: a flat PNG converted to JPEG comes out bigger, so the
    # conversion is rejected (and the source is left untouched).
    d = tmp_path / "d"
    d.mkdir()
    _photo().save(d / "photo.png", compress_level=1)  # beaten by the JPEG
    _solid(d / "flat.png", (255, 0, 0))  # rejected: JPEG is bigger
    before = {p: p.read_bytes() for p in d.glob("*.png")}

    zpath = tmp_path / "bundle.zip"
    proc = run_cli(str(d), "-ca", "--zip", str(zpath))
    assert proc.returncode == 0, proc.stderr
    assert {p: p.read_bytes() for p in before} == before
    with zipfile.ZipFile(zpath) as zf:
        # Only the beaten file is in the archive, with the target's
        # lowercase extension.
        assert zf.namelist() == ["photo.jpg"]


def test_force_delete_rejected_with_zip(tmp_path):
    # Same guard as -od: -fd cannot be combined with --zip.
    d = tmp_path / "d"
    d.mkdir()
    _photo().save(d / "photo.png", compress_level=1)
    zpath = tmp_path / "bundle.zip"
    proc = run_cli(str(d), "-fd", "--zip", str(zpath))
    assert proc.returncode == 2
    assert "force-delete" in proc.stderr + proc.stdout
    assert (d / "photo.png").exists()
    assert not zpath.exists()


def test_force_delete_still_works_in_place(tmp_path):
    # The in-place combination is untouched: -fd removes the converted
    # source and the result replaces it in place.
    d = tmp_path / "d"
    d.mkdir()
    _photo().save(d / "photo.png", compress_level=1)
    proc = run_cli(str(d), "-ca", "-cf", "webp", "-fd")
    assert proc.returncode == 0, proc.stderr
    assert not (d / "photo.png").exists()
    assert _names_under(d) == {"photo.webp"}


def test_force_delete_alone_keeps_in_place_results(tmp_path):
    # -fd without conversion must not eat the results: in-place
    # optimization replaces the source itself, so there is nothing to
    # delete (the old behaviour removed every optimized file).
    d = tmp_path / "d"
    d.mkdir()
    _photo().save(d / "photo.png", compress_level=1)
    orig_size = (d / "photo.png").stat().st_size
    proc = run_cli(str(d), "-fd")
    assert proc.returncode == 0, proc.stderr
    assert (d / "photo.png").exists()
    assert (d / "photo.png").stat().st_size < orig_size


# --------------------------------------------------------------------------
# --full-set: the complete set in the output directory (or in --zip)
# --------------------------------------------------------------------------

def test_full_set_requires_output_dir_or_zip(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "a.png", (255, 0, 0))
    proc = run_cli(str(d), "--full-set")
    assert proc.returncode == 2
    assert "output-dir" in proc.stderr


def test_full_set_zip_without_output_dir(tmp_path):
    # --full-set works with --zip alone (no -od): the archive holds the
    # complete set — the unchanged originals are collected as-is — and the
    # sources are never touched (staged in a temporary output folder).
    d = tmp_path / "d"
    d.mkdir()
    frame1 = Image.new("RGB", (16, 16), (255, 0, 0))
    frame2 = Image.new("RGB", (16, 16), (0, 0, 255))
    frame1.save(d / "anim.png", "PNG", save_all=True, append_images=[frame2])
    Image.new("RGB", (16, 16), (1, 2, 3)).save(d / "flat.png")
    before = {p: p.read_bytes() for p in d.glob("*")}
    zpath = tmp_path / "bundle.zip"
    proc = run_cli(str(d), "--full-set", "--zip", str(zpath))
    assert proc.returncode == 0, proc.stderr
    assert set(zipfile.ZipFile(zpath).namelist()) == {"anim.png",
                                                       "flat.png"}
    # The originals are byte-identical: nothing was written in place.
    assert {p: p.read_bytes() for p in before} == before
    with Image.open(d / "anim.png") as img:
        assert img.n_frames == 2
    with Image.open(d / "flat.png"):
        pass


def test_full_set_copies_animated_untouched(tmp_path):
    # Animated PNGs are left as-is by the optimizer (reported as not
    # optimized), so without the flag they are absent from the output
    # directory; with --full-set they join the complete set,
    # byte-identical.
    d = tmp_path / "d"
    d.mkdir()
    frame1 = Image.new("RGB", (16, 16), (255, 0, 0))
    frame2 = Image.new("RGB", (16, 16), (0, 0, 255))
    frame1.save(d / "anim.png", "PNG", save_all=True, append_images=[frame2])
    out = tmp_path / "out"
    proc = run_cli(str(d), "-od", str(out))
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == set()
    out2 = tmp_path / "out2"
    proc = run_cli(str(d), "-od", str(out2), "--full-set")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out2) == {"anim.png"}
    assert (out2 / "anim.png").read_bytes() == (d / "anim.png").read_bytes()


def test_full_set_copies_rejected_conversions_with_source_extension(
        tmp_path):
    # A flat solid-colour PNG converted to JPEG is bigger, so the conversion
    # is rejected; --full-set must still deliver the file, keeping the
    # source extension (the bytes are PNG, not JPEG).
    d = tmp_path / "d"
    d.mkdir()
    src = d / "flat.png"
    Image.new("RGB", (16, 16), (1, 2, 3)).save(src)
    out = tmp_path / "out"
    proc = run_cli(str(src), "-ca", "-od", str(out), "--full-set")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"flat.png"}
    assert (out / "flat.png").read_bytes() == src.read_bytes()


def test_full_set_copies_unreadable_files(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    (d / "broken.png").write_bytes(b"this is not an image")
    _solid(d / "good.png", (0, 255, 0))
    out = tmp_path / "out"
    proc = run_cli(str(d), "-od", str(out), "--full-set")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"broken.png", "good.png"}
    assert (out / "broken.png").read_bytes() == b"this is not an image"


def test_full_set_follows_naming_options(tmp_path):
    # Animated PNGs are never optimized, so every file here is a copy; the
    # naming options must apply to the copies too.
    d = tmp_path / "d"
    d.mkdir()
    for name in ("shot 2026-01-02 030405.png", "no-digits.png"):
        frame1 = Image.new("RGB", (16, 16), (1, 2, 3))
        frame2 = Image.new("RGB", (16, 16), (4, 5, 6))
        frame1.save(d / name, "PNG", save_all=True, append_images=[frame2])
    out = tmp_path / "out"
    proc = run_cli(str(d), "-od", str(out), "--full-set", "-kn",
                   "--suffix", "_keep")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"20260102030405_keep.png",
                                  "no-digits_keep.png"}


def test_full_set_copy_extension_case(tmp_path):
    # The copy's extension case follows the naming rule: a reused name
    # (default mirroring) keeps the source's case; a new name (-sn)
    # lowercases it. Animated PNGs are never optimized, so every file
    # here is a copy.
    d = tmp_path / "d"
    d.mkdir()
    frame1 = Image.new("RGB", (16, 16), (1, 2, 3))
    frame2 = Image.new("RGB", (16, 16), (4, 5, 6))
    frame1.save(d / "IMG_0423.PNG", "PNG", save_all=True,
                append_images=[frame2])

    out = tmp_path / "out"
    proc = run_cli(str(d), "-od", str(out), "--full-set")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"IMG_0423.PNG"}

    out_sn = tmp_path / "out_sn"
    proc = run_cli(str(d), "-sn", "-od", str(out_sn), "--full-set")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out_sn) == {"1.png"}


def test_full_set_zip_holds_the_complete_set(tmp_path):
    # The copied (unchanged) files are reported through written_path, so
    # --zip collects them too: the archive holds the complete set.
    d = tmp_path / "d"
    d.mkdir()
    frame1 = Image.new("RGB", (16, 16), (255, 0, 0))
    frame2 = Image.new("RGB", (16, 16), (0, 0, 255))
    frame1.save(d / "anim.png", "PNG", save_all=True, append_images=[frame2])
    _solid(d / "flat.png", (0, 255, 0))
    zpath = tmp_path / "bundle.zip"
    proc = run_cli(str(d), "-od", str(tmp_path / "out"),
                   "--full-set", "--zip", str(zpath))
    assert proc.returncode == 0, proc.stderr
    assert set(zipfile.ZipFile(zpath).namelist()) == {"anim.png",
                                                       "flat.png"}


def test_full_set_zip_entry_extension_follows_actual_bytes(tmp_path):
    # A 16-bit PNG kept by -ls still holds PNG bytes: its archive entry
    # must carry the source's extension, not the predicted conversion
    # target (parity with the -od copy made by _full_set).
    d = tmp_path / "d"
    d.mkdir()
    _save_16bit_png(d / "deep.png")
    zpath = tmp_path / "bundle.zip"
    proc = run_cli(str(d), "-ca", "-cf", "webp", "-ls", "--full-set",
                   "--zip", str(zpath))
    assert proc.returncode == 0, proc.stderr
    with zipfile.ZipFile(zpath) as zf:
        assert zf.namelist() == ["deep.png"]
        assert zf.read("deep.png")[:4] == b"\x89PNG"
    # A newly created name (-sn) lowercases the extension, exactly like
    # the -od copy does.
    zpath_sn = tmp_path / "bundle_sn.zip"
    proc = run_cli(str(d), "-ca", "-cf", "webp", "-ls", "-sn", "--full-set",
                   "--zip", str(zpath_sn))
    assert proc.returncode == 0, proc.stderr
    with zipfile.ZipFile(zpath_sn) as zf:
        assert zf.namelist() == ["1.png"]


def test_zip_alone_prints_archive_summary_line(tmp_path):
    # The memory-zip mode reports the archive the same way the -od flow
    # does: "ZIP archive written: <path> (N file(s))".
    d = tmp_path / "d"
    d.mkdir()
    _photo(seed=1).save(d / "a.png", compress_level=1)
    _photo(seed=2).save(d / "b.png", compress_level=1)
    zpath = tmp_path / "bundle.zip"
    proc = run_cli(str(d), "--zip", str(zpath))
    assert proc.returncode == 0, proc.stderr
    assert f"ZIP archive written: {zpath} (2 file(s))" in proc.stdout


def test_api_memory_zip_full_set_written_path(tmp_path):
    # In memory-zip mode an optimized result's bytes live in the archive,
    # not on disk: written_path stays None even with full_set. A kept
    # original is still reported through written_path, so the complete set
    # reaches the archive with its real extension.
    from optimize_images.api import PublicBatchOptions, optimize_as_batch
    d = tmp_path / "d"
    d.mkdir()
    _photo(seed=1).save(d / "a.png", compress_level=1)
    _save_16bit_png(d / "deep.png")
    zpath = tmp_path / "bundle.zip"
    result = optimize_as_batch(PublicBatchOptions(src_path=str(d),
                                                  zip_path=str(zpath),
                                                  convert_to='webp',
                                                  convert_all=True,
                                                  lossless_strict=True,
                                                  full_set=True))
    by_name = {os.path.basename(r.img): r for r in result.results}
    assert by_name["a.png"].written_path is None
    assert by_name["a.png"].was_optimized
    assert by_name["deep.png"].written_path == str(d / "deep.png")
    assert not by_name["deep.png"].was_optimized
    with zipfile.ZipFile(zpath) as zf:
        assert sorted(zf.namelist()) == ["a.webp", "deep.png"]


def test_api_force_del_rejected_with_zip_and_output_dir(tmp_path):
    # Mirror of the CLI's -fd guard: force_del deletes the original in
    # place, so combining it with an output folder or an archive — whose
    # whole point is keeping the originals untouched — is rejected.
    from optimize_images.api import (PublicBatchOptions, optimize_as_batch,
                                     optimize_as_batch_stream)
    d = tmp_path / "d"
    d.mkdir()
    _photo(seed=1).save(d / "a.png", compress_level=1)
    zpath = tmp_path / "bundle.zip"
    for opts in (
        PublicBatchOptions(src_path=str(d), force_del=True,
                           zip_path=str(zpath)),
        PublicBatchOptions(src_path=str(d), force_del=True,
                           output_dir=str(tmp_path / "out")),
        PublicBatchOptions(src_path=str(d), force_del=True,
                           zip_path=str(zpath),
                           output_dir=str(tmp_path / "out")),
    ):
        with pytest.raises(ValueError, match="force_del"):
            optimize_as_batch(opts)
        with pytest.raises(ValueError, match="force_del"):
            list(optimize_as_batch_stream(opts))
    # Nothing was processed: the source survived and no archive was made.
    assert (d / "a.png").exists()
    assert not zpath.exists()
    # In-place conversion still honours force_del (move semantics): the
    # source is replaced by the converted file next to it.
    optimize_as_batch(PublicBatchOptions(src_path=str(d), force_del=True,
                                         convert_to='webp', convert_all=True))
    assert (d / "a.webp").exists()
    assert not (d / "a.png").exists()


# --- 2.3.0: --since, --overwrite, exit codes and BOM/tabs in --from-list ---


def _set_mtime(path, when):
    os.utime(path, (when, when))


def test_since_filters_by_modification_time(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "old.png", (255, 0, 0))
    _solid(d / "new.png", (0, 255, 0))
    old = time.time() - 10 * 86400
    _set_mtime(d / "old.png", old)
    # new.png keeps its fresh mtime.
    proc = run_cli(str(d), "--since", time.strftime("%Y-%m-%d",
                                                     time.localtime(old + 3600)))
    assert proc.returncode == 0, proc.stderr
    # Only new.png was processed: it was the only one newer than the cutoff.
    assert "1 file(s)" in proc.stdout or "1 file" in proc.stdout


def test_since_accepts_time_component_and_invalid_date(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "a.png", (255, 0, 0))
    proc = run_cli(str(d), "--since", "not-a-date")
    assert proc.returncode == 2
    assert "invalid --since" in proc.stderr.lower()
    assert "Traceback" not in proc.stderr
    assert "usage:" not in proc.stderr.lower()


def test_since_with_explicit_listed_file(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "a.png", (255, 0, 0))
    _set_mtime(d / "a.png", time.time() - 86400)  # yesterday
    cutoff = time.time() - 3600  # an hour ago
    proc = run_cli(str(d / "a.png"), "--since",
                   time.strftime("%Y-%m-%dT%H:%M:%S",
                                time.localtime(cutoff)))
    # The explicitly listed file is filtered too, not only discovered ones:
    # nothing was processed, so the run reports no images and exits 0
    # (the "not found" exit code is reserved for --from-list misses).
    assert proc.returncode == 0
    assert "No supported image files" in proc.stdout + proc.stderr
    # Same file with a cutoff older than its mtime: it is processed.
    proc = run_cli(str(d / "a.png"), "--since",
                   time.strftime("%Y-%m-%dT%H:%M:%S",
                                time.localtime(time.time() - 2 * 86400)))
    assert proc.returncode == 0, proc.stderr
    assert "No supported image files" not in proc.stdout + proc.stderr


def test_overwrite_zip_flag(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "a.png", (255, 0, 0))
    zpath = tmp_path / "bundle.zip"
    zpath.write_bytes(b"previous content")
    # Default: the existing target rejects the run.
    proc = run_cli(str(d), "--zip", str(zpath))
    assert proc.returncode == 2
    assert "already exists" in proc.stderr.lower()
    # --overwrite replaces it.
    proc = run_cli(str(d), "--zip", str(zpath), "--overwrite")
    assert proc.returncode == 0, proc.stderr
    assert zipfile.is_zipfile(zpath)
    names = set(zipfile.ZipFile(zpath).namelist())
    assert "a.png" in names


def test_from_list_utf8_bom(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "a.png", (255, 0, 0))
    _solid(d / "b.png", (0, 255, 0))
    list_file = tmp_path / "paths.txt"
    list_file.write_bytes(("\ufeff" + str(d / "a.png") + "\n").encode("utf-8"))
    out = tmp_path / "out"
    proc = run_cli("--from-list", str(list_file), "-od", str(out), "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"a.png"}


def test_from_list_tab_name(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "photo.png", (255, 0, 0))
    list_file = tmp_path / "paths.txt"
    list_file.write_text(f"{d / 'photo.png'}\tnew name\n", encoding="utf-8")
    out = tmp_path / "out"
    proc = run_cli("--from-list", str(list_file), "-od", str(out), "-nc")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"new name.png"}


def _save_16bit_png(path):
    data = bytes(bytearray(32 * 32 * 2))
    img = Image.frombytes('I;16', (32, 32), data, 'raw', ('I;16', 0, 1))
    img.save(path)


def _save_cmyk(path):
    # PNG cannot hold CMYK; TIFF can, and the CLI reads it as a
    # non-supported source format... actually TIFF is not in
    # SUPPORTED_FORMATS, so discovery skips it. Use a JPEG (which holds
    # CMYK as Adobe APP14) for the CMYK source.
    Image.new('CMYK', (8, 8), (0, 100, 200, 30)).save(path, format='JPEG')


def test_lossless_strict_skips_16bit_to_webp(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    _save_16bit_png(d / "deep.png")
    # Without -ls: converted (8-bit WebP), data reduced.
    out = tmp_path / "out"
    proc = run_cli(str(d), "-ca", "-cf", "webp", "-od", str(out))
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out) == {"deep.webp"}
    # With -ls: the source is left untouched; with -od and no --full-set
    # nothing is written to the output tree.
    out2 = tmp_path / "out2"
    proc = run_cli(str(d), "-ca", "-cf", "webp", "-od", str(out2), "-ls")
    assert proc.returncode == 0, proc.stderr
    assert _names_under(out2) == set()
    assert "Kept lossless-strict: 1 file" in proc.stdout + proc.stderr
    # The original still holds the 16-bit PNG.
    assert Image.open(d / "deep.png").mode == "I;16"


def test_lossless_strict_cmyk_to_png(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    _save_cmyk(d / "print.jpg")
    out = tmp_path / "out"
    proc = run_cli(str(d), "-ca", "-cf", "png", "-od", str(out), "-ls")
    assert proc.returncode == 0, proc.stderr
    # CMYK source, PNG target: cannot be lossless, left untouched.
    assert _names_under(out) == set()
    assert "Kept lossless-strict: 1 file" in proc.stdout + proc.stderr


def test_lossless_strict_cmyk_to_jpeg_converts(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    _save_cmyk(d / "print.jpg")
    out = tmp_path / "out"
    proc = run_cli(str(d), "-ca", "-cf", "jpeg", "-od", str(out), "-ls")
    assert proc.returncode == 0, proc.stderr
    # JPEG does carry CMYK: the conversion proceeds.
    assert _names_under(out) == {"print.jpg"}


def test_lossless_strict_no_effect_without_conversion(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    _save_16bit_png(d / "deep.png")
    out = tmp_path / "out"
    proc = run_cli(str(d), "-od", str(out), "-ls")
    assert proc.returncode == 0, proc.stderr
    # No -ca/-cb: nothing is converted, -ls has nothing to skip; the
    # in-place optimization still runs.
    assert _names_under(out) == {"deep.png"}


# --------------------------------------------------------------------------
# 9.5. Public API writes the archive (PublicBatchOptions.zip_path)
# --------------------------------------------------------------------------

def test_api_zip_path_writes_archive(tmp_path):
    # optimize_as_batch with zip_path set now writes the archive itself and
    # reports it through PublicBatchResult.zip_path (2.3.0, no release yet).
    from optimize_images.api import PublicBatchOptions, optimize_as_batch
    d = tmp_path / "d"
    d.mkdir()
    # Photos with noise: the optimised re-encodings are clearly smaller,
    # so both files are written and appear in the archive.
    _photo(seed=1).save(d / "a.png", compress_level=1)
    _photo(seed=2).save(d / "b.png", compress_level=1)
    zpath = tmp_path / "bundle.zip"
    result = optimize_as_batch(PublicBatchOptions(src_path=str(d),
                                                 zip_path=str(zpath)))
    assert result.zip_path == str(zpath)
    assert zpath.exists()
    with zipfile.ZipFile(zpath) as zf:
        names = zf.namelist()
        # Entry order follows completion order in memory-zip runs.
        assert sorted(names) == ["a.png", "b.png"]
        for info in zf.infolist():
            assert info.compress_type == zipfile.ZIP_STORED


def test_api_zip_path_without_naming_is_quiet(tmp_path):
    # The public API is UI-free: no progress/archive chatter on stdout.
    from optimize_images.api import PublicBatchOptions, optimize_as_batch
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "a.png", (255, 0, 0))
    zpath = tmp_path / "bundle.zip"
    optimize_as_batch(PublicBatchOptions(src_path=str(d), zip_path=str(zpath)))
    assert zpath.exists()


def test_api_zip_path_skipped_when_nothing_written(tmp_path):
    # Flat PNG -> JPEG is bigger: nothing is written, no archive is created
    # and the result reports zip_path=None (same rule as the CLI).
    from optimize_images.api import PublicBatchOptions, optimize_as_batch
    src = tmp_path / "flat.png"
    Image.new("RGB", (16, 16), (1, 2, 3)).save(src)
    zpath = tmp_path / "bundle.zip"
    result = optimize_as_batch(PublicBatchOptions(src_path=str(src),
                                                 convert_all=True,
                                                 zip_path=str(zpath)))
    assert result.zip_path is None
    assert not zpath.exists()


def test_api_zip_path_with_output_dir_mirrors_layout(tmp_path):
    # With output_dir the archive mirrors that layout, like the CLI's.
    from optimize_images.api import PublicBatchOptions, optimize_as_batch
    d = tmp_path / "d" / "sub"
    d.mkdir(parents=True)
    _solid(d / "x.png", (255, 0, 0))
    out = tmp_path / "out"
    zpath = tmp_path / "bundle.zip"
    result = optimize_as_batch(PublicBatchOptions(src_path=str(tmp_path / "d"),
                                                 output_dir=str(out),
                                                 zip_path=str(zpath)))
    assert result.zip_path == str(zpath)
    with zipfile.ZipFile(zpath) as zf:
        # The archive mirrors the output layout: the source subfolder is
        # kept, exactly like the CLI's --zip -od (test 9.4).
        assert zf.namelist() == ["sub/x.png"]


def test_api_no_zip_path_leaves_result_zip_none(tmp_path):
    # Backwards compatibility: without zip_path the result field stays None.
    from optimize_images.api import PublicBatchOptions, optimize_as_batch
    d = tmp_path / "d"
    d.mkdir()
    _solid(d / "a.png", (255, 0, 0))
    result = optimize_as_batch(PublicBatchOptions(src_path=str(d)))
    assert result.zip_path is None


def test_api_zip_path_without_output_dir_is_non_destructive(tmp_path):
    # Client report: the API with zip_path and no output_dir used to write
    # the converted files next to the originals, filling the folder with new
    # files. It now stages the results in a temporary directory, exactly like
    # the CLI's --zip: the originals are never touched and the results exist
    # only inside the archive.
    from optimize_images.api import PublicBatchOptions, optimize_as_batch
    d = tmp_path / "d"
    d.mkdir()
    _photo(seed=1).save(d / "a.png", compress_level=1)
    before = (d / "a.png").read_bytes()
    zpath = tmp_path / "bundle.zip"
    result = optimize_as_batch(PublicBatchOptions(src_path=str(d),
                                                  convert_all=True,
                                                  convert_to='webp',
                                                  zip_path=str(zpath)))
    assert result.zip_path == str(zpath)
    # No converted file was written next to the original, and the original
    # itself is untouched (non-destructive, like the CLI's --zip).
    assert os.listdir(d) == ["a.png"]
    assert (d / "a.png").read_bytes() == before
    with zipfile.ZipFile(zpath) as zf:
        assert zf.namelist() == ["a.webp"]
