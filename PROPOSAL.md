# Proposal: exmldoc on Python 3.12 → 3.15

**Status: implemented as `exmldoc` 2.0.0** (see §10 for the decisions taken and the small
departures from this text; the suite runs green on 3.12.12, 3.13.9 and 3.15.0a1, with and
without lxml).

Scope: make `exmldoc` work, install and ship on CPython 3.12.x and 3.15.x while keeping the
design that makes it useful: *a schema describes annotation levels; a `Document` holds the
in-memory objects plus a position index; a streaming reader turns EXML into that model and a
streaming serializer turns it back into XML or JSON*.

Baseline for "modern" is **3.12** (the lower bound). Nothing may require 3.13+. Where 3.15
behaves differently (UTF-8 mode, deprecated element truth-testing), the code must state its
intent explicitly so both versions behave identically.

---

## 1. The state of the package today (measured, not guessed)

`python3.12 -m unittest discover` on the checked-out tree: **import fails** (`isounidecode`
missing), and with the five third-party imports stubbed the suite still **fails 5 of 6 tests**.
Only `load()` + querying the loaded `Document` works; every serialization path is dead.
Concretely, on 3.12:

| # | Symptom | Where |
|---|---------|-------|
| 1 | Hard import error without 5 abandoned deps (`isounidecode`, `simplejson`, `sortedcontainers`, `msgpack-python`, `mock`) | `setup.py:10-16`, `__init__.py:13-18` |
| 2 | `islice = slice` in the py3 shim shadows `itertools.islice` → `TypeError: 'slice' object is not iterable` in every streaming loop | `__init__.py:39-40`, used at `1083, 1146, 1248, 1279, 1293` |
| 3 | `izip` is only imported in the *py2* branch → `NameError` for `izip` in `serialize_object`, `serialize_terminal`, `inline_events`, `write_inline_xml`, `json_chunk`, `json_insert` | `__init__.py:41-42`, used at `259, 713, 1083, ...` |
| 4 | `elem.getchildren()` removed in 3.9 → `AttributeError` in the reader (`process_schema`, `fill_attributes`) and in `addNext` | `__init__.py:1638, 1686, 1869, 1924, 1974, 1985` |
| 5 | `xml.etree.cElementTree` removed in 3.9 → `python -m exmldoc` cannot even import | `__main__.py:3`, `__init__.py:24` |
| 6 | `open_tag` writes `bytes` into a text stream (`escape(v.encode(encoding), ...)`) or formats bytes with `%s`, producing `<tnode name=b'"word"'>` | `__init__.py:452-464` |
| 7 | `Document.save()` opens `'wb'` and then `print()`s `str` → `TypeError` | `__init__.py:1218-1232` |
| 8 | `munge_json` returns a `map` object for lists → `json.dumps` fails as soon as a document has edges | `__init__.py:616-622` |
| 9 | `o_here = objs_by_start.get(i, ())` then `o_here.sort()` → `AttributeError: 'tuple' object has no attribute 'sort'` whenever a word has no markable starting on it (latent on py2 as well: `dict.get` never calls `__missing__`) | `__init__.py:1097-1104` |
| 10 | `wids.get_sym(...)` used in `make_span` / `replace_terminal` but `PythonAlphabet` has no `get_sym` | `alphabet.py`, `__init__.py:952, 1012-1020` |
| 11 | `raise StopIteration` inside the generator `topsort_levels_core` → `RuntimeError: generator raised StopIteration` (PEP 479) | `topsort.py:235` |
| 12 | `tree.py`: `cmp()` (gone since 3.0) in `determine_tokenspan_all`; `node_table.iteritems()`; `raise "Nodetable: ..."` (string exception) | `tree.py:99-100, 129, 133-134` |
| 13 | `is` compared with string literals → `SyntaxWarning` on every import (4×); planned to become a hard error | `__init__.py:156, 161, 202, 207` |
| 14 | `exml2conll.py` imports `exml` (does not exist) and calls `file()` | `exml2conll.py:16, 86` |
| 15 | `rad_util.py` (894 lines of 2007 RADLogic utilities, mostly py2 doctests) is imported for one function: `is_rotated` | `topsort.py:54` |
| 16 | Package metadata: py2 classifier, no `requires-python`, `setup.py test` (removed in setuptools 72), `.travis.yml` (py2.7/3.6/3.7), `__version__` in `__init__.py` != `setup.py`; stale `build/`, `dist/`, `.eggs/` in the working tree | `setup.py`, `.travis.yml` |

