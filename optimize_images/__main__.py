#!/usr/bin/env python3
# encoding: utf-8
"""
A command-line interface (CLI) utility written in pure Python to help you
reduce the file size of images.

You must explicitly pass it a path to the source image file or to the
directory containing the image files to be processed. By default, it will go
through all of its subdirectories and try to optimize the images found. You
may however choose to process the specified directory only, without recursion.

Please note that the operation is done DESTRUCTIVELY, by replacing the
original files with the processed ones. You definitely should duplicate the
source file or folder before using this utility, in order to be able to
recover any eventual damaged files or any resulting images that don't have the
desired quality.

This application itself is intended to be pure Python, with no special
dependencies besides Pillow, therefore ensuring compatibility with a wide range
of systems. If you don't have the need for such a strict dependency management,
you will certainly be better served by any several other image optimization
utilities that are based on some well known external binaries.

Some aditional features can be added which require the presence of other
third-party packages that are not written in pure Python, but those packages and
the features depending on them should be treated as optional.

Note for developers integrating this package:

For programmatic use in third-party applications, please prefer the high-level
API in optimize_images.api (optimize_single_image / optimize_as_batch).

© 2026 Victor Domingos & contributers (MIT License)
"""
import os
import signal
import sys
import threading
# Use only public API types
from optimize_images.api import (
    optimize_as_batch_stream,
    watch_directory,
    PublicBatchOptions,
)
from optimize_images.argument_parser import get_args
from optimize_images.exceptions import (OIImagesNotFoundError,
                                        OIInvalidPathError,
                                        OISSIMNotAvailableError,
                                        OIWatchStoppedError)
from optimize_images.exceptions import OIKeyboardInterrupt
from optimize_images.img_ssim import ensure_ssim_available, ssim_available
from optimize_images.platforms import adjust_for_platform, IconGenerator
from optimize_images.reporting import human, show_file_status, show_final_report
from optimize_images.zip_bundle import build_zip
from timeit import default_timer as timer


def main():
    # Make stdout and stderr tolerant to encoding errors so file names or
    # icons that cannot be represented in the output encoding (e.g. cp1252
    # on Windows pipes, or "Ł", "cópia" with combining marks) are printed as
    # "?" instead of crashing the whole run.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(errors="replace")
    args = get_args()
    # get_args() appends three bookkeeping elements after the optimize_batch
    # parameters: the --from-list "path not found" count, the TAB-name
    # overrides and the -ls/--lossless-strict flag. The count only feeds the
    # summary and the exit code; the overrides feed the naming resolver; -ls
    # feeds the conversion gate.
    missing_from_list = args[-3]
    overrides = args[-2]
    memory_errors = 0
    try:
        # missing_paths feeds the summary's "Not found: N file(s)." line (and
        # the exit code below); without it the count would stay 0 there.
        memory_errors = optimize_batch(*args[:-3],
                                       missing_paths=missing_from_list,
                                       stem_overrides=overrides,
                                       lossless_strict=args[-1]) or 0
    except (OIImagesNotFoundError, OIInvalidPathError, OIKeyboardInterrupt,
            OISSIMNotAvailableError, OIWatchStoppedError) as ex:
        print(ex.message)
    # Signal exceptions to other programs: exit 1 when the run could not
    # process everything it was asked to (missing --from-list paths, files
    # skipped for lack of memory or because they were too large).
    if missing_from_list or memory_errors:
        sys.exit(1)


