# coding=utf-8
import io
import os
import tempfile
import unittest

from exmldoc import exml2conll
from exmldoc.exml2conll import ExportToCoNLL

dep_doc = '''<?xml version="1.0" encoding="utf-8"?>
<exml-doc>
<schema>
<tnode name="word">
  <text-attr name="form"/>
  <enum-attr name="pos"/>
  <enum-attr name="morph"/>
  <text-attr name="lemma"/>
  <node-ref name="dephead"/>
  <enum-attr name="deprel"/>
</tnode>
<node name="sentence"></node>
</schema>
<body serialization="inline">
<text>
<sentence xml:id="s1">
<word xml:id="w1" form="Der" pos="ART" lemma="der" deprel="ROOT"/>
<word xml:id="w2" form="Hund" pos="NN" lemma="Hund" dephead="w1" deprel="SB"/>
<word xml:id="w3" form="bellt" pos="VVFIN" morph="3sg" lemma="bellen" dephead="w1" deprel="MO"/>
</sentence>
<sentence xml:id="s2">
<word xml:id="w4" form="Er" pos="PPER" lemma="er" deprel="ROOT"/>
<word xml:id="w5" form="schläft" pos="VVFIN" lemma="schlafen" dephead="w4" deprel="SB"/>
</sentence>
</text>
</body>
</exml-doc>
'''.encode('utf-8')


def conll_of(source=dep_doc, **kw):
    out = io.StringIO()
    count = ExportToCoNLL(**kw).write_conll(io.BytesIO(source), out)
    return count, out.getvalue()


class TestCoNLLU(unittest.TestCase):
    def test_coonllu_columns(self):
        count, text = conll_of()
        self.assertEqual(count, 5)
        self.assertEqual(text.splitlines(), [
            '# sent_id = s1',
            '# text = Der Hund bellt',
            '1\tDer\tder\tART\t_\t_\t0\troot\t_\t_',
            '2\tHund\tHund\tNN\t_\t_\t1\tSB\t_\t_',
            '3\tbellt\tbellen\tVVFIN\t_\t3sg\t1\tMO\t_\t_',
            '',
            '# sent_id = s2',
            '# text = Er schläft',
            '1\tEr\ter\tPPER\t_\t_\t0\troot\t_\t_',
            '2\tschläft\tschlafen\tVVFIN\t_\t_\t1\tSB\t_\t_',
            '',
        ])

    def test_without_dependencies(self):
        count, text = conll_of(want_deps=False)
        self.assertEqual(count, 5)
        token_lines = [l for l in text.splitlines() if l and not l.startswith('#')]
        for line in token_lines:
            columns = line.split('\t')
            self.assertEqual(columns[6:8], ['_', '_'])

    def test_missing_attributes_become_underscores(self):
        doc = '''<?xml version="1.0" encoding="utf-8"?>
<exml-doc>
<schema>
<node name="sentence"></node>
</schema>
<body serialization="inline">
<text>
<sentence xml:id="s1">
<word xml:id="w1" form="Hallo"/>
</sentence>
</text>
</body>
</exml-doc>
'''.encode('utf-8')
        count, text = conll_of(doc)
        self.assertEqual(count, 1)
        line = [l for l in text.splitlines() if not l.startswith('#')][0]
        self.assertEqual(line.split('\t'),
                         ['1', 'Hallo', '_', '_', '_', '_', '0', 'root', '_', '_'])

    def test_document_id_comment(self):
        out = io.StringIO()
        ExportToCoNLL().write_conll(io.BytesIO(dep_doc), out, doc_id='sample')
        self.assertTrue(out.getvalue().startswith('# newdoc id = sample\n'))

    def test_getopt_style_options(self):
        app = ExportToCoNLL(opts=[('-d', 'x'), ('--no-deps', '')])
        self.assertFalse(app.want_deps)
        self.assertTrue(ExportToCoNLL(opts=[('--deps', '')]).want_deps)


class TestCoNLLCommandLine(unittest.TestCase):
    def test_single_file_to_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            f_in = os.path.join(tmp, 'in.exml.xml')
            f_out = os.path.join(tmp, 'out.conllu')
            with open(f_in, 'wb') as f:
                f.write(dep_doc)
            exml2conll.main(['-o', f_out, f_in])
            with open(f_out, encoding='utf-8') as f:
                text = f.read()
        self.assertIn('# sent_id = s1', text)
        self.assertEqual(text.count('# sent_id'), 2)
        self.assertNotIn('newdoc id', text)

    def test_no_deps_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            f_in = os.path.join(tmp, 'in.exml.xml')
            f_out = os.path.join(tmp, 'out.conllu')
            with open(f_in, 'wb') as f:
                f.write(dep_doc)
            exml2conll.main(['--no-deps', '-o', f_out, f_in])
            with open(f_out, encoding='utf-8') as f:
                text = f.read()
        self.assertNotIn('\tsb\t', text.lower())

    def test_directory_writes_one_file_per_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ('a.exml.xml', 'b.exml.xml'):
                with open(os.path.join(tmp, name), 'wb') as f:
                    f.write(dep_doc)
            out_dir = os.path.join(tmp, 'conllu')
            exml2conll.main(['-o', out_dir, tmp])
            self.assertEqual(sorted(os.listdir(out_dir)), ['a.conllu', 'b.conllu'])
            with open(os.path.join(out_dir, 'a.conllu'), encoding='utf-8') as f:
                text = f.read()
        self.assertTrue(text.startswith('# newdoc id = a\n'))
        self.assertEqual(text.count('# sent_id'), 2)
