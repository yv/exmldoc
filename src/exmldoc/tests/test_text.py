# coding=utf-8
import unittest

from exmldoc.text import normalize_string, unidecode


class TestText(unittest.TestCase):
    def test_normalize_string_folds_punctuation(self):
        self.assertEqual(normalize_string('a\u2014b\u2013c'), 'a-b-c')
        self.assertEqual(normalize_string('\u201equoted\u201c'), '"quoted"')
        self.assertEqual(normalize_string('\u2018x\u2019'), "'x'")
        self.assertEqual(normalize_string('a\u2022b'), 'a*b')

    def test_normalize_string_leaves_other_text_alone(self):
        self.assertEqual(normalize_string('Ümläüts and more'), 'Ümläüts and more')
        self.assertEqual(normalize_string(''), '')

    def test_unidecode_keeps_what_the_encoding_can_represent(self):
        self.assertEqual(unidecode('Ümläüts', 'iso8859-1'), 'Ümläüts')
        self.assertEqual(unidecode('Ümläüts', 'ascii'), 'Umlauts')
        self.assertEqual(unidecode('plain', 'ascii'), 'plain')
        self.assertEqual(unidecode('a¹b', 'ascii'), 'a1b')

    def test_unidecode_uses_the_lookalike_table(self):
        self.assertEqual(unidecode('\u00b0', 'ascii'), 'deg')
        # the degree sign itself survives in latin1
        self.assertEqual(unidecode('\u00b0', 'iso8859-1'), '\u00b0')
        # a box-drawing mouth, in full for ascii and latin1
        self.assertEqual(unidecode('(\u256f\u00b0\u25a1\u00b0\uff09\u256f\ufe35\u253b\u2501\u253b', 'ascii'),
                         '(+deg#deg)+(+-+')
        self.assertEqual(unidecode('(\u256f\u00b0\u25a1\u00b0\uff09\u256f\ufe35\u253b\u2501\u253b', 'iso8859-15'),
                         '(+\u00b0#\u00b0)+(+-+')

    def test_unidecode_without_encoding_is_the_identity(self):
        self.assertIs(unidecode('Ümläüts', None), 'Ümläüts')

    def test_unidecode_drops_what_it_cannot_transliterate(self):
        # no decomposition, no table entry: the character is dropped rather
        # than raising UnicodeEncodeError
        self.assertEqual(unidecode('\u1200x', 'ascii'), 'x')

    def test_result_is_always_encodable(self):
        out = unidecode('汉字abc', 'ascii')
        out.encode('ascii')
        self.assertTrue(out.endswith('abc'))
