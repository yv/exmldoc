"""Create CQP-style column output from an EXML file.

Usage:
    exml2cqp [-P att] [-S satt] [-o output.txt] inputfile.exml.xml
"""
import argparse
import pathlib
import sys

import exmldoc


class ExportToCQP:
    """Writes the tokens of a corpus as CQP columns (one token per line)."""

    def __init__(self, opts=None):
        self.p_atts = []
        self.s_atts = []
        self.want_deprels = False
        if opts is not None:
            # getopt-style (key, value) pairs, as the command line parser
            # used to hand them over
            for k, v in opts:
                if k == '-S':
                    self.s_atts.append(v)
                elif k == '-P':
                    self.p_atts.append(v)

    def write_cqp(self, reader, f_out=None):
        if f_out is None:
            f_out = sys.stdout
        count = 0
        level_map = {
            'sentence': ('s', None)
        }
        for s_att in self.s_atts:
            level_map[s_att] = (s_att, None)
        for ev in reader.inline_events(level_map):
            if ev[0] == 'start':
                # start of a structural attribute
                tag = ev[1]
                mapped_tag, write_fn = level_map[tag]
                attrs = ev[2]
                parts = []
                if write_fn is not None:
                    write_fn(tag, attrs)
                else:
                    for k, v in attrs:
                        if k == 'xml:id':
                            k = 'id'
                            # try to spot auto-generated IDs
                            if (v.startswith('__tmp_') or
                                    (v[0] == 'm' and len(v) == 7)):
                                continue
                        parts.append(f' {k}="{v}"')
                    print(f'<{mapped_tag}{"".join(parts)}>', file=f_out)
            elif ev[0] == 'end':
                # end of a structural attribute
                mapped_tag, write_fn = level_map[ev[1]]
                print(f'</{mapped_tag}>', file=f_out)
            elif ev[0] == 'terminal':
                n = ev[1]
                if not hasattr(n, 'lemma') or n.lemma is None:
                    lemma = '_'
                else:
                    lemma = n.lemma
                columns = [n.word, n.cat, lemma, n.morph]
                if self.want_deprels:
                    lbl = getattr(n, 'syn_label', '_')
                    if not hasattr(n, 'syn_parent') or n.syn_parent is None:
                        attach = 'ROOT'
                        lbl = 'ROOT'
                    else:
                        attach = '%+d' % (n.syn_parent.span[0] - n.span[0])
                    columns += [lbl, attach]
                print('\t'.join(str(x) for x in columns), file=f_out)
                count += 1
        return count


def usage():
    print(__doc__)


def skip_through(reader):
    """Read a document to the end; returns its number of tokens.

    :param reader: a corpus reader
    """
    while reader.addNext() is not None:
        pass
    return len(reader.doc.words)


def process_directory(dirname, create_doc=None):
    """Process a directory of EXML files, consuming or creating offsets.txt.

    :param dirname: the directory with the EXML files
    :param create_doc: factory for the document schemata to read into
    :return: an iterable of (fname, doc, reader) tuples
    """
    if create_doc is None:
        create_doc = lambda: exmldoc.make_syntax_doc(want_deps=True)
    dirname = pathlib.Path(dirname)
    offsets_fname = dirname / 'offsets.txt'
    all_exml_fnames = {str(p) for pattern in ('*.exml.xml', '*.exml.xml.gz')
                       for p in dirname.glob(pattern)}
    count_total = 0
    count_file = 0
    reader = None
    old_fname = '(START)'
    if offsets_fname.exists():
        with open(offsets_fname, encoding='utf-8') as f_offsets_in:
            for l in f_offsets_in:
                line = l.strip().split()
                fname = fname0 = line[0]
                if not fname.endswith(('.exml.xml', '.exml.xml.gz')):
                    fname = fname + '.exml.xml'
                if count_file is not None:
                    count_total += count_file
                    posn_offset = int(line[1])
                    if posn_offset != count_total:
                        print("ERROR: %s at position %d, should be %d" % (
                            fname, count_total, posn_offset), file=sys.stderr)
                        print("before: %s" % (old_fname,), file=sys.stderr)
                else:
                    count_total = int(line[1])
                f_path = str(dirname / fname)
                all_exml_fnames.discard(f_path)
                doc = create_doc()
                reader = exmldoc.XMLCorpusReader(doc, f_path)
                yield fname0, doc, reader
                if reader.at_end:
                    count_file = len(doc.w_objs)
                else:
                    count_file = None
                old_fname = fname
    if all_exml_fnames:
        if count_file is None:
            count_file = skip_through(reader)
        print("New exml", all_exml_fnames)
        with open(offsets_fname, 'a', encoding='utf-8') as f_offsets:
            for fname in sorted(all_exml_fnames):
                fname0 = pathlib.Path(fname).name
                count_total += count_file
                print("%s\t%s" % (fname0, count_total), file=f_offsets)
                doc = create_doc()
                reader = exmldoc.XMLCorpusReader(doc, fname)
                yield fname0, doc, reader
                if reader.at_end:
                    count_file = len(doc.w_objs)
                else:
                    count_file = skip_through(reader)


