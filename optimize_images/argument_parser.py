# encoding: utf-8
import datetime
import os
import platform
import re
import sys
from argparse import ArgumentParser
from optimize_images import __version__
from optimize_images.constants import DEFAULT_QUALITY, DEFAULT_WEBP_QUALITY, \
    DEFAULT_WEBP_METHOD, SUPPORTED_FORMATS
from optimize_images.data_structures import OutputConfiguration
from optimize_images.exif_format import format_exif
from optimize_images.formats import available_output_formats
from optimize_images.metadata import inspect_image
from optimize_images.jpeg_qtables import JPEG_TABLE_NAMES


class _ArgumentParser(ArgumentParser):
    """Reports argument errors as a bare, capitalised message: argparse's
    default error() prepends the full usage block, burying the actual reason
    under a wall of option syntax."""

    def error(self, message):
        self.exit(status=2,
                  message=f"\n{message[:1].upper()}{message[1:]}\n\n")


def get_version_info() -> str:
    """Returns a string with the current application version and environment info."""

    pillow_version = _get_package_version(
        "Pillow",
        fallback="not found"
    )
    watchdog_version = _get_package_version(
        "watchdog",
        fallback="missing (package needed for watching folders for changes)"
    )
    skimage_version = _get_package_version(
        "scikit-image",
        fallback="missing (needed for SSIM features)"
    )
    python_version = (
        f"Python {platform.python_version()}"
        f"{' (free-threaded)' if _is_free_threaded() else ''}"
        f" ({sys.executable})"
    )

    return (
        f"\nOptimize Images {__version__}"
        f"\n\nRunning environment:"
        f"\n  - Location: {sys.argv[0]}"
        f"\n  - Pillow {pillow_version}"
        f"\n  - {python_version}"
        f"\n\nOptional packages:"
        f"\n  - Watchdog {watchdog_version}"
        f"\n  - scikit-image {skimage_version}\n\n"
    )


def _is_free_threaded() -> bool:
    """Returns True if running on a free-threaded (GIL-disabled) Python build."""
    if hasattr(sys, "_is_gil_enabled"):
        return not sys._is_gil_enabled()
    return False


def _get_package_version(package: str, fallback: str = "unknown") -> str:
    """Returns the installed version of a package, or the fallback string."""
    # Imported here: only --version needs it, and it costs 1-8 ms per start.
    from importlib.metadata import version, PackageNotFoundError
    try:
        return version(package)
    except PackageNotFoundError:
        return fallback


def get_formats() -> str:
    """ Get a string that displays a list of supported formats. """
    formats = ', '.join(SUPPORTED_FORMATS).strip().upper()
    msg = "These are the image formats currently supported (please " \
          "note that any files without one of these file extensions " \
          "will be ignored):"
    return f"\n{msg} {formats}\n\n"


def _tagged(formats: str, text: str) -> str:
    """Prefix an option's help text with the image formats it affects.

    The bracketed tag (e.g. "[JPEG, WebP]" or "[ALL]") lets users see at a
    glance which formats each option applies to, now that the options are
    grouped by function rather than by format.
    """
    return f"[{formats}] {text}"


def _handle_info(args, parser) -> None:
    """Print metadata for a single image and exit.

    Info mode is exclusive: only the image path may accompany it, so any other
    option is rejected.
    """
    allowed = {'-i', '--info'}
    extras = [a for a in sys.argv[1:] if a.startswith('-') and a not in allowed]
    if extras:
        parser.exit(status=2, message="\nThe --info option must be used on its "
                                      "own, with only the path of the image to inspect.\n\n")
    if not args.path:
        parser.exit(status=2,
                    message="\nPlease specify the path of the image to "
                            "inspect.\n\n")
    if len(args.path) > 1:
        parser.exit(status=2,
                    message="\nThe --info option inspects a single image; "
                            "please pass only one path.\n\n")

    path = os.path.expanduser(args.path[0])
    try:
        meta = inspect_image(path)
    except FileNotFoundError:
        parser.exit(status=2, message=f"\nFile not found: {path}\n\n")
    except (OSError, ValueError) as ex:
        parser.exit(status=2, message=f"\nCould not read image: {ex}\n\n")
    print(_format_metadata(meta))
    parser.exit(status=0)


