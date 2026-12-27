"""Rewrite an EXML file in normal form: ``python -m exmldoc IN OUT``.

This also shows how to stream a large document: the reader hands out one
text at a time and the writer forgets each text once it has been written,
so memory use does not depend on the size of the corpus.
"""
import argparse
import gzip

from exmldoc import XMLCorpusReader, make_syntax_doc, write_corpus_xml


def exml_lint_main(argv=None):
    parser = argparse.ArgumentParser(
        prog='python -m exmldoc',
        description='Read an EXML file and write it back in normal form.')
    parser.add_argument('input', help='EXML input file (may be .gz)')
    parser.add_argument('output', help='EXML output file (may be .gz)')
    parser.add_argument('-e', '--encoding', default=None,
                        help='encoding in which word forms are kept '
                             '(default: str)')
    args = parser.parse_args(argv)

    doc = make_syntax_doc()
    reader = XMLCorpusReader(doc, args.input, args.encoding)
    if args.output.endswith('.gz'):
        f_out = gzip.open(args.output, 'wt', encoding='utf-8', newline='\n')
    else:
        f_out = open(args.output, 'w', encoding='utf-8', newline='\n')
    with f_out:
        write_corpus_xml(doc, reader, f_out)
    return 0


main = exml_lint_main


if __name__ == '__main__':
    raise SystemExit(exml_lint_main())
