# coding=utf-8
import io
import unittest

import exmldoc
from exmldoc.exml2cqp import ExportToCQP
from exmldoc.tests.test_exml import sample_doc

nested_doc = '''<?xml version="1.0" encoding="utf-8"?>
<exml-doc>
<schema>
<node name="a"></node>
<node name="b"></node>
</schema>
<body serialization="inline">
<text>
<a><b><word form="x"/></b></a>
<word form="y"/>
<a><b><word form="z"/><word form="w"/></b></a>
</text>
</body>
</exml-doc>
'''.encode('utf-8')

# a document whose sentence and two tree nodes all cover the same words:
# the node that is declared as the parent has to open first
coextensive_doc = '''<?xml version="1.0" encoding="utf-8"?>
<exml-doc>
<schema>
<node name="sentence" locality="text"></node>
<node name="node" locality="sentence">
<node-ref name="parent"/>
<enum-attr name="cat"><val name="S"/><val name="NP"/></enum-attr>
</node>
</schema>
<body serialization="inline">
<text>
<sentence xml:id="s1">
<node xml:id="n1" cat="S">
<node xml:id="n2" cat="NP" parent="n1"><word form="a" parent="n2"/><word form="b" parent="n2"/></node>
</node>
</sentence>
</text>
</body>
</exml-doc>
'''.encode('utf-8')


def events_of(doc, *args, **kw):
    return [(ev[0], ev[1] if ev[0] != 'terminal' else ev[1].word)
            for ev in doc.inline_events(*args, **kw)]


class TestInlineEvents(unittest.TestCase):
    def test_sample_is_balanced(self):
        doc = exmldoc.load(io.BytesIO(sample_doc))
        shape = events_of(doc)
        starts = [v for k, v in shape if k == 'start']
        ends = [v for k, v in shape if k == 'end']
        terminals = [v for k, v in shape if k == 'terminal']
        self.assertEqual(len(terminals), 17)
        self.assertEqual(sorted(starts), sorted(ends))
        # a markable never ends before it has started
        open_names = []
        for kind, name in shape:
            if kind == 'start':
                open_names.append(name)
            elif kind == 'end':
                self.assertEqual(open_names.pop(), name)
        self.assertEqual(open_names, [])

    def test_nesting_and_gaps(self):
        doc = exmldoc.load(io.BytesIO(nested_doc))
        shape = events_of(doc)
        self.assertEqual(shape[0], ('start', 'text'))
        self.assertEqual(shape[-1], ('end', 'text'))
        self.assertEqual([v for k, v in shape if k == 'terminal'],
                         ['x', 'y', 'z', 'w'])
        # every markable of the first part is closed before the word that
        # no markable starts on (this used to crash)
        x_at = shape.index(('terminal', 'x'))
        y_at = shape.index(('terminal', 'y'))
        self.assertTrue(all(k == 'start' for k, _ in shape[1:x_at]))
        self.assertTrue(all(k == 'end' for k, _ in shape[x_at + 1:y_at]))
        open_names = []
        for kind, name in shape:
            if kind == 'start':
                open_names.append(name)
            elif kind == 'end':
                self.assertEqual(open_names.pop(), name)
        self.assertEqual(open_names, [])

    def test_level_filter(self):
        doc = exmldoc.load(io.BytesIO(nested_doc))
        names = {v for k, v in events_of(doc, levels={'a'}) if k == 'start'}
        self.assertEqual(names, {'a'})

    def test_coextensive_markables_follow_the_parent_reference(self):
        doc = exmldoc.load(io.BytesIO(coextensive_doc))
        shape = events_of(doc)
        self.assertEqual(
            [(k, v) for k, v in shape if v in ('sentence', 'node')],
            [('start', 'sentence'), ('start', 'node'), ('start', 'node'),
             ('end', 'node'), ('end', 'node'), ('end', 'sentence')])
        # and the two nodes are the declared parent and its child
        ids = [v for k, v in shape if k == 'start' and v == 'node']
        self.assertEqual(len(ids), 2)
        buf = io.StringIO()
        doc.write_inline_xml(buf)
        self.assertLess(buf.getvalue().index('xml:id="n1"'),
                        buf.getvalue().index('xml:id="n2"'))

    def test_write_inline_xml_matches_the_events(self):
        doc = exmldoc.load(io.BytesIO(nested_doc))
        buf = io.StringIO()
        doc.write_inline_xml(buf)
        text = buf.getvalue()
        self.assertIn('<word xml:id=', text)
        self.assertIn('form="x"', text)
        self.assertNotIn("b'", text)
        self.assertEqual(text.count('<a '), 2)
        self.assertEqual(text.count('</a>'), 2)
        self.assertEqual(text.count('form="y"'), 1)


class TestStreamingReader(unittest.TestCase):
    def test_addNext_returns_one_text_at_a_time(self):
        doc = exmldoc.make_syntax_doc()
        reader = exmldoc.XMLCorpusReader(doc, io.BytesIO(sample_doc))
        stops = []
        while True:
            new_stop = reader.addNext()
            if new_stop is None:
                break
            stops.append(new_stop)
        self.assertEqual(stops, [17])
        self.assertTrue(reader.at_end)
        self.assertEqual(len(doc.get_objects_by_level('sentence')), 3)
        # the end of the stream is reported only once
        self.assertIsNone(reader.addNext())

    def test_clear_markables_frees_the_text(self):
        doc = exmldoc.make_syntax_doc()
        reader = exmldoc.XMLCorpusReader(doc, io.BytesIO(sample_doc))
        reader.addNext()
        self.assertEqual(len(doc.get_objects_by_level('sentence')), 3)
        doc.clear_markables(0, 17)
        self.assertEqual(len(doc.get_objects_by_level('sentence')), 0)
        self.assertEqual([w for w in doc.w_objs if w is not None], [])
        self.assertEqual(len(doc.words), 17)

    def test_writer_streams_and_clears(self):
        doc = exmldoc.make_syntax_doc()
        reader = exmldoc.XMLCorpusReader(doc, io.BytesIO(sample_doc))
        buf = io.StringIO()
        exmldoc.write_corpus_xml(doc, reader, buf)
        text = buf.getvalue()
        self.assertIn('<schema>', text)
        self.assertIn('<body serialization="inline">', text)
        self.assertEqual(text.count('<word'), 17)
        self.assertEqual(text.count('</sentence>'), 3)
        # the writer cleared the markables as it went
        self.assertEqual(len(doc.get_objects_by_level('sentence')), 0)

    def test_json_corpus_reader_returns_none_at_end(self):
        doc = exmldoc.make_syntax_doc()
        reader = exmldoc.JSONCorpusReader(doc, io.StringIO(''))
        self.assertIsNone(reader.addNext())


class TestCQPExport(unittest.TestCase):
    def test_write_cqp_columns_and_markup(self):
        doc = exmldoc.make_syntax_doc(want_deps=True)
        reader = exmldoc.XMLCorpusReader(doc, io.BytesIO(sample_doc))
        buf = io.StringIO()
        count = ExportToCQP([('-S', 'text')]).write_cqp(reader, buf)
        self.assertEqual(count, 17)
        lines = buf.getvalue().splitlines()
        self.assertTrue(lines[0].startswith('<text'))
        self.assertIn('<s', lines[1])
        self.assertEqual(lines[2].split('\t')[:2], ['This', 'None'])
        # 17 tokens, 3 sentences and one text, opened and closed
        self.assertEqual(len(lines), 17 + 3 + 1 + 3 + 1)
