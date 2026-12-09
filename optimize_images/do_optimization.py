# encoding: utf-8

import os
import shutil

from PIL import Image
from optimize_images.data_structures import Task, TaskResult
from optimize_images.formats import encodes_losslessly
from optimize_images.img_convert import convert_image
from optimize_images.img_info import is_big_png_photo
from optimize_images.img_optimize_jpg import optimize_jpg
from optimize_images.img_optimize_png import optimize_png
from optimize_images.img_optimize_webp import optimize_webp

# Maps a Pillow source format to our canonical format name, so we can tell
# when a requested conversion would target the same format it already is.
_PIL_TO_CANON = {'PNG': 'png', 'JPEG': 'jpeg', 'MPO': 'jpeg', 'WEBP': 'webp'}


def _conversion_target(task: Task, img_format: str):
    """Decide whether this image should be converted, and to which format.

    Scope follows the existing options: -ca converts every source format,
    while -cb stays specific to big photographic PNGs. Returns the canonical
    target name, or None to optimize the image in its original format.
    """
    target = (task.convert_to or 'jpeg').strip().lower()
    if target == 'jpg':
        target = 'jpeg'

    if task.convert_all:
        in_scope = True
    elif task.conv_big and img_format == 'PNG' \
            and is_big_png_photo(task.src_path):
        in_scope = True
    else:
        in_scope = False

    if not in_scope:
        return None
    # Converting to the same format is a no-op; optimize in place instead.
    if _PIL_TO_CANON.get(img_format) == target:
        return None
    return target


def _file_size(task: Task) -> int:
    """Return the on-disk size of the file, or 0 if even that fails."""
    try:
        return os.path.getsize(task.src_path)
    except OSError:
        return 0


def _skipped_result(task: Task, img_format: str,
                    orig_mode: str, orig_size: int,
                    error: str = '',
                    had_exif: bool = False,
                    lossless_strict: bool = False) -> TaskResult:
    """Build a skipped TaskResult for a file that could not be optimized.

    ``error`` is one of ``"out_of_memory"``, ``"image_too_large"``, or the
    empty string (meaning an unreadable / unsupported file).
    ``lossless_strict`` marks a file -ls left untouched because the source
    mode cannot be encoded losslessly in the conversion target.
    """
    return TaskResult(
        img=task.src_path,
        orig_format=img_format,
        result_format='',
        orig_mode=orig_mode,
        result_mode='',
        orig_colors=0,
        final_colors=0,
        orig_size=orig_size,
        final_size=orig_size,
        was_optimized=False,
        was_downsized=False,
        had_exif=had_exif,
        has_exif=False,
        output_config=task.output_config,
        ssim=None,
        error=error if error else None,
        lossless_strict=lossless_strict,
    )


def do_optimization(task: Task) -> TaskResult:
    """ Try to reduce file size of an image.

    Expects a Task object containing all the parameters for the processing.
    When a conversion is requested (and applicable), the shared converter is
    used regardless of the source format; otherwise the image is optimized in
    place by the matching per-format optimizer.

    If a file raises ``MemoryError`` (out of memory) or
    ``Image.DecompressionBombError`` (image too large), it is returned as a
    skipped result with the corresponding ``error`` and the original file is
    kept.  Unreadable files (``OSError``) are reported with no error field.

    With ``task.full_set`` set (--full-set), files that were not replaced
    (not smaller, animated, unreadable) are reported as written too, so the
    complete set is available: copied into the output tree when
    ``task.output_path`` is set (-od), or reported as the original itself
    when the run works in place. Memory-zip runs (--zip without -od) keep
    ``written_path`` as ``None`` for optimized results: their encoded bytes
    travel in the result, not on disk.

    :param task: A Task object with all the parameters for the processing.
    :return: A TaskResult object containing information for single file report.
    """
    result = _dispatch(task)
    if task.full_set and not result.written_path:
        if task.output_path:
            result = _full_set(task, result)
        elif not (task.memory_zip and result.was_optimized):
            # In place: the original file is the result; report it as
            # written so --zip can collect the complete set. Memory-zip
            # runs leave an optimized result's written_path as None: the
            # optimized bytes live in the archive, not at that path.
            result = result._replace(written_path=task.src_path)
    if task.zip_name and result.zip_name is None:
        result = result._replace(zip_name=task.zip_name)
    if task.memory_zip and task.zip_name and not result.was_optimized \
            and result.zip_name:
        # The result kept the original bytes (skipped, rejected, or left
        # untouched by -ls): the archive entry name must carry the source's
        # extension, not the predicted conversion target. This mirrors the
        # -od copy made by _full_set; the case follows the naming rule.
        src_ext = os.path.splitext(task.src_path)[1]
        if not task.preserve_ext_case:
            src_ext = src_ext.lower()
        if src_ext:
            result = result._replace(
                zip_name=os.path.splitext(result.zip_name)[0] + src_ext)
    return result


