# encoding: utf-8
"""
Internal batch orchestration helpers shared by CLI and API.
This module is internal-only and may change without notice.
"""
import datetime
import os
from optimize_images.data_structures import Task, BatchOptions
from optimize_images.file_utils import search_images
from optimize_images.output_naming import (OutputNamer, predicted_extension,
                                          reuses_source_name)
from typing import Iterable, List, Tuple


def build_tasks(options: BatchOptions) -> Iterable[Task]:
    """Build the tasks for a batch run.

    Sources: options.src_path plus options.extra_src_paths, in the order
    given. Files are discovered deterministically (sorted), de-duplicated at
    file level by realpath (the same file reached through two sources is
    processed once — the first source wins), and each task's output_path is
    resolved here in the parent process so collision handling sees all files.

    With options.modified_after set (--since), only files whose
    last-modified time is newer than that instant are kept (applies to
    discovered files and to explicitly listed ones alike).
    """
    sources = [s for s in (options.src_path,) + tuple(options.extra_src_paths)
               if s and '~temp~' not in s]
    items: List[Tuple[str, str]] = []  # (source_root, src_path)
    seen = set()
    for src in sources:
        if os.path.isdir(src):
            root = src
            files = sorted(search_images(src, recursive=options.recursive))
        elif os.path.isfile(src):
            root = os.path.dirname(src) or os.getcwd()
            files = [src]
        else:
            continue
        for img_path in files:
            real = os.path.realpath(img_path)
            if real in seen:
                continue
            seen.add(real)
            if options.modified_after is not None and                     not _is_modified_after(img_path, options.modified_after):
                continue
            items.append((root, img_path))
    if not items:
        return []

    output_paths = _resolve_outputs(options, items)
    zip_names = _resolve_zip_names(options, items)
    # Extension case follows the name: a reused name (default mirror mode)
    # keeps the source's original case; a new name lowercases it. The
    # --full-set copy path needs the same policy as the namer.
    preserve_ext_case = reuses_source_name(options.sequential_names,
                                           options.keep_numbers,
                                           options.prefix, options.suffix)

    # --zip without -od: results are collected straight into the archive in
    # memory (the batch stream writes them), so the optimizers carry the
    # encoded bytes in the result instead of writing per-file intermediates.
    memory_zip = bool(options.zip_path) and not options.output_dir

    def _task(img_path: str, output_path, zip_name) -> Task:
        return Task(img_path, options.quality, options.remove_transparency,
                    options.reduce_colors, options.max_colors, options.max_w,
                    options.max_h, options.keep_exif, options.convert_all,
                    options.conv_big, options.force_del, options.bg_color,
                    options.grayscale, options.ignore_size_comparison,
                    options.fast_mode, options.output_config,
                    options.convert_to, options.webp_quality,
                    options.webp_lossless, options.webp_method,
                    options.ssim_min, options.show_ssim,
                    options.jpeg_tables, options.webp_exact,
                    extra_src_paths=options.extra_src_paths,
                    output_path=output_path,
                    full_set=options.full_set,
                    zip_name=zip_name,
                    preserve_ext_case=preserve_ext_case,
                    lossless_strict=options.lossless_strict,
                    memory_zip=memory_zip)

    return [_task(p, op, zn)
            for (root, p), op, zn in zip(items, output_paths, zip_names)]


def _is_modified_after(path: str, cutoff) -> bool:
    """True when the file's last-modified time is newer than *cutoff*.

    Unreadable stat results are treated as "not newer" (the file is
    skipped), matching the --since promise: only files known to be newer
    are processed.
    """
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return False
    return datetime.datetime.fromtimestamp(mtime) > cutoff


def _resolve_outputs(options: BatchOptions,
                     items: List[Tuple[str, str]]) -> List:
    """Resolve the final write path for every discovered file.

    Without --output-dir every task is written in place (output_path=None).
    With it, the naming resolver (mirror/flat/sequential/keep-numbers +
    prefix/suffix + collision disambiguation) runs once, in discovery order.
    """
    if not options.output_dir:
        return [None] * len(items)

    namer = OutputNamer(
        output_dir=options.output_dir,
        flat=options.flat,
        sequential_names=options.sequential_names,
        keep_numbers=options.keep_numbers,
        prefix=options.prefix,
        suffix=options.suffix,
        total=len(items),
        stem_overrides=options.stem_overrides,
    )
    exts = [predicted_extension(src, options.convert_all, options.conv_big,
                                options.convert_to)
            for root, src in items]
    rels = [namer.name_for(i, root, src, ext)
            for i, ((root, src), ext) in enumerate(zip(items, exts))]
    return [os.path.join(options.output_dir, rel) for rel in rels]


def _resolve_zip_names(options: BatchOptions,
                       items: List[Tuple[str, str]]) -> List:
    """Resolve the --zip entry name for every discovered file.

    The archive is treated like an output folder: with --zip and no
    --output-dir, the naming options (mirror/flat/sequential/keep-numbers +
    prefix/suffix + collision disambiguation) name the entries, so a zip
    follows the same rules as -od. With an output dir the archive mirrors
    that layout instead (the CLI derives the entry names from the written
    paths), so no names are resolved here. Returns a list parallel to
    *items* with None entries when no naming is needed.
    """
    if not options.zip_path or options.output_dir:
        return [None] * len(items)

    namer = OutputNamer(
        output_dir=None,
        flat=options.flat,
        sequential_names=options.sequential_names,
        keep_numbers=options.keep_numbers,
        prefix=options.prefix,
        suffix=options.suffix,
        total=len(items),
        stem_overrides=options.stem_overrides,
    )
    exts = [predicted_extension(src, options.convert_all, options.conv_big,
                                options.convert_to)
            for root, src in items]
    return [namer.name_for(i, root, src, ext)
            for i, ((root, src), ext) in enumerate(zip(items, exts))]