"""Write EXML files as CoNLL-U (https://universaldependencies.org/format.html).

Usage:
    exml2conll [-o FILE] input.exml.xml
    exml2conll [-o OUTDIR] dir-with-exml-files

Every sentence becomes a ``# sent_id`` / ``# text`` comment pair and one line
per token with the ten CoNLL-U columns.  ``FORM``, ``LEMMA`` and ``UPOS`` come
from the ``form``, ``lemma`` and ``pos`` attributes, ``FEATS`` from ``morph``
and, with dependencies (the default), ``HEAD``/``DEPREL`` from the ``dephead``
and ``deprel`` attributes of the word level.
"""
import argparse
import pathlib
import sys

import exmldoc

#: CoNLL-U spells "no value" as an underscore
EMPTY = '_'

#: file name endings that mark an EXML file
EXML_SUFFIXES = ('.exml.xml.gz', '.exml.xml')


def _field(value):
    """Render an attribute as one CoNLL-U column."""
    if value is None:
        return EMPTY
    text = str(value).strip()
    if not text:
        return EMPTY
    return text.replace('\t', ' ').replace('\n', ' ')


class ExportToCoNLL:
    """Writes the sentences of an EXML corpus as CoNLL-U."""

    def __init__(self, want_deps=True, opts=None):
        """
        :param want_deps: write HEAD and DEPREL (``False`` writes ``_``)
        :param opts: getopt-style (option, value) pairs, as the command line
            used to hand them over; only ``--no-deps`` / ``-d`` are honoured
        """
        self.want_deps = want_deps
        if opts is not None:
            for k, v in opts:
                if k in ('-d', '--deps'):
                    self.want_deps = True
                elif k == '--no-deps':
                    self.want_deps = False

    def write_conll(self, fname, f_out=None, doc_id=None):
        """Write all sentences of *fname* (a path or open file) as CoNLL-U.

        :return: the number of tokens written
        """
        if f_out is None:
            f_out = sys.stdout
        if doc_id is not None:
            print(f'# newdoc id = {doc_id}', file=f_out)
        count = 0
        for tree in exmldoc.read_trees_exml(fname):
            count += self.write_sentence(tree, f_out)
        return count

    def write_sentence(self, tree, f_out):
        """Write one sentence (an object of :class:`exmldoc.tree.Tree`)."""
        terminals = list(tree.terminals)
        if not terminals:
            return 0
        sent_id = getattr(tree, 'xml_id', None) or getattr(tree, 'sent_no', None)
        print(f'# sent_id = {_field(sent_id)}', file=f_out)
        print('# text = %s' % (' '.join(_field(t.word) for t in terminals),),
              file=f_out)
        position = {token: i for i, token in enumerate(terminals, 1)}
        for i, token in enumerate(terminals, 1):
            head, label = self._dependency(token, position)
            print('\t'.join([
                str(i),
                _field(token.word),
                _field(getattr(token, 'lemma', None)),
                _field(getattr(token, 'cat', None)),
                EMPTY,                                     # XPOS
                _field(getattr(token, 'morph', None)),     # FEATS
                head,
                label,
                EMPTY,                                     # DEPS
                EMPTY,                                     # MISC
            ]), file=f_out)
        print(file=f_out)
        return len(terminals)

    def _dependency(self, token, position):
        """The HEAD and DEPREL columns of *token*."""
        if not self.want_deps:
            return EMPTY, EMPTY
        parent = getattr(token, 'syn_parent', None)
        if parent is None or parent not in position:
            # no governor (or one outside this sentence): the sentence root
            return '0', 'root'
        label = getattr(token, 'syn_label', None)
        return str(position[parent]), _field(label) if label else 'dep'


def _stem(path):
    """The file name without the EXML suffix (also the CoNLL-U document id)."""
    name = path.name
    for suffix in EXML_SUFFIXES:
        if name.endswith(suffix):
            return name[:-len(suffix)]
    return name


def _open_out(path):
    """Open *path* for UTF-8 text, or return standard output."""
    if path is None:
        return sys.stdout
    return open(path, 'w', encoding='utf-8', newline='\n')


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog='exml2conll',
        description='Write EXML files as CoNLL-U '
                    '(one .conllu file per EXML file).')
    parser.add_argument('input',
                        help='an EXML file (or .gz), or a directory of them')
    parser.add_argument('-o', '--output', metavar='PATH',
                        help='output file, or output directory for a '
                             'directory input (default: the input directory)')
    parser.add_argument('-d', '--deps', dest='want_deps', action='store_true',
                        default=True,
                        help='write HEAD and DEPREL from dephead/deprel '
                             '(the default)')
    parser.add_argument('--no-deps', dest='want_deps', action='store_false',
                        help='leave HEAD and DEPREL empty')
    args = parser.parse_args(argv)
    app = ExportToCoNLL(want_deps=args.want_deps)
    source = pathlib.Path(args.input)
    if source.is_dir():
        out_dir = pathlib.Path(args.output) if args.output else source
        out_dir.mkdir(parents=True, exist_ok=True)
        for f_path in sorted(p for suffix in EXML_SUFFIXES
                             for p in source.glob('*' + suffix)):
            stem = _stem(f_path)
            dest = out_dir / (stem + '.conllu')
            with open(dest, 'w', encoding='utf-8', newline='\n') as f_out:
                app.write_conll(f_path, f_out, doc_id=stem)
        return 0
    f_out = _open_out(args.output)
    try:
        app.write_conll(args.input, f_out)
    finally:
        if f_out is not sys.stdout:
            f_out.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