def _format_metadata(meta) -> str:
    lines = [f"\nImage: {meta.path}"]

    def row(label, value):
        lines.append(f"  {label + ':':<14}{value}")

    row("Format", meta.image_format or "unknown")
    row("Mode", meta.mode)
    row("Dimensions", f"{meta.width} x {meta.height} px")
    if meta.palette_colors is not None:
        row("Palette", f"{meta.palette_colors} colors")
    row("Alpha", "yes" if meta.has_alpha else "no")
    if meta.is_progressive is not None:
        row("Progressive", "yes" if meta.is_progressive else "no")
    if meta.is_interlaced is not None:
        row("Interlaced", "yes" if meta.is_interlaced else "no")
    if meta.n_frames > 1:
        row("Frames", f"{meta.n_frames} (animated)")
    if meta.dpi is not None:
        row("DPI", f"{meta.dpi[0]:g} x {meta.dpi[1]:g}")
    row("ICC profile", meta.icc_profile_description
        or ("yes" if meta.has_icc_profile else "no"))

    lines.append("")
    formatted = format_exif(meta.exif)
    if formatted:
        titles = {'image': 'Image', 'camera': 'Camera', 'gps': 'GPS'}
        for section, tags in formatted.items():
            lines.append(f"EXIF / {titles.get(section, section.title())}:")
            for name, value in tags.items():
                lines.append(f"  {name + ':':<22}{value}")
            lines.append("")
    else:
        lines.append("EXIF: (none)")
        lines.append("")
    return "\n".join(lines)


def _parse_since(since: str, parser):
    """Validate a --since value (ISO 8601: YYYY-MM-DD or
    YYYY-MM-DDTHH:MM[:SS], local time) and return a datetime, or None.

    datetime.fromisoformat accepts a superset of ISO 8601 (week dates,
    fractional seconds, offsets); the value is accepted as given and any
    offset is converted to local time, so the comparison with the files'
    mtime (also local) is consistent.
    """
    if since is None:
        return None
    try:
        dt = datetime.datetime.fromisoformat(since.strip())
    except ValueError:
        parser.error(f"invalid --since date: '{since}'. Use ISO 8601: "
                      "YYYY-MM-DD or YYYY-MM-DDTHH:MM[:SS].")
    if dt.tzinfo is not None:
        dt = dt.astimezone().replace(tzinfo=None)
    return dt


def _read_from_list(list_path: str, parser) -> list:
    """Read a --from-list file: one path per line, blank lines skipped.

    A line may carry an alternative result name after a TAB character
    (``path<TAB>name``): the name replaces the file's stem for every naming
    option. Only the first TAB splits; extensions written in the name are
    ignored (the result extension follows the normal rules). Listed paths
    that do not exist are reported and skipped (the rest of the list is
    still processed) and counted, so the summary can report them and the
    exit code can signal them.

    The file is read as UTF-8 with BOM support (utf-8-sig): lists saved by
    PowerShell 5.1 or the Windows Notepad carry a BOM that would otherwise
    corrupt the first line.
    """
    if not os.path.isfile(list_path):
        parser.error(f"the list file was not found: {list_path}")
    paths = []
    missing = 0
    overrides = {}
    with open(list_path, 'r', encoding='utf-8-sig') as fh:
        for line in fh:
            entry = line.strip()
            if not entry:
                continue
            # path<TAB>name: split on the first TAB only; the name (when
            # given) is the alternative stem, extension ignored.
            path_part = entry.split('\t', 1)[0].strip()
            name_part = entry.split('\t', 1)[1].strip() \
                if '\t' in entry else None
            path_part = os.path.expanduser(path_part)
            if not os.path.exists(path_part):
                print(f"\nWarning: path not found, skipping: {path_part}\n",
                      file=sys.stderr)
                missing += 1
                continue
            paths.append(path_part)
            if name_part:
                overrides[os.path.realpath(path_part)] = name_part
    _read_from_list.missing = missing
    _read_from_list.overrides = overrides
    return paths