So this is not "port a py2 package"; the py2 compatibility layer is itself the main breakage.
That is good news: the removal list is long but mechanical.

---

## 2. Keep (the spirit / architecture)

These are the parts worth protecting, and every change below must leave them recognisable:

* **Declarative schemata**: `TextAttribute` / `EnumAttribute` / `RefAttribute` / `IDRefAttribute`,
  `MarkableSchema`, `TerminalSchema`, the edge classes (`SecondaryEdges`, `ReferenceEdges`,
  `SplitRefEdges`, `GenericEdges`, `ChildEdges`) and their `map_attr` / `unmap_attr` /
  `get_updown` protocol. This is what lets one in-memory model be written as EXML, read back,
  and mirrored to JSON without a second set of classes.
* **`Document` as the model**: `words`, `w_objs`, `object_by_id`, `word_ids`, `schema_by_class`,
  and the position index `markables_by_start` with `get_objects_by_class(cls, start, end)`
  range queries. This range-query-by-word-offset API is the reason this library is pleasant to
  use on big corpora; keep the signatures.
* **Streaming both ways**: `XMLCorpusReader.addNext()` + `clear_markables()` for constant-memory
  reading of one text at a time, and `Document.inline_events()` as the single SAX-like event
  source consumed by both the XML writer and the CQP exporter.
* **Two serializations of one model**: EXML inline XML and the line-per-text JSON chunk
  (`json_chunk` / `json_insert`) — cheap to keep, and they are what makes `exml2cqp` reusable.
* **Module-level helpers** `make_syntax_doc()`, `make_parts()`, `make_noderef()`,
  `add_tree_to_doc()`, `postprocess_doc()`: the TüBa-D/Z-specific glue that makes it a corpus
  library rather than an XML library.
* **`tree.py`'s node classes** (`Tree`, `NontermNode`, `TerminalNode`, `to_penn`, `to_full`) and
  the `xml_id` convention on objects.

---

## 3. Delete

Deleting is the biggest single win here; each item is either dead, broken, or a py2 leftover.

**3.1 py2 compatibility layer** (`__init__.py:9-42`, and the same preamble in
`tree.py:1`, `exml2cqp.py:9,19-20`, `exml2conll.py:9`, `__main__.py:1`, `topsort.py:37-53`):
`from __future__ import print_function/generators/absolute_import`, the
`sys.version_info` branch, `intern`/`xrange`/`unicode`/`islice`/`izip`, the `sets` fallback.
Replace uses with `str`, `range`, `zip`, `sys.intern`, `itertools.islice`. (This alone fixes
items 2, 3, 5, 11 of §1.)

**3.2 Three runtime dependencies out of five**:

* `simplejson` → stdlib `json` (same API, C-accelerated since 3.7; the repo only uses
  `load/loads/dumps`).
* `mock` → `unittest.mock` (it is only used by `tests/test_exml.py:3`).
* `isounidecode` → see §5.1; it is a 2017 transliteration table. Either vendor the ~2 kB of
  tables actually needed, or use stdlib `unicodedata` + `str.translate` (§5.1). Keep a thin
  `exmldoc.text` module so the rest of the code does not care.
* `sortedcontainers` → `SortedBag(SortedDict)` is the *only* use (`__init__.py:814-818`), for
  a dict keyed by `int` word offsets with range queries. Python `dict` preserves insertion
  order since 3.7; §5.2 replaces this with a 25-line `bisect` index, which is faster for this
  workload (keys are appended almost monotonically) and removes the `.iloc` gymnastics at
  `__init__.py:1023-1066, 1302-1315`.
* `msgpack-python` → the distribution has been renamed `msgpack` since 2016 and
  `binary.py` is half-written: `MsgpackReader` has no read methods, `objects_to_packed` writes
  `span_array[n+1]` instead of `span_array[n+i]` (`binary.py:46`), and nothing imports it.
  Proposal: **delete `binary.py`** unless someone has `.exml.msgpack` files; if they do, keep
  it as an optional extra `exmldoc[msgpack]`, rewrite it around `msgpack.packb/unpackb` of the
  same dict that `json_chunk` produces (which also fixes the two bugs), and add a round-trip
  test. Either way it must not be a hard dependency.

Result: **zero required runtime dependencies** (optional extra `lxml`). Install works offline,
on any 3.12–3.15.

**3.3 Dead or broken modules**:

* `exml2conll.py` (139 lines): imports a module named `exml` that never existed, `want_deprels`
  is never set, no entry point, no tests. Delete (its one useful idea — CoNLL-U output — is
  ~30 lines in `exml2cqp`'s style, if anyone wants it back).
* `rad_util.py` (894 lines): move `is_rotated` (10 lines) into `topsort.py`, delete the module.
  This also removes the MIT-licensed third-party blob from the tree (leaving only the LGPLv2.1
  `topsort` header, or drop the header too when the module is rewritten as §5.5).
* `topsort.py`'s `topsort_levels`, `topsort_levels_core`, `find_cycles`, `topsort_levels`-only
  doctests: nothing calls them (`__init__.py:30` imports only `topsort`). Keep `topsort()`
  (25 lines of Kahn) + `CycleError`, move its docstring examples into tests.
* Byte-code/docstring relics: `optparse` fallback, `# -*- coding: iso-8859-1 -*-` headers that
  no longer describe the files.
* Working-tree cruft: `build/`, `dist/`, `.eggs/`, `.idea/`, `.travis.yml`, `MANIFEST.in`
  (setuptools includes the package automatically from `pyproject.toml`).

---

## 4. Fix (correctness, smallest change)

Ordered by user-visible impact:

1. `getchildren()` → `for chld in elem:` (`__init__.py:1638, 1686, 1869, 1924, 1985`) and
   `not elem.getchildren()` → `len(elem) == 0` (`1974`). Do not use truth-testing on an
   `Element`: 3.15 deprecates it (`Pending removal in future versions`). Same for the
   `list(...)` you may be tempted to write — iterate, don't materialise.
2. `is` with literals → `==` (`156, 161, 202, 207`). Keep `sys.intern` on the constructor
   argument, it makes the comparison cheap.
3. `open_tag` (`447-464`): drop the `encoding` parameter and its byte-encoding branch. Write
   `str` only; let the stream's encoding do the work (`open(..., encoding='utf-8',
   errors='xmlcharrefreplace')` — `xmlcharrefreplace` reproduces exactly what the current
   code was reaching for with `quoteattr(v).encode('ascii', 'xmlcharrefreplace')`).
4. `Document.save()` (`1218-1232`): open text mode (`open(fname, 'w', encoding='utf-8',
   newline='\n')`, `gzip.open(fname, 'wt', encoding='utf-8')`), always pass `encoding=`.
   Explicit encoding is *required* for 3.12/3.15 parity, because 3.15 makes UTF-8 the default
   encoding independent of the locale (PEP 686) while 3.12 does not.
5. `unmunge_xml` byte modes (`661-673`) and `unidecode` in `unmunge_json` (`645-659`): keep the
   documented `encoding=` behaviour of `load()` (bytes out) because the test-suite and the
   TüBa-D/Z pipelines assert it, but implement it as `s.encode(encoding)` at the boundary
   instead of `unidecode(s, encoding)` — five lines, one meaning instead of two.
6. `munge_json` (`616-622`): return `[munge_json(x) for x in obj]`, not `map(...)`.
7. `markables_by_start.get(i, ())` (`1097, 1148`): see §5.2 — with the new index, range
   iteration yields keys and buckets, so the tuple-default bug (item 9 of §1) disappears.
8. `PythonAlphabet.get_sym` (`alphabet.py`): add `def get_sym(self, i): return self.int2obj[i]`
   (item 10), plus a test — `make_span` is used by every `span=` attribute.
9. Replace `assert` used as validation (`assert False, obj`, `assert len(vals) == 1`,
   `assert node_name == 'word'`, `check_nodes`) with real exceptions: `python -O` removes them,
   and these are the checks that protect the corpus reader. `tree.py:132-137`'s
   `raise "..."` becomes `raise ValueError(...)`; `check_nodetable` duplicates
   `check_node_table` — keep one.
10. Debug `print(..., file=sys.stderr)` in library code (`get_interfaces:886-894`,
    `read_trees_exml:1764-1772` prints once *per text*): replace with `logging.getLogger
    (__name__)`. The "warn once" machinery (`warn_undeclared`) becomes
    `@functools.lru_cache`-guarded `logger.warning` helpers — same behaviour, no global set.
11. `TEMP_ID` global (`__init__.py:51, 922-930`): make it `itertools.count(1)` *per Document*
    (`self._temp_ids = itertools.count(1)`). Faster than `global`+`+=`, and removes the only
    piece of module-level mutable state that would break under a free-threaded build
    (3.13t/3.14t/3.15t are supported targets for a pure-Python package like this).
    `warn_undeclared` is the other one; the lru_cache approach removes it as well.
12. `tree.py:99-100`: `children.sort(key=lambda n: n.start)` / `self.roots.sort(key=...)`.
13. `XMLCorpusReader.addNext` raises `StopIteration` from a plain method and `load()` loops on
    it; that is idiomatic-enough but now fragile next to generators. Change the contract to
    `addNext() -> int | None` (None = end of corpus) and keep a thin
    `XMLCorpusReader.__iter__` for convenience. Touch points: `load`, `write_corpus_xml`,
    `write_corpus_json`, `read_trees_exml`, `exml2cqp.skip_through`, JSONCorpusReader.

---

## 5. Adopt (things that are faster / easier on 3.12+)

**5.1 Text normalization without regex or `isounidecode`.** `normalize_string` does four
`re.sub` passes over every word form (`__init__.py:637-643`). A single `str.translate` with a
table built once (`{c: '-' for c in '\u2010...'}`) is one C-level pass and reads better. For
transliteration, stdlib `unicodedata.normalize('NFKD', s)` + dropping combining marks covers
Latin/Greek/Cyrillic; it is faster than the `isounidecode` table walk and needs no dependency.
Warning: the output differs from `isounidecode` for symbols — the test-suite pins
`(╯°□°）╯︵┻━┻` → `(+deg#deg)+(+-+` (`tests/test_exml.py:47`), which is a `Text::Unidecode`
table artefact. So either (a) switch and re-baseline the two transliteration expectations, or
(b) keep `isounidecode` as an optional extra with the stdlib path as fallback. My suggestion:
(a) with the *ASCII* test kept meaningful (assert "Umlauts", "non"-ISO), and cache:
`@lru_cache(maxsize=None)` on `normalize_string`/`unidecode` pays off a lot because word
forms repeat (this is what turns a 60 MB corpus pass from minutes into seconds).

**5.2 Replace `SortedBag`/`SortedDict` with a 25-line index.** The operations actually needed
are: `add(pos, level, obj)`, iterate keys in `[start, end)`, iterate all buckets, delete a range
of keys, `clear()`. Implementation: `self._buckets: dict[int, list]` plus
`self._sorted_keys: list[int]` + a dirty flag, refreshed lazily with `sorted(self._buckets)`
and queried with `bisect`. Buckets are appended in near-sorted order, so the lazy sort is
almost free and `get_objects_by_class(..., start, end)` never touches a third-party data
structure or its `.iloc`. Public API stays: `markables_by_start` keeps `bisect_left`, `get`,
`__getitem__`, `__setitem__`, iteration (so `binary.py` and any user code still work), and
`Document` gets `iter_markables(start, end)` which the three `get_objects_by_*` methods and the
serializers share instead of each re-deriving `bisect_left(...)` + `.iloc[idx]` (they currently
do, three times, in `1023-1066`).

**5.3 `OrderedDict` → `dict`.** Insertion-ordered since 3.7 and faster. `serialize_object`
(`241`), `serialize_terminal` (`695`), `schema_to_dict` (`binary.py:10`) build attribute
mappings whose order is the XML attribute order; a plain dict keeps that guarantee with less
machinery, and makes `json.dumps` output stable.

**5.4 f-strings everywhere.** The format `%` style is a fair share of this code's noise
(`'%s_%s' % (n, id(obj))`, `'__tmp_%d' % (TEMP_ID,)`, `'<%s%s>' % (mapped_tag, ''.join(parts))`).
3.12's PEP 701 f-strings allow nested quotes and backslashes, so nothing needs the old
interpolator. Keep `%` inside the few SQL-ish / printf-ish templates if any (there are none).

**5.5 Loop idiom in the streaming code.** Every `izip(xrange(start, end), islice(self.w_objs,
start, end))` (`1083, 1146, 1248, 1279, 1293`) is `enumerate(islice(self.w_objs, start, end),
start)`. Use `zip(..., strict=True)` where two sequences are paired and equal length is a
precondition (`1293`, `1299`) — that turns a silent truncation bug into `ValueError`.

**5.6 Fact: the XML reader/writer duplication is where the bugs came from.**
`inline_events` (`1069-1137`) and `write_inline_xml` (`1139-1217`) are 120 near-identical
lines; `__main__.py`'s `exml_lint_main` is a *third* copy of the streaming loop. Fold the
markable-ordering logic (`reorder_updown`, span/endpoint computation) into one generator:

```
for ev in doc.inline_events(start, end):   # ('start', name, attrs, edges) / ('terminal', obj) / ('end', name)
```
`write_inline_xml` becomes a 20-line consumer of that generator (`open_tag` / `'</%s>'`), and
`exml2cqp` already does exactly that. This is the single most valuable refactor in the list:
it deletes ~100 lines, kills item 9 of §1, and means one place to fix serialization from then
on. `__main__.py` then becomes a 25-line `python -m exmldoc in.exml.xml out.exml.xml` around
`XMLCorpusReader` + `write_corpus_xml` — no second streaming implementation to keep in sync.

**5.7 Argparse instead of optparse/getopt.** `__main__.py:2` uses `optparse`; `exml2cqp.py:191`
uses `getopt.gnu_getopt` with hand-rolled `-o` handling. Both still exist in 3.15 but are
soft-deprecated legacy APIs (their module-level `__version__` is already scheduled for removal
in 3.20). `argparse` gives `--help`, usage errors and `type=Path` for free; `glob` handling can
use `pathlib.Path.glob` (3.12 has `Path.walk` for the directory modes).

**5.8 `pathlib` / `os.fspath` at the boundaries.** `save(fname)`'s `fname.endswith('.gz')`,
the `os.path.join` chains in `exml2cqp.process_directory`, and `XMLCorpusReader(fname)` all
take paths;
accept `str | os.PathLike` via `os.fspath` and use `Path.suffix` for the `.gz`/`.zst` test.
That also makes the CLI and library agree on one thing: *encoding is passed explicitly, paths
are paths*.

**5.9 Type hints: only where they pay off.** Do not annotate the schema/edge
protocol (`map_attr(val, doc)` is deliberately duck-typed); do annotate the new small modules
(`exmldoc.text`, the markable index) and the public entry points (`load`, `save`,
`write_inline_xml`, `XMLCorpusReader.addNext`, `Document.get_objects_by_class`). 3.12 has
`X | Y`, `list[str]`, `tomllib`, `type` aliases (PEP 695) and `typing.override` — use plain
`X | Y` / `list[str]` rather than `typing.List`. No annotations on the version-sensitive
`from __future__` side. 3.14's deferred annotations (PEP 649/749) mean annotations will be
evaluated lazily; keep them importable-only (no runtime use of `__annotations__`, no forward
refs that need strings).

**5.10 Small stdlib wins worth taking.** `itertools.batched` (3.12) if chunked writing of
terminals is ever wanted; `functools.cache`; `enum.StrEnum` (3.11) for `get_kind()` results
(`'STRING'|'ENUM'|'REF'`) if you want them typed; `dataclasses` **not** for the node/markable
classes — they carry arbitrary attributes (`xml_id`, `span`, `lemma`, `anaphora_info`, `_auto_*`)
by design, and their serializers are `hasattr`-driven, so `__slots__`/dataclass would fight
the design; `Tree.__slots__` + `'__dict__'` (`tree.py:57-58`) is a no-op that can go.
Do **not** adopt `compression.zstd` (3.14+), `xml.is_valid_name` (3.15+), `frozendict` (3.15,
PEP 814), `copy.replace` / `warnings.deprecated` / `Path.full_match` (3.13+): they are all
above the 3.12 floor and would need version gates for no present gain.

---

## 6. Packaging, tests, CI

Replace `setup.py` with a `pyproject.toml` (PEP 621) and keep a 3-line `setup.py` shim only if
you still need `python setup.py` for an old pipeline — setuptools dropped `setup.py test`
in 72.0, so the current `test_suite='exmldoc.tests'` and `.travis.yml`'s `script:` line are
already dead.

```toml
[build-system]
requires = ["setuptools>=77"]
build-backend = "setuptools.build_meta"

[project]
name = "exmldoc"
version = "2.0.0"                     # see breaking changes below
requires-python = ">=3.12"
dependencies = []
[project.optional-dependencies]
lxml = ["lxml>=5"]
msgpack = ["msgpack>=1"]              # only if binary.py is kept
test = ["pytest>=8"]

[tool.setuptools]
package-dir = {"" = "py_src"}         # or move to src/exmldoc/ (recommended, one-time)

[project.scripts]
exml2cqp = "exmldoc.exml2cqp:main"

[tool.pytest.ini_options]
testpaths = ["py_src/exmldoc/tests"]
```

* `src/exmldoc/` instead of `py_src/exmldoc/` if you are happy to move files once: it is what
  every tool (and `pip install -e .` with a stale `exmldoc` importable from cwd, cf. the
  `build/lib/exmldoc` copy sitting in this tree) expects, and it makes "tests ran against the
  old copy" impossible.
* `__version__`: single source of truth. Either `version = "..."` in `pyproject.toml` and
  `importlib.metadata.version("exmldoc")` in `__init__.py`, or `dynamic = ["version"]` from
  `__init__.__version__`. Today `__init__.__version__ == "2014-07-08"` while `setup.py` says
  `1.0.10`.
* Tests: keep `unittest.TestCase` (it is the existing style and stdlib), run them under
  `pytest` for the nicer reporting/selection, and delete the `tests/__main__.py` discovery
  shim only if you also drop `python -m unittest`. Add the coverage the proposal depends on:
  * XML round-trip: `write_inline_xml` → `load` → same words/markables/spans (this is the test
    that would have caught items 6, 7, 9, 10 of §1);
  * JSON round-trip: `json_chunk` → `json.dumps` → `json_insert` → `postprocess_doc`;
  * `inline_events` with a word covered by *no* markable, and with coextensive/`locality`
    markables (exercises `reorder_updown` + `topsort`);
  * a document with edges (`secEdge`, `relation`) — the current fixtures have none, which is
    why `serialize_object`'s `izip` bug never showed up;
  * `PythonAlphabet.get_sym`, `TopSort` cycle, `make_span`, `normalize_string` table;
  * an optional `lxml` run of the same corpus, so the `have_lxml` branch is not dead code.
* `load()` currently must be monkeypatched (`tests/test_exml.py:52-54` patches
  `exmldoc.open`) to read a sample; accept a file object as well as a path
  (`load(io.BytesIO(sample_doc))`) and the tests need no `mock` at all. That is also a genuine
  feature: it lets callers stream from a zip/HTTP/tar member.
* CI: GitHub Actions matrix `3.12, 3.13, 3.14, 3.15` plus `3.15t` (free-threaded; allow-failure
  at first) × `{lxml, no-lxml}`; `-W error::SyntaxWarning` and
  `-W error::DeprecationWarning::exmldoc` so the next deprecation is a red build rather than a
  sentence in a changelog. Also run `python -m compileall` with `-X dev` or simply set
  `PYTHONDEVMODE=1`.

---

## 7. Breaking changes and how to number them

The proposal is deliberately *API-preserving* for the Python side: `load`, `save`,
`Document`, the schema classes, `get_objects_by_class`, `XMLCorpusReader.addNext`,
`inline_events`, `write_inline_xml`, `json_chunk/json_insert`, `make_syntax_doc`, `tree.*`
all keep their names and signatures. What does change:

| Change | Impact | Mitigation |
|---|---|---|
| py2 removed, `requires-python >= 3.12` | py2/3.6 users | state it; 1.0.x stays on PyPI |
| `islice`/`xrange`/`unicode`/`izip` names no longer exported from `exmldoc` | only if someone imported the shims (unlikely, they were private-ish) | nothing |
| `open_tag(f, name, items, indent)` loses the `encoding` argument | internal + any third party calling it | keep `encoding=None` as an ignored keyword for one release |
| `exml2conll`, `rad_util`, `binary` modules gone | nothing imports them inside the repo | say so in the changelog; `exml2cqp` is the supported tool |
| `unidecode` output for symbols changes (if §5.1a is chosen) | word forms for e.g. `(╯°□°）╯︵┻━┻` | re-baseline the two test expectations, note it in the changelog |
| `encoding=` on `load()` keeps returning `bytes` for non-UTF-8, but is implemented as plain `.encode()` | `Umlauts` instead of whatever `isounidecode` produced for latin1 | this is the point: same encoding, one implementation |
| `markables_by_start` is no longer a `sortedcontainers.SortedDict` | code that used `.irange`/`.keys()` from sortedcontainers | protocol kept: `[]`, `get`, `bisect_left`, iter, `clear`; document the drop |
| `binary.py` dropped (if not kept) | `.exml.msgpack` consumers | optional extra + rewrite, or delete |

Number it `2.0.0` (the 1.x line is unsupported on a current interpreter anyway), or
`1.1.0` if you prefer to keep the version monotone and treat the module removals as the only
break.

---

## 8. Order of work (and why this order)

1. **Unbreak on 3.12** (§3.1 + §4.1–4.2, 4.6–4.8): ~20 mechanical edits, no design change. Gate:
   the six existing tests pass with only `unittest.mock` and a `isounidecode` shim.
2. **Round-trip tests first** (§6): then §4.3–4.5 (open_tag/save/encoding) and §5.6 (one event
   generator) are verifiable rather than hopeful. Gate: XML and JSON round-trip tests green on
   3.12 and 3.15.
3. **Drop dependencies** (§3.2, §5.1–5.3): `json`, `unittest.mock`, the `bisect` index, the
   `str.translate` table. Gate: clean venv, `pip install -e .` with no network, suite green.
4. **Delete what is dead** (§3.3): `rad_util`, `exml2conll`, `binary`, doctest-only code, the
   `build/`/`dist/`/`.eggs/` leftovers. Gate: full-text grep for the deleted names.
5. **Packaging and CI** (§6): `pyproject.toml`, `src/` layout, version, GH Actions matrix with
   `-W error::SyntaxWarning`. Gate: build sdist+wheel, install into two interpreters, run tests
   from the *installed* wheel.
6. **Polish** (§5.4–5.5, 5.7–5.9, §4.10–4.12): f-strings, `argparse`, `pathlib`, logging,
   per-Document temp ids, hints on the public API, `__main__` rebuilt on the reader.

Rough size: steps 1–2 are half a day, 3–4 half a day, 5 an hour, 6 a day. After step 4 the
package is ~700 lines smaller and has no dependencies; after step 6 it has one serializer, one
reader loop, and a CI that will notice the next interpreter change.

## 9. Open questions for you

1. Is `binary.py` / the msgpack format still in use anywhere? (If yes: optional extra + test,
   if no: delete, and fix `span_array[n+i]` on the way out only if you keep it.)
2. Must `load(..., encoding=...)` keep returning `bytes` for latin1/ascii? The tests say yes;
   it is also the only way the current TüBa-D/Z importers get 8-bit word forms. I propose
   keeping it.
3. Is output-compatibility of transliteration (`isounidecode` tables vs `unicodedata`) with
   old corpora a hard requirement? If yes, keep `isounidecode` behind an extra; if no, take
   stdlib and re-baseline two test strings.
4. Do you want `py_src/` kept (minimal diff) or renamed to `src/` (conventional, removes a
   whole class of "tests passed against build/lib" accidents)?
5. Is `lxml` worth keeping as the default parser where installed? The current fallback
   (`xml.etree.ElementTree`, the C accelerator) plus `elem.clear()` is the same speed for
   well-formed files; `lxml`'s real value here is `recover=True` on broken EXML. Keep as extra,
   don't require.

---

## 10. What was implemented, and the decisions taken

Layout is `src/exmldoc/` (the old `py_src/` renamed, as proposed in §9.4). New modules:
`exmldoc/text.py` (normalization/transliteration) and `exmldoc/index.py` (`MarkableIndex`).
Type hints (§5.9) are not added yet; the public API is annotated in docstrings only.
54 tests, no third-party test or runtime dependency.

Answers to the open questions:

1. **`binary.py`** was deleted, together with `exml2conll.py` and `rad_util.py`. Nothing imported
   them; `topsort.py` is now 60 lines (`topsort` + `CycleError`) and uses no `is_rotated`.
2. **`load(..., encoding=...)` still returns `bytes`** for a given encoding, and `str` for
   `encoding=None` (the default, also the new default of `XMLCorpusReader`). The 8-bit mode is
   now implemented as `unidecode(normalize_string(s), encoding).encode(encoding)` instead of a
   second `unidecode` codepath, so there is exactly one place that knows about encodings.
3. **Transliteration** is stdlib: `str.translate` for dashes/quotes/bullets, NFKD + combining
   marks for letters, plus a 14-entry look-alike table for symbols. It reproduces the old
   `isounidecode` output for the existing test strings **exactly** (`Umlauts`,
   `(+deg#deg)+(+-+`, and `Ümläüts` kept in latin1), so no expectation had to be re-baselined.
   Cache: `lru_cache` on `normalize_string` (200k entries) and per (char, encoding).
4. **`py_src/` → `src/`** happened; `pyproject.toml` (PEP 621, setuptools, dynamic version from
   `exmldoc.__version__`), `[project.scripts]` for `exml2cqp` and `exml2cqp-registry`,
   optional extras `lxml` and `test`. `setup.py`, `MANIFEST.in`, `.travis.yml`, `build/`,
   `dist/`, `.eggs/` are gone; CI is `.github/workflows/test.yml` (3.12–3.15 + 3.15t, stdlib and
   lxml, `PYTHONWARNINGS=error::SyntaxWarning,error::DeprecationWarning::exmldoc`).
5. **`lxml` stays optional.** `have_lxml` still selects `etree.iterparse(..., recover=True)`;
   the stdlib path is the default and the CI matrix runs both.

Notable departures from the proposal text, all in the direction of "one place does it":

* **`addNext()` returns the new stop, not the previous one** (`None` at the end of the
  document). The old contract returned the position *before* the text it had just read, which
  made every caller loop one iteration too far and forced `write_corpus_json` to print a
  trailing empty chunk. Loop conditions changed accordingly (`while reader.addNext() is not
  None`), and `JSONCorpusReader` follows the same contract.
* **`json_insert` now auto-creates a level** (a `GenericMarkable` schema) for a level name it
  does not know, exactly as `process_schema` does for XML, so XML and JSON are symmetric.
  `munge_json`/`unmunge_json` are lossless for strings (no transliteration on the JSON path);
  the JSON round trip preserves word forms verbatim.
* `XMLCorpusReader` accepts a path or an open binary file, and closes what it opened (`close()`,
  context manager, `__del__`) — `load()` takes a path or a file object, which is also how the
  tests stopped needing `mock`.
* `inspect`-able helpers: `Document.markables_starting_here(pos, levels)` was split out of
  `inline_events`, and `markables_by_start` is a `MarkableIndex` that keeps the old dict
  protocol (`[]`, `get`, `bisect_left`, iteration, `clear`) plus `add`, `keys_between`,
  `iter_buckets`, `delete_range`.
* `write_inline_xml` now passes `force_ids` to terminals as well (it never did), closing
  indentation is consistent (the old trailing-`</tag>` loop wrote one space fewer), and
  `open_tag`/`describe_schema`/`write_inline_xml`/`write_corpus_xml` keep an `encoding=`
  keyword that is accepted and ignored (output is `str`; the XML declaration follows the
  stream's encoding).
* `exml2cqp` keeps `ExportToCQP(opts)` (getopt-style pairs) for compatibility; `main()` and
  `write_cqp_entry()` use `argparse`. `exml_lint_main()` is now 20 lines on top of
  `XMLCorpusReader` + `write_corpus_xml` instead of a third streaming implementation.
* **`exml2conll` came back** as a working module (asked for in review): the old file imported
  a module `exml` that never existed and wrote a four-column pseudo-CoNLL, so the format was
  rebuilt on `read_trees_exml()` as proper CoNLL-U with `# sent_id` / `# text`, ten columns,
  HEAD/DEPREL from `dephead`/`deprel` and a `--no-deps` switch; `exml2conll` is a console
  script and a directory input yields one `<name>.conllu` per `<name>.exml.xml`. Terminal
  spans now also get their end position (`[start, None]` was left over from the streaming
  reader).
* `assert` used as input validation became `ValueError` (reader, JSON insert, `add_terminal`,
  `replace_terminal`, `check_roots`/`check_nodes`, `check_node_table`, `postprocess_doc`,
  `process_schema`, `check_interface`, edge `set_edges`). Internal invariants (one stack check
  in `inline_events`, the word-id check in `json_insert`) stay `assert`.
* `Document._temp_ids` is an `itertools.count(1)` per document (the module-level `TEMP_ID`
  global is gone), `_warn_once` is an `lru_cache` wrapper around `logging.warning` (the
  `warn_undeclared` set is gone), and `read_trees_exml`/`get_interfaces` log instead of
  printing to stderr.
* Verified on the 3.15 alpha: no `SyntaxWarning`, no `DeprecationWarning` from the package, no
  `ResourceWarning` under `PYTHONDEVMODE=1`. `pytest` 8 itself does not yet run on 3.15.0a1
  (`_pytest._io.pprint` references `frozendict`), so the 3.15 run uses the stdlib `unittest`
  runner; CI does the same for that entry.

Known, deliberate limitations: the JSON chunk is still one line per *text* (a `JSONCorpusReader`
reads exactly what `write_corpus_json` wrote); `Document.postprocess_doc` still assumes the
TüBa-D/Z shape (nodes have children, terminals have a parent node); and the ordering of
*coextensive* markables on levels that declare no up/down/local relationship follows their
registration order, as before — only declared relationships (`parent` refs, `locality`) are
resolved by `topsort`.
