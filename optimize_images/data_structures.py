# encoding: utf-8
import datetime
from dataclasses import dataclass
from io import BytesIO
from typing import NamedTuple, Tuple, Optional, List


class OutputConfiguration(NamedTuple):
    show_only_summary: bool
    show_overall_progress: bool
    quiet_mode: bool


class Task(NamedTuple):
    src_path: str
    quality: Optional[int]
    remove_transparency: bool
    reduce_colors: bool
    max_colors: int
    max_w: int
    max_h: int
    keep_exif: bool
    convert_all: bool
    conv_big: bool
    force_del: bool
    bg_color: Tuple[int, int, int]
    grayscale: bool
    no_size_comparison: bool
    fast_mode: bool
    output_config: Optional[OutputConfiguration]
    # Conversion target, WebP-specific, and SSIM settings (kept last so
    # existing positional Task(...) construction stays compatible).
    convert_to: str = 'jpeg'
    webp_quality: int = 80
    webp_lossless: bool = False
    webp_method: int = 6
    ssim_min: Optional[float] = None
    show_ssim: bool = False
    jpeg_tables: str = 'auto'
    webp_exact: bool = False
    # F9: multi-source support and output naming
    extra_src_paths: Tuple[str, ...] = ()
    output_path: Optional[str] = None
    full_set: bool = False
    # F9: relative name (POSIX-style, no leading separator) this file gets
    # inside the --zip archive; resolved in the parent, None when the run
    # has no archive or -od already decided the layout
    zip_name: Optional[str] = None
    # F9: True when the naming options reuse the source basename (default
    # mirror mode), so result extensions keep their original case; a newly
    # created name (-sn/-kn/--prefix/--suffix) lowercases them. Only read
    # by the --full-set copy path (-od runs).
    preserve_ext_case: bool = False
    # 2.3.0: -ls/--lossless-strict: leave the file untouched when the
    # source mode cannot be encoded losslessly in the conversion target.
    lossless_strict: bool = False
    # 2.3.0: True when the run collects results straight into the --zip
    # archive (zip requested, no -od). The optimizers hand the encoded
    # bytes back in the result instead of writing per-file intermediates.
    memory_zip: bool = False


class TaskResult(NamedTuple):
    img: str
    orig_format: str
    result_format: str
    orig_mode: str
    result_mode: str
    orig_colors: int
    final_colors: int
    orig_size: int
    final_size: int
    was_optimized: bool
    was_downsized: bool
    had_exif: bool
    has_exif: bool
    output_config: Optional[OutputConfiguration]
    ssim: Optional[float] = None
    error: Optional[str] = None
    # F9: path the (optimized) result was actually written to, None if not written
    written_path: Optional[str] = None
    # F9: relative name (POSIX-style) the file gets inside the --zip archive,
    # None when the run has no archive or -od already decided the layout
    zip_name: Optional[str] = None
    # 2.3.0: True when -ls/--lossless-strict left the file untouched
    lossless_strict: bool = False
    # 2.3.0: encoded result bytes, carried only in memory-zip runs
    # (--zip without -od): the batch stream feeds them straight into the
    # archive, so no per-file intermediate is written and the bytes never
    # reach a PublicTaskResult.
    encoded_bytes: Optional[bytes] = None


class OptimizedImage(NamedTuple):
    """Result of optimizing an image in memory, before deciding whether to
    keep it. Shared by the file-based optimizers and the in-memory API, so
    the actual image processing lives in a single place.
    """
    buffer: BytesIO
    orig_format: str
    result_format: str
    orig_mode: str
    result_mode: str
    orig_colors: int
    final_colors: int
    was_downsized: bool
    had_exif: bool
    has_exif: bool
    ssim: Optional[float] = None


@dataclass
class BatchOptions:
    src_path: str
    recursive: bool = True
    quality: Optional[int] = None
    remove_transparency: bool = False
    reduce_colors: bool = False
    max_colors: int = 256
    max_w: int = 0
    max_h: int = 0
    keep_exif: bool = False
    convert_all: bool = False
    conv_big: bool = False
    force_del: bool = False
    bg_color: Tuple[int, int, int] = (255, 255, 255)
    grayscale: bool = False
    ignore_size_comparison: bool = False
    fast_mode: bool = False
    jobs: int = 0
    output_config: Optional[OutputConfiguration] = None
    # Conversion target, WebP-specific, and SSIM settings.
    convert_to: str = 'jpeg'
    webp_quality: int = 80
    webp_lossless: bool = False
    webp_method: int = 6
    ssim_min: Optional[float] = None
    show_ssim: bool = False
    jpeg_tables: str = 'auto'
    webp_exact: bool = False
    # F9: multiple sources and output-dir naming
    extra_src_paths: Tuple[str, ...] = ()
    output_dir: Optional[str] = None
    flat: bool = False
    sequential_names: bool = False
    keep_numbers: Optional[str] = None
    prefix: str = ''
    suffix: str = ''
    full_set: bool = False
    # F9: --zip archive path; when set without output_dir, the archive acts
    # as the output folder for the naming options (CLI layer resolves it)
    zip_path: Optional[str] = None
    # 2.3.0: process only files whose last-modified time is newer than this
    # (naive local datetime); None processes everything
    modified_after: Optional[datetime] = None
    # 2.3.0: --from-list TAB names, realpath -> alternative stem. Internal;
    # the public API does not expose it yet.
    stem_overrides: Optional[dict] = None
    # 2.3.0: -ls/--lossless-strict
    lossless_strict: bool = False


@dataclass
class BatchResult:
    results: List[TaskResult]
    found_files: int
    optimized_files: int
    skipped_files: int
    total_src_size: int
    total_bytes_saved: int
    elapsed_seconds: float
