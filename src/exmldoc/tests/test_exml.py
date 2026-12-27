# coding=utf-8
import io
import os
import tempfile
import unittest

import exmldoc

sample_doc = '''<?xml version="1.0" encoding="utf-8"?>
<exml-doc>
<schema>
<node name="topic">
</node>
</schema>
<body serialization="inline">
<text>
<sentence>
<topic>
<word form="This"/>
<word form="is"/>
<word form="a"/>
</topic>
<word form="sentence"/>
<word form="."/>
</sentence>
<topic>
<sentence>
<word form="No"/>
<word form="object"/>
<word form="has"/>
<word form="an"/>
<word form="ID"/>
<word form="."/>
</sentence>
<sentence>
<word form="Ümläüts"/>
<word form="and"/>
<word form="&#8220;non&#8221;-ISO"/>
<word form="(╯°□°）╯︵┻━┻"/>
<word form="work"/>
<word form="."/>
</sentence>
</topic>
</text>
</body>
</exml-doc>
'''.encode('utf-8')

sample_text_unicode = 'This is a sentence . No object has an ID . Ümläüts and “non”-ISO (╯°□°）╯︵┻━┻ work .'
sample_text_latin = 'This is a sentence . No object has an ID . Ümläüts and "non"-ISO (+°#°)+(+-+ work .'
sample_text_ascii = b'This is a sentence . No object has an ID . Umlauts and "non"-ISO (+deg#deg)+(+-+ work .'


def load_sample(encoding=None, **kw):
    return exmldoc.load(io.BytesIO(sample_doc), encoding=encoding, **kw)


class TestEXML(unittest.TestCase):
    def test_general(self):
        doc = exmldoc.load(io.BytesIO(sample_doc))
        self.assertEqual(
            len(doc), 17,
            'length should be number of words')
        self.assertEqual(
            len(doc.get_objects_by_class(exmldoc.tree.Tree)), 3,
            'should read three sentences objects')
        self.assertEqual(
            len(doc.get_objects_by_level('sentence')), 3,
            'should read three sentence markables')
        self.assertEqual(
            len(doc.get_objects_by_level('text')), 1,
            'should read one text markable')
        self.assertEqual(
            len(doc.get_objects_by_level('topic')), 2,
            'should read two topic markables')

    def test_ranges(self):
        doc = load_sample()
        sentences = doc.get_objects_by_class(exmldoc.tree.Tree)
        self.assertEqual([s.span for s in sentences],
                         [[0, 5], [5, 11], [11, 17]])
        self.assertEqual(
            len(doc.get_objects_by_level('sentence', 5, 11)), 1,
            'range queries should respect start and end')
        self.assertEqual(
            [t.word for t in doc.w_objs[5:11]],
            'No object has an ID .'.split())
        self.assertEqual(doc.w_objs[3].span, [3, 4],
                         'terminals should carry a complete span')
        # a word that is not covered by any markable must not confuse the
        # range queries (it used to crash inline_events)
        self.assertEqual(
            len(doc.get_objects_by_level('topic', 3, 4)), 0)

    def test_load_from_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            fname = os.path.join(tmp, 'sample.exml.xml')
            with open(fname, 'wb') as f:
                f.write(sample_doc)
            doc = exmldoc.load(fname)
        self.assertEqual(len(doc), 17)

    def test_unicode(self):
        doc = load_sample()
        self.assertEqual(
            doc.words,
            sample_text_unicode.split(),
            'unicode mode should produce unicode words')
        self.assertEqual(
            [term.word for term in doc.w_objs],
            sample_text_unicode.split(),
            'unicode mode should produce unicode term.words')

    def test_utf8(self):
        doc = load_sample(encoding='utf-8')
        self.assertEqual(
            doc.words,
            sample_text_unicode.encode('utf-8').split(),
            'utf-8 mode should produce utf-8 word forms')
        self.assertEqual(
            [term.word for term in doc.w_objs],
            sample_text_unicode.encode('utf-8').split(),
            'utf-8 mode should produce utf-8 term.words')

    def test_latin1(self):
        doc = load_sample(encoding='latin1')
        self.assertEqual(
            doc.words,
            sample_text_latin.encode('ISO-8859-15', 'ignore').split(),
            'latin1 mode should produce latin1 word forms')
        self.assertEqual(
            [term.word for term in doc.w_objs],
            sample_text_latin.encode('ISO-8859-15', 'ignore').split(),
            'latin1 mode should produce latin1 term.words')

    def test_ascii(self):
        doc = load_sample(encoding='ascii')
        self.assertEqual(
            doc.words,
            sample_text_ascii.split(),
            'ascii mode should produce ascii word forms')
        self.assertEqual(
            [term.word for term in doc.w_objs],
            sample_text_ascii.split(),
            'ascii mode should produce ascii term.words')
