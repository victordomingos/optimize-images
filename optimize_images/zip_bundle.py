# encoding: utf-8
"""Bundle the files written by a batch run into a ZIP archive (the CLI's
--zip option, and PublicBatchOptions.zip_path via the public API).

Internal module: not part of the supported import surface (only
optimize_images.api is).
"""
import os
import sys
import zipfile


def write_zip(zip_path: str, entries: list, quiet: bool = False) -> None:
    """Write the stored (uncompressed) ZIP archive described by *entries*.

    *entries* is a list of ``(arcname, path)`` pairs; the archive is written
    atomically (tmp file + os.replace) and skipped (with a warning) when
    empty. Used by the CLI (--zip) and by the public API (optimize_as_batch
    with PublicBatchOptions.zip_path). The public API is UI-free, so it
    passes quiet=True and reports through the result instead.
    """
    if not entries:
        if not quiet:
            print("\nNo files were written; the --zip archive was skipped.",
                  file=sys.stderr)
        return
    entries = sorted(entries)
    parent = os.path.dirname(zip_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp_path = zip_path + '.tmp'
    with zipfile.ZipFile(tmp_path, 'w', zipfile.ZIP_STORED) as zf:
        for arc, path in entries:
            zf.write(path, arcname=arc)
    os.replace(tmp_path, zip_path)
    if not quiet:
        print(f"\nZIP archive written: {zip_path} ({len(entries)} file(s))")


def build_zip(zip_path: str, written_paths: list, output_dir) -> None:
    """Bundle the files written by a batch run into a stored (uncompressed)
    ZIP archive, written atomically (tmp file + os.replace).

    Entry names mirror the output-dir layout (relative to the output root):
    the CLI stages the results in a temporary output directory when --zip is
    used without -od, so the archive follows the same naming rules as -od
    (mirror, --flat, -sn, -kn, prefix/suffix, collision disambiguation)
    without ever touching the originals. Skipped with a warning when nothing
    was written.
    """
    if not written_paths:
        print("\nNo files were written; the --zip archive was skipped.",
              file=sys.stderr)
        return
    entries = []
    for path in sorted(set(written_paths)):
        if output_dir:
            arc = os.path.relpath(path, output_dir).replace(os.sep, '/')
        else:
            arc = os.path.basename(path).replace(os.sep, '/')
        entries.append((arc, path))
    write_zip(zip_path, entries)