def _open_out(path):
    if path is None:
        return sys.stdout
    return open(path, 'w', encoding='utf-8', newline='\n')


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog='exml2cqp',
        description='Create CQP-style column output from EXML files.')
    parser.add_argument('input',
                        help='an EXML file (or .gz), or a directory of them')
    parser.add_argument('-P', dest='p_atts', action='append', default=[],
                        metavar='ATTR', help='p-attribute (the columns are fixed)')
    parser.add_argument('-S', dest='s_atts', action='append', default=[],
                        metavar='ATTR', help='structural attribute to output')
    parser.add_argument('-o', dest='output', metavar='FILE',
                        help='write to FILE instead of standard output')
    args = parser.parse_args(argv)
    opts = [('-S', s) for s in args.s_atts] + [('-P', p) for p in args.p_atts]
    app = ExportToCQP(opts)
    f_out = _open_out(args.output)
    try:
        if pathlib.Path(args.input).is_dir():
            for fname, doc, reader in process_directory(args.input):
                print("<doc id=%s>" % (fname,), file=f_out)
                app.write_cqp(reader, f_out)
                print("</doc>", file=f_out)
        else:
            doc = exmldoc.make_syntax_doc(want_deps=True)
            reader = exmldoc.XMLCorpusReader(doc, args.input)
            app.write_cqp(reader, f_out)
    finally:
        if f_out is not sys.stdout:
            f_out.close()
    return 0


def write_cqp_entry(argv=None):
    """Print the CQP registry entry for a corpus (canonical properties)."""
    if argv is None:
        argv = sys.argv[1:]
    parser = argparse.ArgumentParser(
        prog='exml2cqp-registry',
        description='Print the CQP registry entry for a corpus.')
    parser.add_argument('corpus', help='the name of the corpus')
    parser.add_argument('-d', dest='want_deprels', action='store_true',
                        help='also declare the dependency attributes')
    parser.add_argument('-c', dest='cqp_dir',
                        default='/export/local/yannick/cqp',
                        help='the CQP home directory')
    args = parser.parse_args(argv)
    env = {'cqp_dir': args.cqp_dir.rstrip('/'),
           'corpus': args.corpus.upper(),
           'corpus_lower': args.corpus.lower(),
           'want_deprels': args.want_deprels}
    print('''##
## registry entry for corpus %(corpus_lower)s
##

# long descriptive name for the corpus
NAME "%(corpus_lower)s"
# corpus ID (must be lowercase in registry!)
ID   %(corpus_lower)s
# path to binary data files
HOME %(cqp_dir)s/%(corpus_lower)s
# optional info file (displayed by "info;" command in CQP)
INFO %(cqp_dir)s/%(corpus_lower)s/.info

# corpus properties provide additional information about the corpus:
##:: charset  = "latin1" # change if your corpus uses different charset
##:: language = "??"     # insert ISO code for language (de, en, fr, ...)


##
## p-attributes (token annotations)
##

ATTRIBUTE word
ATTRIBUTE pos
ATTRIBUTE lemma
ATTRIBUTE morph
''' % env)
    if env['want_deprels']:
        print('''ATTRIBUTE deprel
ATTRIBUTE attach

''')
    print('''##
## s-attributes (structural markup)
##

# <s id=".."> ... </s>
# (no recursive embedding allowed)
STRUCTURE s                    # [annotations]
STRUCTURE s_id                 # [annotations]

# <text id=".."> ... </text>
# (no recursive embedding allowed)
STRUCTURE text                 # [annotations]
STRUCTURE text_id              # [annotations]
''')


if __name__ == '__main__':
    raise SystemExit(main())
