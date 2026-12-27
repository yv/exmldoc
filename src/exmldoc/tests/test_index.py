import unittest

from exmldoc.index import MarkableIndex


class TestMarkableIndex(unittest.TestCase):
    def test_add_and_range_queries(self):
        index = MarkableIndex()
        index.add(5, 'five')
        index.add(1, 'one')
        index.add(3, 'three-a')
        index.add(3, 'three-b')
        self.assertEqual(list(index), [1, 3, 5])
        self.assertEqual(list(index.keys_between(0, 5)), [1, 3])
        self.assertEqual(list(index.keys_between(1, 6)), [1, 3, 5])
        self.assertEqual(list(index.keys_between(3)), [3, 5])
        self.assertEqual(list(index.keys_between(0, 0)), [])
        self.assertEqual(list(index.iter_buckets(2, 5)),
                         [(3, ['three-a', 'three-b'])])
        self.assertEqual(index.bisect_left(3), 1)
        self.assertEqual(index.bisect_left(4), 2)

    def test_dict_like_access_creates_buckets(self):
        index = MarkableIndex()
        index[7].append('seven')
        self.assertEqual(index[7], ['seven'])
        self.assertEqual(index.get(7), ['seven'])
        self.assertIsNone(index.get(4))
        self.assertIn(7, index)
        self.assertEqual(len(index), 1)
        index[7] = []
        self.assertEqual(index[7], [])

    def test_delete_and_clear(self):
        index = MarkableIndex()
        for pos in (0, 2, 4, 6):
            index.add(pos, pos)
        index.delete_range(2, 5)
        self.assertEqual(list(index), [0, 6])
        self.assertEqual(index.get(4), None)
        index.clear()
        self.assertEqual(list(index), [])
        self.assertEqual(len(index), 0)

    def test_order_after_interleaved_inserts(self):
        index = MarkableIndex()
        for pos in (9, 4, 7, 1):
            index.add(pos, pos)
        self.assertEqual(list(index), [1, 4, 7, 9])
        index.add(5, 5)
        self.assertEqual(list(index), [1, 4, 5, 7, 9])
