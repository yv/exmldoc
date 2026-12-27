# coding=utf-8
import io
import os
import tempfile
import unittest

import exmldoc
from exmldoc import exml2cqp
from exmldoc.__main__ import exml_lint_main
from exmldoc.tests.test_exml import sample_doc

another_doc = '''<?xml version="1.0" encoding="utf-8"?>
<exml-doc>
<schema>
<node name="sentence"></node>
</schema>
<body serialization="inline">
<text>
<sentence xml:id="s1">
<word xml:id="w1" form="Hallo"/><word xml:id="w2" form="Welt" pos="NN"/>
</sentence>
</text>
</body>
</exml-doc>
'''.encode('utf-8')


class TestMain(unittest.TestCase):
    def test_lint_rewrites_a_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            f_in = os.path.join(tmp, 'in.exml.xml')
            f_out = os.path.join(tmp, 'out.exml.xml')
            with open(f_in, 'wb') as f:
                f.write(sample_doc)
            exml_lint_main([f_in, f_out])
            with open(f_out, encoding='utf-8') as f:
                written = f.read()
            self.assertIn('<body serialization="inline">', written)
            doc = exmldoc.load(f_out)
            self.assertEqual(len(doc.words), 17)
            self.assertEqual(len(doc.get_objects_by_level('sentence')), 3)

    def test_lint_gzip_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            f_in = os.path.join(tmp, 'in.exml.xml')
            f_out = os.path.join(tmp, 'out.exml.xml.gz')
            with open(f_in, 'wb') as f:
                f.write(sample_doc)
            exml_lint_main([f_in, f_out])
            self.assertEqual(len(exmldoc.load(f_out).words), 17)

    def test_exml2cqp_main(self):
        with tempfile.TemporaryDirectory() as tmp:
            f_in = os.path.join(tmp, 'in.exml.xml')
            f_out = os.path.join(tmp, 'out.txt')
            with open(f_in, 'wb') as f:
                f.write(another_doc)
            exml2cqp.main(['-S', 'text', '-o', f_out, f_in])
            with open(f_out, encoding='utf-8') as f:
                lines = f.read().splitlines()
        self.assertTrue(lines[0].startswith('<text'))
        self.assertEqual(lines[1], '<s id="s1">')
        self.assertEqual(lines[2], 'Hallo\tNone\t_\tNone')
        self.assertEqual(lines[3], 'Welt\tNN\t_\tNone')

    def test_exml2cqp_process_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ('a.exml.xml', 'b.exml.xml'):
                with open(os.path.join(tmp, name), 'wb') as f:
                    f.write(another_doc)
            first = list(exml2cqp.process_directory(tmp))
            self.assertEqual([fname for fname, doc, reader in first],
                             ['a.exml.xml', 'b.exml.xml'])
            offsets = os.path.join(tmp, 'offsets.txt')
            with open(offsets, encoding='utf-8') as f:
                lines = f.read().splitlines()
            self.assertEqual(lines, ['a.exml.xml\t0', 'b.exml.xml\t2'])
            # a second run consumes offsets.txt instead of creating it
            second = list(exml2cqp.process_directory(tmp))
            self.assertEqual(len(second), 2)
            doc = exmldoc.make_syntax_doc(want_deps=True)
            reader = exmldoc.XMLCorpusReader(doc, io.BytesIO(another_doc))
            self.assertEqual(exml2cqp.skip_through(reader), 2)

    def test_registry_entry(self):
        import contextlib
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            exml2cqp.write_cqp_entry(['-d', 'mycorp'])
        text = out.getvalue()
        self.assertIn('ID   mycorp', text)
        self.assertIn('ATTRIBUTE deprel', text)
        self.assertIn('STRUCTURE s_id', text)


class TestReadHelpers(unittest.TestCase):
    def test_read_json_doc_from_path(self):
        doc = exmldoc.load(io.BytesIO(another_doc))
        with tempfile.TemporaryDirectory() as tmp:
            fname = os.path.join(tmp, 'doc.json')
            with open(fname, 'w', encoding='utf-8') as f:
                import json
                json.dump(doc.json_chunk(), f)
            doc2 = exmldoc.read_json_doc(fname)
        self.assertEqual(doc2.words, doc.words)

    def test_read_trees_exml(self):
        trees = list(exmldoc.read_trees_exml(io.BytesIO(another_doc)))
        self.assertEqual(len(trees), 1)
        self.assertEqual(trees[0].span, [0, 2])
        self.assertEqual([t.word for t in trees[0].terminals], ['Hallo', 'Welt'])