def get_args():
    desc = 'A command-line utility written in pure Python to reduce the file ' \
           'size of images. You must explicitly pass it a path to the image ' \
           'file or to the directory containing the image files to be ' \
           'processed.'
    epilog = "PLEASE NOTE: The operation is done DESTRUCTIVELY, " \
             "by replacing the original files with the processed ones. You " \
             "definitely should duplicate the original file or folder before " \
             "using this utility, in order to be able to recover any damaged " \
             "images that don't have the desired quality. When doing format " \
             "conversion, if a JPEG with the same name already exists, it " \
             "be replaced by the JPEG file resulting from that conversion."
    parser = _ArgumentParser(description=desc, epilog=epilog)

    path_help = 'The path to the image file or to the folder containing the ' \
                'images to be optimized. More than one path may be given. By ' \
                'default, it will try to process any images found in all of ' \
                'its subdirectories.'
    parser.add_argument('path', nargs="*", type=str, help=path_help)

    parser.add_argument('-v', '--version', action='store_true',
                        help="Check the version of this app and its environment.")

    sf_help = 'Display the list of image formats currently supported.'
    parser.add_argument('-s', '--supported', dest="supported_formats",
                        action='store_true', help=sf_help)

    info_help = 'Show metadata for a single image (format, mode, dimensions, ' \
                'alpha, palette, progressive/interlaced, frames, DPI, ICC ' \
                'profile and EXIF) and exit. Must be used on its own, with ' \
                'only the image path; it cannot be combined with any other ' \
                'option.'
    parser.add_argument('-i', '--info', action='store_true', help=info_help)

    parser.add_argument('-nr', '--no-recursion', action='store_true',
                        help="Don't recurse through subdirectories.")

    parser.add_argument('-wd', '--watch-directory', action='store_true',
                        help='Watch a directory continuously for new files and '
                             'optimize each one as soon as it has been '
                             'completely written (created, moved in or renamed '
                             'into place). Files written by the optimization '
                             'itself are not processed again.')

    jobs_help = 'The max. number of simultaneous jobs to run at a given time. ' \
                '0 (the default) means automatic: processes (CPUs + 1) on Linux ' \
                'with regular Python; threads on macOS (up to 64) and Windows ' \
                '(up to 32); one thread per CPU on free-threaded Python. When ' \
                'SSIM scores are computed, the automatic value is at most 8.'

    parser.add_argument('-jobs', dest="jobs",
                        type=int, default=0, help=jobs_help)

    only_summary_help = 'Show only the summary'
    parser.add_argument('--only-summary', action='store_true', help=only_summary_help)

    only_progress_help = 'Show only the current progress'
    parser.add_argument('--only-progress', action='store_true', help=only_progress_help)

    quiet_help = 'Quiet mode, output nothing'
    parser.add_argument('--quiet', action='store_true', help=quiet_help)

    proc_msg = 'Image processing options, grouped by function. The bracketed ' \
               'tag on each option shows which image formats it affects ' \
               '([ALL] means JPEG, PNG and WebP).'
    general_group = parser.add_argument_group(
        'Resizing and general options'.upper(), description=proc_msg)

    mw_help = 'The maximum width (in pixels).'
    general_group.add_argument('-mw', dest="max_width",
                               type=int, default=0,
                               help=_tagged('ALL', mw_help))

    mh_help = "The maximum height (in pixels). Any image that has a dimension " \
              "exceeding a specified value will be downsized as the first " \
              "optimization step. The resizing will not take effect if, " \
              "after the whole optimization process, the resulting file " \
              "size isn't any smaller than the original."
    general_group.add_argument('-mh', dest="max_height",
                               type=int, default=0,
                               help=_tagged('ALL', mh_help))

    general_group.add_argument('-g', '--grayscale', action='store_true',
                               help=_tagged('ALL', "Convert to grayscale."))

    nc_help = "Don't compare the original and resulting file sizes, and save " \
              "the new image anyway (useful, for instance, if you prefer to " \
              "have all images with the same color, size, or quality settings)."
    general_group.add_argument('-nc', '--no-comparison', action='store_true',
                               help=_tagged('ALL', nc_help))

    fm_help = 'For JPEG files, skips the automatic quality search and uses ' \
              'a fixed quality (-q, 80 if not given); for PNG files, skips the ' \
              'palette rebuild for palette (indexed) images. No effect on ' \
              'WebP files or on conversions to a different format.'
    general_group.add_argument('-fm', '--fast-mode', action='store_true',
                               help=_tagged('JPEG, PNG', fm_help))

    enc_group = parser.add_argument_group(
        'Quality and encoding options'.upper())

    q_help = 'Specify a fixed quality setting for JPEG files (an integer ' \
             'value, between 1 and 100). When optimizing JPEG files in place, ' \
             'a given -q is always used; without it, the quality is chosen ' \
             'automatically, except with -fm/--fast-mode, where 80 is used, ' \
             'and in conversions to JPEG/AVIF, which use 80.'
    enc_group.add_argument('-q', dest='quality',
                           type=int, help=_tagged('JPEG', q_help))

    wq_help = 'Quality setting for WebP files (an integer between 1 and 100). ' \
              'Defaults to 80. In lossless mode it controls the compression ' \
              'effort instead.'
    enc_group.add_argument('-wq', dest='webp_quality',
                           type=int, default=None,
                           help=_tagged('WebP', wq_help))

    wl_help = 'Encode WebP images in lossless mode.'
    enc_group.add_argument('-wl', '--webp-lossless', action='store_true',
                           help=_tagged('WebP', wl_help))

    wm_help = 'WebP compression method/effort (an integer between 0 and 6, ' \
              'where 6 is the slowest but usually gives the best ' \
              'compression). Defaults to 6.'
    enc_group.add_argument('-wm', dest='webp_method',
                           type=int, default=DEFAULT_WEBP_METHOD,
                           help=_tagged('WebP', wm_help))

    we_help = 'Keep the exact RGB colour of fully transparent pixels when ' \
              'encoding WebP (Pillow\'s "exact" option). By default the ' \
              'encoder replaces those colours with one that compresses ' \
              'better; with this option they are preserved, which matters ' \
              'for pixel-exact copies of images with transparency. Affects ' \
              'WebP encoding only (in place and conversions to WebP); ' \
              'files with many transparent pixels may end up slightly ' \
              'larger.'
    enc_group.add_argument('-we', '--webp-exact', action='store_true',
                           help=_tagged('WebP', we_help))

    ssim_help = 'Minimum acceptable SSIM (Structural Similarity Index) value ' \
                'between 0.0 and 1.0. If the optimized image scores below ' \
                'this threshold, it will be discarded and the original kept. ' \
                'The score measures the loss of the final encoding only: ' \
                'transforms (resizing, color reduction, grayscale) are ' \
                'applied before it is computed, so they do not lower it, ' \
                'and the threshold never changes the selected quality. ' \
                'Inert for PNG files that are not converted (their ' \
                'encoding is lossless, score always 1.0000). ' \
                'Recommended: 0.93-0.97 for in-place optimization ' \
                '(measured across 224 photos with the default encoder: ' \
                'scores 0.929-1.0, median 0.981; 0.95 rejects ~2%% of the ' \
                'files, 0.96 ~6%%, 0.97 ~18%%); 0.85-0.93 for conversion ' \
                '(0.95 rejects 16.6%% with -ca, 32.3%% with -ca -cf webp). ' \
                'For images with transparency, the score is computed over ' \
                'the background color (-bg/-hbg, white by default). ' \
                'Computing the score is slow on very large images.'
    enc_group.add_argument('-ssm', '--ssim-min', dest='ssim_min',
                           type=float, default=None,
                           help=_tagged('JPEG, WebP, convert', ssim_help))

    ssim_show_help = 'Show the SSIM score of each processed image in the ' \
                     'report. Requires scikit-image (without it, a warning ' \
                     'is shown once and no scores are displayed); the score ' \
                     'is shown automatically when --ssim-min is used.'
    enc_group.add_argument('--show-ssim', dest='show_ssim',
                           action='store_true', default=None,
                           help=_tagged('JPEG, WebP, convert', ssim_show_help))
    no_ssim_show_help = 'Do not show the SSIM score of optimized files in the ' \
                        'report. Files rejected because their score fell below ' \
                        'the --ssim-min threshold are still reported with the ' \
                        'score and the threshold, so they stay distinguishable ' \
                        'from files skipped for not being smaller.'
    enc_group.add_argument('--no-show-ssim', dest='show_ssim',
                           action='store_false',
                           help=_tagged('JPEG, WebP, convert', no_ssim_show_help))

    jqt_help = ("JPEG quantization tables: 'auto' (default: 'standard' for "
                "JPEG files already saved with the standard tables at about "
                "the quality used, so they are not compressed twice, or when "
                "the mozjpeg3 result scores below --ssim-min; 'mozjpeg3' "
                "otherwise), 'standard' (the tables used before "
                "2.2.0) or 'mozjpeg3' (mozjpeg's default table: smaller files "
                "at the same quality number; only the table, not the mozjpeg "
                "encoder).")
    enc_group.add_argument('-jt', '--jpeg-tables', dest='jpeg_tables',
                           choices=JPEG_TABLE_NAMES,
                           default='auto',
                           help=_tagged('JPEG, convert', jqt_help))

    color_group = parser.add_argument_group(
        'Color, transparency and metadata options'.upper())

    rc_help = "Reduce colors using an adaptive color palette. This option " \
              "can have a big impact both on file size and image quality."
    color_group.add_argument('-rc', "--reduce-colors", dest="reduce_colors",
                             action='store_true',
                             help=_tagged('PNG', rc_help))

    mc_help = "The maximum number of colors when reducing colors (-rc) " \
              "(an integer between 1 and 256). Defaults to 256. When -rc is " \
              "used on an image with transparent pixels, one palette entry is " \
              "reserved for fully transparent pixels and counts toward -mc."
    color_group.add_argument('-mc', dest="max_colors",
                             type=int, default=256,
                             help=_tagged('PNG', mc_help))

    rt_help = "Remove transparency (replaced with a background color, white " \
              "by default). WebP keeps its alpha channel unless this is set."
    color_group.add_argument('-rt', dest="remove_transparency",
                             action='store_true',
                             help=_tagged('PNG, WebP', rt_help))

    bg_help = "The background color to apply when removing transparency, " \
              "converting to JPEG, or computing SSIM. Specify 3 integer " \
              "values (Red, Green and Blue), between 0 and 255, separated by " \
              "spaces. (E.g.: '255 0 0' for red)."
    color_group.add_argument('-bg', dest="val", type=int, nargs=3,
                             help=_tagged('PNG, WebP', bg_help))

    hbg_help = "The background color in hexadecimal (HTML style) to use " \
               "when removing transparency, converting to JPEG, or computing " \
               "SSIM. E.g.: '00FF00' for green color."
    color_group.add_argument('-hbg', dest="hex_color", type=str,
                             help=_tagged('PNG, WebP', hbg_help))

    ke_help = "Keep image EXIF data (by default, it's discarded)."
    color_group.add_argument('-ke', '--keep-exif', action='store_true',
                             help=_tagged('JPEG, WebP', ke_help))

    conv_group = parser.add_argument_group(
        'Format conversion options'.upper())

    cb_help = "Convert big photographic PNG images (with a large number of " \
              "colors) to the output format set with --convert-to (JPEG by " \
              "default). An algorithm decides automatically whether the " \
              "conversion is worthwhile. Original files are kept alongside the " \
              "converted ones (unless -fd is used); existing files with the " \
              "target name will be replaced."
    conv_group.add_argument('-cb', "--convert-big", action='store_true',
                            help=_tagged('PNG', cb_help))

    ca_help = "Convert every image found, regardless of its source format, to " \
              "the output format set with --convert-to (JPEG by default). " \
              "Unless the size comparison is disabled (-nc), the converted " \
              "file is kept only when it turns out smaller. Original files are " \
              "kept alongside the converted ones (unless -fd is used)."
    conv_group.add_argument('-ca', "--convert-all", action='store_true',
                            help=_tagged('ALL', ca_help))

    ct_help = "Output format to convert to when -ca or -cb is used. The " \
              "available choices depend on the codecs compiled into the Pillow " \
              "build in use. Defaults to jpeg."
    conv_group.add_argument('-cf', '--convert-to', dest='convert_to',
                            choices=available_output_formats(),
                            default='jpeg',
                            help=_tagged('ALL', ct_help))

    ls_help = 'With -ca/-cb: skip the conversion for files whose mode cannot ' \
              'be encoded losslessly in the target (16-bit/32-bit samples ' \
              'into 8-bit targets, CMYK into non-JPEG targets). Those files ' \
              'are left exactly as they are and counted in the final summary.'
    conv_group.add_argument('-ls', '--lossless-strict', action='store_true',
                            help=_tagged('ALL', ls_help))

    fd_help = "Delete the original PNG file after a successful in-place " \
              "conversion. Cannot be combined with -od/--output-dir or --zip, " \
              "which keep the originals untouched."
    conv_group.add_argument('-fd', "--force-delete", action='store_true',
                            help=_tagged('PNG', fd_help))

    out_group = parser.add_argument_group('Output options'.upper())

    od_help = 'Write the processed images to this directory instead of ' \
              'replacing the originals in place. The source subdirectory ' \
              'structure is mirrored under it (use --flat to collapse ' \
              'everything into one level). The "only when smaller" rule still ' \
              'applies: originals that cannot be beaten are left untouched ' \
              '(they are not copied unless --full-set is used).'
    out_group.add_argument('-od', '--output-dir', dest='output_dir',
                           type=str, default=None, help=od_help)

    flat_help = 'Write all results directly into the output folder (-od, or ' \
                'the --zip archive), without mirroring the source ' \
                'subdirectory structure. Files with the same name coming from ' \
                'different sources are disambiguated automatically (_2, _3, ' \
                '...). Requires -od/--output-dir or --zip.'
    out_group.add_argument('--flat', action='store_true', help=flat_help)

    sn_help = 'Name the result files with sequential ' \
              'numbers (0001.png, 0002.jpg, ...), in the order the files are ' \
              'discovered. The number width follows the total number of files ' \
              'found. Requires -od/--output-dir or --zip; cannot be combined ' \
              'with -kn/--keep-numbers.'
    sn_group = out_group.add_mutually_exclusive_group()
    sn_group.add_argument('-sn', '--sequential-names', action='store_true',
                          help=sn_help)

    kn_help = 'Name each result file after the number ' \
              'groups found in its name (e.g. "Screenshot 2026-12-07 ' \
              '154332.png" -> "20261207154332.png"). Use -kn=all (the ' \
              'default) to concatenate every group, -kn=first or -kn=last to ' \
              'keep just one. Files without digits keep their name. Requires ' \
              '-od/--output-dir or --zip; cannot be combined with -sn/--sequential-' \
              'names. Use the -kn=VALUE form: with a space, -kn would swallow ' \
              'the next argument.'
    sn_group.add_argument('-kn', '--keep-numbers', dest='keep_numbers',
                          nargs='?', const='all',
                          choices=['all', 'first', 'last'], default=None,
                          metavar='SCOPE', help=kn_help)

    pre_help = 'Prepend this text to the name of every result file (the stem, ' \
               'before the extension). Works with the default -od mirroring, ' \
               'with --flat, -sn/--sequential-names and ' \
               '-kn/--keep-numbers.'
    out_group.add_argument('--prefix', type=str, default='', help=pre_help)

    suf_help = 'Append this text to the name of every result file (the stem, ' \
               'before the extension). Works with the default -od mirroring, ' \
               'with --flat, -sn/--sequential-names and ' \
               '-kn/--keep-numbers.'
    out_group.add_argument('--suffix', type=str, default='', help=suf_help)

    cu_help = 'Collect the complete set of files: with -od/--output-dir, the ' \
              'files that were not replaced by optimization (not smaller than ' \
              'the original, animated or unreadable) are also copied into the ' \
              'output directory. Copies keep the source filename (extension ' \
              'case follows the name: kept when reused, lowercased for new ' \
              'names), with the naming options applied to the stem, and are ' \
              'included in --zip. Without -od, --full-set works with ' \
              '--zip: the complete set goes into the archive. Requires ' \
              '-od/--output-dir or --zip.'
    out_group.add_argument('--full-set', action='store_true',
                           help=cu_help)

    zip_help = 'After the batch finishes, write all files that were written ' \
               'into this ZIP archive (stored, no compression). The originals ' \
               'are never touched: with -od the results go to the output ' \
               'directory and the archive mirrors its layout; without -od they ' \
               'go straight into the archive. Entry names follow the naming ' \
               'options (--flat, -sn, -kn, --prefix, --suffix). --full-set ' \
               'works with it alone. Skipped with a warning when nothing was ' \
               'written. The run is rejected before processing if the target ' \
               'file already exists, unless --overwrite is given.'
    out_group.add_argument('--zip', dest='zip_path', type=str, default=None,
                           help=zip_help)

    ow_help = 'Overwrite the --zip target when it already exists. Without ' \
              'this option, a run whose --zip target exists is rejected ' \
              'before processing.'
    out_group.add_argument('--overwrite', action='store_true',
                           help=ow_help)

    fl_help = 'Read the list of paths to process from this text file: one ' \
              'path per line; blank lines are skipped, paths that do not ' \
              'exist are reported and skipped (and counted in the final ' \
              'summary). A line may carry an alternative result name after ' \
              'a TAB character (path<TAB>name): the name replaces the ' \
              'file\'s stem for the naming options; extensions written in ' \
              'the name are ignored. The file is read as UTF-8 (a leading ' \
              'BOM is ignored). The paths given on the command line are ' \
              'processed first, in the order given.'
    out_group.add_argument('--from-list', dest='from_list', type=str,
                           default=None, help=fl_help)

    since_help = 'Process only the files whose last-modified time is newer ' \
                 'than the given date/time (ISO 8601: YYYY-MM-DD or ' \
                 'YYYY-MM-DDTHH:MM[:SS], local time). Useful for screenshot ' \
                 'folders: only the captures taken since a given moment are ' \
                 'optimized and/or included in the output. Batch runs only ' \
                 '(watch mode already processes just the files that arrive ' \
                 'while it runs).'
    out_group.add_argument('--since', dest='since', type=str, default=None,
                           metavar='DATE', help=since_help)

    parser._positionals.title = parser._positionals.title.upper()
    parser._optionals.title = parser._optionals.title.upper()

    args = parser.parse_args()

    if args.info:
        _handle_info(args, parser)  # prints metadata and exits

    recursive = not args.no_recursion
    quality = args.quality
    watch_dir = args.watch_directory

    if args.version:
        parser.exit(status=0, message=get_version_info())

    if args.supported_formats:
        parser.exit(status=0, message=get_formats())

    # F9: naming options and --flat need an output folder: -od, or the
    # --zip archive acting as one; --full-set needs somewhere to put the
    # complete set.
    if (args.sequential_names or args.keep_numbers or args.flat) and \
            not args.output_dir and not args.zip_path:
        parser.error("the naming options (-sn/--sequential-names, "
                     "-kn/--keep-numbers) and --flat require "
                     "-od/--output-dir or --zip")
    if args.full_set and not args.output_dir and not args.zip_path:
        parser.error("--full-set requires -od/--output-dir or --zip")
    if args.force_delete and (args.output_dir or args.zip_path):
        # -fd is an in-place cleanup (remove the source after a conversion
        # replaced it). Combined with -od or --zip the result already lives
        # outside the source tree, so deleting the originals would only lose
        # captures: reject the combination instead.
        parser.error("-fd/--force-delete deletes the original file in place; "
                     "it cannot be combined with -od/--output-dir or --zip, "
                     "which keep the originals untouched.")
    if args.zip_path and not args.watch_directory and \
            os.path.exists(args.zip_path) and not args.overwrite:
        parser.error(f"the zip archive already exists: {args.zip_path}. "
                     "Please choose a different filename, remove the "
                     "existing archive, or use --overwrite.")

    since_dt = _parse_since(args.since, parser)

    paths = [os.path.expanduser(p) for p in args.path]
    _read_from_list.missing = 0
    _read_from_list.overrides = {}
    if args.from_list:
        paths.extend(_read_from_list(args.from_list, parser))
    if paths:
        src_path = paths[0]
    else:
        msg = "\nPlease specify the path of the image or folder to process.\n\n"
        parser.exit(status=0, message=msg)
    extra_src_paths = tuple(paths[1:])

    if quality is not None:
        if quality > 100 or quality < 1:
            msg = "\nPlease specify an integer quality value between 1 and 100.\n\n"
            parser.exit(status=0, message=msg)

    if args.max_colors < 1 or args.max_colors > 256:
        msg = "\nPlease specify an integer number of colors between 1 and 256.\n\n"
        parser.exit(status=0, message=msg)

    if args.max_width < 0 or args.max_height < 0:
        msg = "\nPlease specify image dimensions as positive integers.\n\n"
        parser.exit(status=0, message=msg)

    if args.val and args.hex_color:
        msg = "\nBackground color should be entered only once.\n\n"
        parser.exit(status=0, message=msg)
    elif not args.val and not args.hex_color:
        # By default, apply a white background
        bg_color = (255, 255, 255)
    elif args.val:
        bg_color = tuple(args.val)
    else:
        # Check if hexadecimal is in the expected format
        if not re.search(r'(?:[0-9a-fA-F]{3}){1,2}$', args.hex_color):
            msg = "\nHexadecimal background color was not entered in the correct " \
                  "format. Please follow these examples:\n\nWhite: FFFFFF" \
                  "\nBlack: 000000\nPure Red: FF0000\n\n"
            parser.exit(status=0, message=msg)
        # convert hex to a tuple of integers (RGB)
        bg_color = tuple(
            int(args.hex_color[i:i + 2], 16) for i in (0, 2, 4))

    if min(bg_color) < 0 or max(bg_color) > 255:
        msg = "\nBackground color should be entered as a sequence of 3 " \
              "integer numbers between 0 and 255 (values for Red, Green and " \
              "Blue components) separated by spaces. For instance, for a " \
              "bright red you can use: '-bg 255 0 0' or '-hbg #FF0000'.\n\n"
        parser.exit(status=0, message=msg)

    webp_quality = args.webp_quality
    if webp_quality is None:
        webp_quality = DEFAULT_WEBP_QUALITY
    elif webp_quality > 100 or webp_quality < 1:
        msg = "\nPlease specify an integer WebP quality value between 1 and " \
              "100.\n\n"
        parser.exit(status=0, message=msg)

    if args.webp_method < 0 or args.webp_method > 6:
        msg = "\nPlease specify a WebP method (effort) between 0 and 6.\n\n"
        parser.exit(status=0, message=msg)

    if args.ssim_min is not None and (
            args.ssim_min != args.ssim_min  # NaN: it fails every comparison
            or args.ssim_min < 0.0 or args.ssim_min > 1.0):
        msg = ("\nPlease specify an SSIM threshold between 0.0 and 1.0 "
               f"(got {args.ssim_min}).\n\n")
        parser.exit(status=0, message=msg)

    # argparse already validates --convert-to against the formats available in
    # this Pillow build, so no extra codec check is needed here.
    convert_to = args.convert_to

    output_config = OutputConfiguration(args.only_summary, args.only_progress, args.quiet)
    return src_path, watch_dir, recursive, quality, args.remove_transparency, \
        args.reduce_colors, args.max_colors, args.max_width, args.max_height, \
        args.keep_exif, args.convert_all, args.convert_big, args.force_delete, \
        bg_color, args.grayscale, args.no_comparison, args.fast_mode, \
        args.jobs, output_config, convert_to, webp_quality, \
        args.webp_lossless, args.webp_method, args.ssim_min, args.show_ssim, \
        args.jpeg_tables, args.webp_exact, extra_src_paths, args.output_dir, \
        args.flat, args.sequential_names, args.keep_numbers, args.prefix, \
        args.suffix, args.zip_path, args.full_set, since_dt, \
        args.overwrite, _read_from_list.missing, \
        _read_from_list.overrides, args.lossless_strict