def optimize_batch(src_path, watch_dir, recursive, quality, remove_transparency,
                   reduce_colors, max_colors, max_w, max_h, keep_exif, convert_all,
                   conv_big, force_del, bg_color, grayscale, ignore_size_comparison,
                   fast_mode, jobs, output_config, convert_to='jpeg',
                   webp_quality=80, webp_lossless=False, webp_method=6,
                   ssim_min=None, show_ssim=None, jpeg_tables="auto",
                   webp_exact=False, extra_src_paths=(), output_dir=None,
                   flat=False, sequential_names=False, keep_numbers=None,
                   prefix='', suffix='', zip_path=None,
                   full_set=False, since=None, overwrite=False,
                   missing_paths=0, stem_overrides=None,
                   lossless_strict=False):
    appstart = timer()
    line_width, our_pool_executor, workers = adjust_for_platform()

    if ssim_min is not None:
        ensure_ssim_available()

    # The API must only be told to show the score when the user asked for it
    # explicitly: when -ssm is given without --show-ssim/--no-show-ssim we
    # turn on the display in the report, but the gate already computes the
    # score wherever the decision depends on it, and forcing it (e.g. for a
    # result rejected by the size check) is wasted work.
    api_show_ssim = show_ssim is True

    if show_ssim is None:
        show_ssim = ssim_min is not None

    if show_ssim and not ssim_available():
        print("\nWarning: --show-ssim was requested but scikit-image is not "
              "installed, so SSIM scores will not be shown. Install it with: "
              "pip install scikit-image", file=sys.stderr)

    if jobs != 0:
        workers = jobs

    found_files = 0
    optimized_files = 0
    skipped_files = 0
    total_src_size = 0
    total_bytes_saved = 0
    memory_errors = 0
    lossless_kept = 0  # -ls left these untouched
    not_found = missing_paths  # --from-list entries that do not exist

    # --zip without -od: the archive acts as the output folder, but the
    # originals must never be touched. The batch stream writes the archive
    # incrementally from the encoded bytes (memory-zip mode), so no
    # per-file intermediate is created. Watch mode ignores --zip, as before.
    memory_zip = zip_path is not None and output_dir is None and not watch_dir

    # Build PublicBatchOptions for the public API
    options = PublicBatchOptions(
        src_path=src_path,
        recursive=recursive,
        quality=quality,
        remove_transparency=remove_transparency,
        reduce_colors=reduce_colors,
        max_colors=max_colors,
        max_w=max_w,
        max_h=max_h,
        keep_exif=keep_exif,
        convert_all=convert_all,
        conv_big=conv_big,
        force_del=force_del,
        bg_color=bg_color,
        grayscale=grayscale,
        ignore_size_comparison=ignore_size_comparison,
        fast_mode=fast_mode,
        jobs=jobs,
        convert_to=convert_to,
        webp_quality=webp_quality,
        webp_lossless=webp_lossless,
        webp_method=webp_method,
        ssim_min=ssim_min,
        show_ssim=api_show_ssim,
        jpeg_tables=jpeg_tables,
        webp_exact=webp_exact,
        extra_src_paths=extra_src_paths,
        output_dir=output_dir,
        flat=flat,
        sequential_names=sequential_names,
        keep_numbers=keep_numbers,
        prefix=prefix,
        suffix=suffix,
        full_set=full_set,
        zip_path=zip_path,
        modified_after=since,
        stem_overrides=stem_overrides,
        lossless_strict=lossless_strict,
    )

    if watch_dir:
        # Use public API watcher with CLI rendering callback
        stop_event = threading.Event()

        def on_result(public_result):
            nonlocal found_files, optimized_files, skipped_files, total_src_size, total_bytes_saved, memory_errors
            found_files += 1
            total_src_size += public_result.orig_size
            if public_result.was_optimized:
                optimized_files += 1
                total_bytes_saved += public_result.orig_size - public_result.final_size
            else:
                skipped_files += 1
            if public_result.error in ('out_of_memory', 'image_too_large'):
                memory_errors += 1

            if output_config.quiet_mode or output_config.show_only_summary:
                return

            if output_config.show_overall_progress:
                cur_time_passed = round(timer() - appstart)
                message = f"[{cur_time_passed:.1f}s] {IconGenerator().optimized} {optimized_files} {IconGenerator().skipped} {skipped_files}, saved {human(total_bytes_saved)}"
                print(message, end='\r')
            else:
                show_file_status(public_result, line_width, IconGenerator(),
                                 show_ssim, ssim_min=ssim_min)

        try:
            watch_directory(options, on_result=on_result, stop_event=stop_event)
        except KeyboardInterrupt:
            msg = "\b \n\n  == Operation was interrupted by the user. ==\n"
            raise OIKeyboardInterrupt(msg)
        if memory_errors:
            time_passed = timer() - appstart
            show_final_report(found_files, optimized_files, total_src_size,
                              total_bytes_saved, time_passed, output_config,
                              memory_errors=memory_errors)
        return

    # Ctrl-C only sets a flag: an exception raised at an arbitrary point can
    # land inside the thread pool's lock handling (futures.wait) and corrupt it
    # (RuntimeError: release unlocked lock). The loop stops after the current
    # result; closing the stream cancels the files not started yet.
    stop = threading.Event()

    def request_stop(signum, frame):
        stop.set()
        signal.signal(signal.SIGINT, previous_handler)  # a 2nd Ctrl-C interrupts at once

    previous_handler = signal.getsignal(signal.SIGINT)
    handle_sigint = previous_handler is signal.default_int_handler
    if handle_sigint:  # leave an ignored or custom handler alone
        signal.signal(signal.SIGINT, request_stop)

    icons = None
    if not output_config.quiet_mode and not output_config.show_only_summary:
        icons = IconGenerator()

    written_paths = []  # for --zip with -od: paths written by this run
    zip_entries = 0  # for --zip without -od: entries the stream archived

    # Print introductory header (only for non-quiet, non-summary, non-progress modes)
    if not output_config.quiet_mode and not output_config.show_only_summary and not output_config.show_overall_progress:
        icons.print_legend()

        print("\nRecursively searching and optimizing image files in:")
        # Respect line width if provided
        src_line = options.src_path
        if isinstance(line_width, int) and line_width > 0:
            src_line = src_line[:line_width]
        print(src_line + "\n\n")

    stream = optimize_as_batch_stream(options)
    try:
        # Nothing is started if Ctrl-C came while the header was printed.
        for result in ([] if stop.is_set() else stream):
            found_files += 1
            total_src_size += result.orig_size
            if result.was_optimized:
                optimized_files += 1
                total_bytes_saved += result.orig_size - result.final_size
            else:
                skipped_files += 1
            if result.error in ('out_of_memory', 'image_too_large'):
                memory_errors += 1
            if result.lossless_strict:
                lossless_kept += 1
            if result.written_path:
                written_paths.append(result.written_path)
            if memory_zip and (result.was_optimized
                               or result.written_path is not None):
                # Mirrors the stream's archive rule (MemoryZipArchive):
                # optimized results go in as bytes, --full-set copies of
                # untouched originals as files.
                zip_entries += 1

            if not (output_config.quiet_mode or output_config.show_only_summary):
                if output_config.show_overall_progress:
                    cur_time_passed = round(timer() - appstart)
                    message = f"[{cur_time_passed:.1f}s] {icons.optimized if icons else ''} {optimized_files} {icons.skipped if icons else ''} {skipped_files}, saved {human(total_bytes_saved)}"
                    print(message, end='\r')
                else:
                    show_file_status(result, line_width,
                                     icons if icons else IconGenerator(), show_ssim,
                                     ssim_min=ssim_min)
            if stop.is_set():
                break
    except KeyboardInterrupt:
        stop.set()
    finally:
        if handle_sigint:
            signal.signal(signal.SIGINT, previous_handler)
        stream.close()
    try:
        if stop.is_set():
            msg = "\b \n\n  == Operation was interrupted by the user. ==\n"
            raise OIKeyboardInterrupt(msg)

        if zip_path is not None:
            if memory_zip:
                # The stream wrote the archive (tmp file + atomic replace)
                # and discarded a partial one on interruption.
                if zip_entries == 0:
                    print("\nNo files were written; the --zip archive was "
                          "skipped.", file=sys.stderr)
                else:
                    print(f"\nZIP archive written: {zip_path} "
                          f"({zip_entries} file(s))")
            else:
                build_zip(zip_path, written_paths, output_dir)
    finally:
        pass

    if found_files:
        time_passed = timer() - appstart
        show_final_report(found_files, optimized_files, total_src_size,
                          total_bytes_saved, time_passed, output_config,
                          memory_errors=memory_errors, not_found=not_found,
                          lossless_kept=lossless_kept)
    else:
        msg = "\nNo supported image files were found in the specified directory."
        raise OIImagesNotFoundError(msg)
    # main() turns this into exit code 1: files skipped for lack of memory
    # or because they were too large mean the run did not process everything
    # it was asked to.
    return memory_errors


if __name__ == "__main__":
    main()