def _dispatch(task: Task) -> TaskResult:
    """Per-file dispatch: conversion or in-place optimization."""
    try:
        img = Image.open(task.src_path)
        img_format: str = (img.format or '').upper()
        orig_mode: str = img.mode
        orig_size: int = os.path.getsize(task.src_path)

        target = _conversion_target(task, img_format)
        if target is not None:
            if task.lossless_strict and \
                    not encodes_losslessly(orig_mode, target):
                # -ls: this source mode cannot be encoded losslessly in the
                # target; leave the file untouched.
                img.close()
                return _skipped_result(task, img_format, orig_mode,
                                       orig_size, lossless_strict=True)
            try:
                exif = img.getexif()
                had_exif = bool(exif and len(exif) > 0)
            except Exception:
                exif, had_exif = None, False
            try:
                return convert_image(task, img, img_format, orig_mode,
                                     orig_size, had_exif, exif)
            except MemoryError:
                img.close()
                return _skipped_result(task, img_format, orig_mode,
                                       orig_size, error='out_of_memory',
                                       had_exif=had_exif)
            except Image.DecompressionBombError:
                img.close()
                return _skipped_result(task, img_format, orig_mode,
                                       orig_size, error='image_too_large',
                                       had_exif=had_exif)

        img.close()
        try:
            if img_format == 'PNG':
                return optimize_png(task)
            if img_format in ('JPEG', 'MPO'):
                return optimize_jpg(task)
            if img_format == 'WEBP':
                return optimize_webp(task)

        except MemoryError:
            return _skipped_result(task, img_format, orig_mode, orig_size,
                                   error='out_of_memory')
        except Image.DecompressionBombError:
            return _skipped_result(task, img_format, orig_mode, orig_size,
                                   error='image_too_large')

    except Image.DecompressionBombError:
        return _skipped_result(task, '', '', _file_size(task),
                               error='image_too_large')

    except MemoryError:
        return _skipped_result(task, '', '', _file_size(task),
                               error='out_of_memory')

    except OSError:
        return _skipped_result(task, '', '', _file_size(task))

    # Readable but unsupported format: report it as skipped.
    try:
        with Image.open(task.src_path) as img2:
            exif = img2.getexif()
            had_exif = bool(exif and len(exif) > 0)
    except (OSError, ValueError):
        had_exif = False

    return TaskResult(img=task.src_path,
                      orig_format=img_format,
                      result_format=img_format,
                      orig_mode=orig_mode,
                      result_mode=orig_mode,
                      orig_colors=0,
                      final_colors=0,
                      orig_size=orig_size,
                      final_size=0,
                      was_optimized=False,
                      was_downsized=False,
                      had_exif=had_exif,
                      has_exif=had_exif,
                      output_config=task.output_config,
                      ssim=None)


def _full_set(task: Task, result: TaskResult) -> TaskResult:
    """Copy the original file into the output tree (--full-set).

    The copy keeps the source filename under the resolved output name, so
    the extension always matches the bytes that are written. The extension
    case follows the naming rule: a reused name (default mirror mode) keeps
    the source's original case; a newly created name (-sn/-kn,
    --prefix/--suffix) lowercases it (task.preserve_ext_case). The naming
    options have already been applied to the stem when the output name was
    resolved. The copy is reported through ``written_path``, which also puts
    it in --zip.

    Unreadable sources are left alone: nothing can be copied from them.
    """
    dest = task.output_path
    src_ext = os.path.splitext(task.src_path)[1]
    if not task.preserve_ext_case:
        src_ext = src_ext.lower()
    if src_ext:
        dest = os.path.splitext(dest)[0] + src_ext
    if os.path.abspath(dest) == os.path.abspath(task.src_path):
        return result  # -od points at the source tree: the file is in place
    try:
        parent = os.path.dirname(dest)
        if parent:
            os.makedirs(parent, exist_ok=True)
        shutil.copyfile(task.src_path, dest)
    except OSError:
        return result  # unreadable source: nothing to copy
    return result._replace(written_path=dest)
