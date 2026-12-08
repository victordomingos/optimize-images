# encoding: utf-8
"""Output naming for the F9 feature set: --output-dir naming modes
(mirror/flat/sequential/keep-numbers), prefix/suffix decoration, and
collision disambiguation. Pure logic, no filesystem access."""
import os
import re
from typing import List, Optional

# A digit group is a maximal run of digits; dots and colons between digits
# are time separators and are glued into the group (e.g. "22.58.37" -> "225837").
_DIGIT_GROUP_RE = re.compile(r'\d+(?:[.:]\d+)*')


def digit_groups(stem: str) -> List[str]:
    """Return the maximal digit runs of *stem*, in order of appearance.

    Dots/colons between digits glue the run into a single group.
    """
    return [m.group().replace('.', '').replace(':', '')
            for m in _DIGIT_GROUP_RE.finditer(stem)]


def keep_numbers_name(stem: str, scope: str) -> str:
    """Return the stem decorated according to the -kn scope.

    scope: 'all' concatenates every group, 'first' keeps the first group,
    'last' keeps the last group. Stems with no digits keep their stem.
    """
    groups = digit_groups(stem)
    if not groups:
        return stem
    if scope == 'first':
        return groups[0]
    if scope == 'last':
        return groups[-1]
    return ''.join(groups)


def reuses_source_name(sequential_names: bool, keep_numbers: Optional[str],
                       prefix: str, suffix: str) -> bool:
    """True when the naming options leave the source basename untouched.

    Default mirror mode reuses the source name, so its extension keeps the
    original case; any renaming (-sn, -kn, --prefix/--suffix) creates a new
    name, whose extension is lowercased.
    """
    return not (sequential_names or keep_numbers or prefix or suffix)


class OutputNamer:
    """Resolves the relative output path (under the output dir, or under the
    --zip archive root) for each discovered file, in discovery order.

    Naming modes (mutually exclusive where applicable):
    * default: mirror the source subdirectory structure;
    * flat: collapse to basenames;
    * sequential_names (-sn): zero-padded 1..N in discovery order;
    * keep_numbers (-kn[=all|first|last]): reuse digit groups from the stem.

    prefix/suffix decorate the stem in every mode. Collisions (same relative
    path reached from two sources) get _2, _3, ... in discovery order.
    """

    def __init__(self, output_dir: Optional[str], flat: bool,
                 sequential_names: bool,
                 keep_numbers: Optional[str], prefix: str, suffix: str,
                 total: int, stem_overrides: Optional[dict] = None):
        self.output_dir = output_dir
        self.flat = flat
        self.sequential_names = sequential_names
        self.keep_numbers = keep_numbers
        self.prefix = prefix
        self.suffix = suffix
        self.total = total
        # --from-list TAB names: realpath -> alternative stem. They replace
        # the source stem in the default and -kn modes; -sn ignores them
        # (the number is the name there). A key absent from the dict keeps
        # its source name.
        self._stem_overrides = stem_overrides or {}
        # Width of sequential numbers follows the discovered count.
        self._width = len(str(total)) if total > 0 else 1
        self._used: set = set()

    def name_for(self, index: int, source_root: str, src_path: str,
                  ext: str) -> str:
        """Return the POSIX-style relative path (no leading separator) under
        the output directory (or --zip archive root) for the file at
        *src_path* (discovery position *index*, 0-based). *ext* is the
        extension without the dot, in its ORIGINAL case as found on disk
        (may be empty for extension-less files).

        The naming scheme (-sn/-kn) decides the stem; --flat decides whether
        the source subdirectory structure is mirrored or collapsed.

        Extension case follows the name: a name that reuses the source
        basename (default mirror mode, no decoration) keeps the source's
        original extension case; any newly created name (-sn, -kn, or a
        --prefix/--suffix decoration) uses the lowercase extension.
        """
        if self.flat:
            directory = ''
        else:
            # Mirror the source layout relative to the source root.
            directory = os.path.dirname(os.path.relpath(src_path,
                                                        source_root))

        override = self._stem_overrides.get(os.path.realpath(src_path)) \
            if self._stem_overrides else None
        reuse_source_name = reuses_source_name(
            self.sequential_names, self.keep_numbers,
            self.prefix, self.suffix) and override is None
        if self.sequential_names:
            stem = '{:0{}d}'.format(index + 1, self._width)
        elif override is not None:
            # A --from-list TAB name replaces the stem entirely; it is a new
            # name, so the extension is lowercased (see below).
            stem = override
        elif self.keep_numbers:
            base = os.path.basename(src_path)
            stem_base = os.path.splitext(base)[0]
            stem = keep_numbers_name(stem_base, self.keep_numbers)
        else:
            stem = os.path.splitext(os.path.basename(src_path))[0]

        stem = self.prefix + stem + self.suffix

        # A reused name keeps the source's extension case; a new name is
        # lowercased so the extension always matches the result format.
        used_ext = ext if reuse_source_name else ext.lower()
        stem = self._disambiguate(directory, stem, used_ext)
        filename = stem + ('.' + used_ext if used_ext else '')
        return '/'.join(part for part in (directory, filename) if part)

    def _disambiguate(self, directory: str, stem: str, ext: str) -> str:
        """Append _2, _3, ... to *stem* until the relative path is unique."""
        candidate = stem
        n = 2
        while self._key(directory, candidate, ext) in self._used:
            candidate = '{}_{}'.format(stem, n)
            n += 1
        self._used.add(self._key(directory, candidate, ext))
        return candidate

    @staticmethod
    def _key(directory: str, stem: str, ext: str) -> str:
        filename = stem + ('.' + ext if ext else '')
        return '/'.join(part for part in (directory, filename) if part)


# Maps a source file extension to the canonical format name it implies,
# used to predict the output extension in build_tasks (extension proxy for
# the actual format; matches what search_images accepts).
_EXT_TO_CANON = {
    'jpg': 'jpeg', 'jpeg': 'jpeg', 'mpo': 'jpeg',
    'png': 'png', 'webp': 'webp', 'avif': 'avif',
    'jp2': 'jpeg2000', 'j2k': 'jpeg2000', 'jpf': 'jpeg2000',
    'jpx': 'jpeg2000', 'jpm': 'jpeg2000',
}


def predicted_extension(src_path: str, convert_all: bool, conv_big: bool,
                       convert_to: str) -> str:
    """Predict the extension (no dot) the result will have.

    Mirrors do_optimization._conversion_target: files that will be converted
    get the target format's main extension (lowercase); everything else keeps
    the source extension in its ORIGINAL case, so a reused name can preserve
    it. The caller (OutputNamer.name_for) decides whether to lowercase it.
    """
    from optimize_images.formats import FORMATS
    ext = os.path.splitext(src_path)[1][1:]
    target = (convert_to or 'jpeg').strip().lower()
    target = 'jpeg' if target == 'jpg' else target
    src_canon = _EXT_TO_CANON.get(ext.lower(), ext.lower())
    will_convert = convert_all or (
        conv_big and src_canon == 'png'
        and _is_big_png_photo_safe(src_path))
    if will_convert and src_canon != target:
        return FORMATS[target].extensions[0]
    return ext


def _is_big_png_photo_safe(src_path: str) -> bool:
    """is_big_png_photo that never raises on unreadable files."""
    try:
        from optimize_images.img_info import is_big_png_photo
        return is_big_png_photo(src_path)
    except Exception:
        return False