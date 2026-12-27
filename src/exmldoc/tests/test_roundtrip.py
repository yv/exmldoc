# coding=utf-8
import io
import json
import os
import tempfile
import unittest

import exmldoc
from exmldoc.tests.test_exml import sample_doc


class RoundTripMixin:
    def save_and_load(self, doc, suffix='.exml.xml'):
        with tempfile.TemporaryDirectory() as tmp:
            fname = os.path.join(tmp, 'doc' + suffix)
            doc.save(fname)
            if suffix.endswith('.gz'):
                written = ''
            else:
                with open(fname, encoding='utf-8') as f:
                    written = f.read()
            return exmldoc.load(fname), written


class TestXMLRoundTrip(unittest.TestCase, RoundTripMixin):
    def test_words_and_spans_survive_a_save(self):
        doc = exmldoc.load(io.BytesIO(sample_doc))
        doc2, written = self.save_and_load(doc)
        self.assertEqual(doc.words, doc2.words)
        for level in ('text', 'sentence', 'topic'):
            self.assertEqual(
                [o.span for o in doc.get_objects_by_level(level)],
                [o.span for o in doc2.get_objects_by_level(level)],
                'spans of level %s should survive a save/load round trip' % level)
        self.assertEqual(len(doc2.get_objects_by_class(exmldoc.tree.Tree)), 3)

    def test_the_file_is_well_formed_xml(self):
        doc = exmldoc.load(io.BytesIO(sample_doc))
        _, written = self.save_and_load(doc)
        self.assertTrue(written.startswith('<?xml version="1.0" encoding="UTF-8"?>'))
        # the declaration and the attribute quoting used to be broken
        # (bytes reprs in the output)
        self.assertNotIn("b'", written)
        self.assertNotIn('b"', written)
        import xml.etree.ElementTree as ET
        root = ET.fromstring(written)
        self.assertEqual(root.tag, 'exml-doc')

    def test_gzip(self):
        doc = exmldoc.load(io.BytesIO(sample_doc))
        doc2, _ = self.save_and_load(doc, suffix='.exml.xml.gz')
        self.assertEqual(doc.words, doc2.words)
        self.assertEqual(len(doc2.get_objects_by_level('sentence')), 3)

    def test_attributes_are_preserved(self):
        doc = exmldoc.load(io.BytesIO(sample_doc))
        doc.w_objs[0].cat = 'ART'
        doc.w_objs[0].lemma = 'this'
        doc.w_objs[0].morph = 'nom'
        doc2, _ = self.save_and_load(doc)
        self.assertEqual(doc2.w_objs[0].cat, 'ART')
        self.assertEqual(doc2.w_objs[0].lemma, 'this')
        self.assertEqual(doc2.w_objs[0].morph, 'nom')

    def test_secondary_edge(self):
        doc = exmldoc.load(io.BytesIO(sample_doc))
        doc.w_objs[1].secedge = [['sb', doc.w_objs[0]]]
        doc2, written = self.save_and_load(doc)
        self.assertIn('secEdge', written)
        secedge = doc2.w_objs[1].secedge
        self.assertEqual(len(secedge), 1)
        self.assertEqual(secedge[0][0], 'sb')
        self.assertIs(secedge[0][1], doc2.w_objs[0])

    def test_reference_edge(self):
        doc = exmldoc.load(io.BytesIO(sample_doc))
        doc.w_objs[0].anaphora_info = [
            'personal_pronoun', [doc.get_obj_id(doc.w_objs[2])]]
        doc2, _ = self.save_and_load(doc)
        info = doc2.w_objs[0].anaphora_info
        self.assertEqual(info[0], 'personal_pronoun')
        self.assertEqual(info[1], [doc2.w_objs[2].xml_id])

    def test_force_ids(self):
        doc = exmldoc.load(io.BytesIO(sample_doc))
        buf = io.StringIO()
        doc.write_inline_xml(buf, force_ids=False)
        self.assertIn('form="This"', buf.getvalue())
        self.assertNotIn('xml:id', buf.getvalue())


class TestJSONRoundTrip(unittest.TestCase):
    def test_chunk_round_trip(self):
        doc = exmldoc.load(io.BytesIO(sample_doc))
        chunk = json.loads(json.dumps(doc.json_chunk()))
        doc2 = exmldoc.make_syntax_doc()
        doc2.json_insert(chunk)
        exmldoc.postprocess_doc(doc2)
        self.assertEqual(doc.words, doc2.words)
        for level in ('text', 'sentence', 'topic'):
            self.assertEqual(
                [o.span for o in doc.get_objects_by_level(level)],
                [o.span for o in doc2.get_objects_by_level(level)])

    def test_write_corpus_json_and_read_it_back(self):
        doc = exmldoc.make_syntax_doc()
        reader = exmldoc.XMLCorpusReader(doc, io.BytesIO(sample_doc))
        buf = io.StringIO()
        exmldoc.write_corpus_json(doc, reader, buf)
        self.assertEqual(len(buf.getvalue().strip().splitlines()), 1)
        doc2 = exmldoc.make_syntax_doc()
        json_reader = exmldoc.JSONCorpusReader(doc2, io.StringIO(buf.getvalue()))
        while json_reader.addNext() is not None:
            pass
        exmldoc.postprocess_doc(doc2)
        self.assertEqual(doc2.words, doc.words)
        self.assertEqual(len(doc2.get_objects_by_level('sentence')), 3)

    def test_reference_edges_are_stored_by_id(self):
        doc = exmldoc.load(io.BytesIO(sample_doc))
        doc.w_objs[0].anaphora_info = [
            'personal_pronoun', [doc.get_obj_id(doc.w_objs[2])]]
        chunk = json.loads(json.dumps(doc.json_chunk()))
        doc3 = exmldoc.make_syntax_doc()
        doc3.json_insert(chunk)
        exmldoc.postprocess_doc(doc3)
        self.assertEqual(doc3.w_objs[0].anaphora_info[0], 'personal_pronoun')
        self.assertIsInstance(doc3.w_objs[0].anaphora_info[1][0], str)
