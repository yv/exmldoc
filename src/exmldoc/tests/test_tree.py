import unittest

from exmldoc.topsort import CycleError, topsort
from exmldoc.tree import NontermNode, TerminalNode, Tree


class TestTopSort(unittest.TestCase):
    def test_parents_come_before_children(self):
        self.assertEqual(
            topsort([(1, 2), (3, 4), (5, 6), (1, 3), (1, 5), (1, 6), (2, 5)]),
            [1, 2, 3, 5, 4, 6])

    def test_empty(self):
        self.assertEqual(topsort([]), [])

    def test_cycle(self):
        with self.assertRaises(CycleError) as ctx:
            topsort([(1, 2), (2, 3), (3, 2)])
        self.assertEqual(ctx.exception.sorted, [1])
        self.assertEqual(set(ctx.exception.num_parents), {2, 3})


class TestTree(unittest.TestCase):
    def setUp(self):
        self.tree = Tree()
        root = NontermNode('S')
        np = NontermNode('NP')
        vp = NontermNode('VP')
        for cat, word, i in [('ART', 'the', 0), ('NN', 'cat', 1),
                             ('VV', 'sat', 2)]:
            term = TerminalNode(cat, word)
            term.start = i
            term.end = i + 1
            self.tree.terminals.append(term)
        np.children = [self.tree.terminals[0], self.tree.terminals[1]]
        vp.children = [self.tree.terminals[2]]
        root.children = [np, vp]
        for node in (np, vp, root):
            for child in node.children:
                child.parent = node
        self.tree.roots = [root]

    def test_determine_tokenspan_all(self):
        self.tree.determine_tokenspan_all()
        root = self.tree.roots[0]
        self.assertEqual((root.start, root.end), (0, 3))
        self.assertEqual((root.children[0].start, root.children[0].end), (0, 2))

    def test_enumerations(self):
        topdown = list(self.tree.topdown_enumeration())
        self.assertEqual(topdown[0].cat, 'S')
        self.assertEqual(len(topdown), 6)
        bottomup = list(self.tree.bottomup_enumeration())
        self.assertEqual(bottomup[-1].cat, 'S')
        self.assertEqual(len(bottomup), 6)

    def test_to_penn(self):
        self.assertEqual(self.tree.roots[0].to_penn(),
                         '(S (NP (ART the) (NN cat)) (VP (VV sat)))')

    def test_children_are_sorted_by_start(self):
        root = self.tree.roots[0]
        root.children.reverse()
        self.tree.determine_tokenspan_all()
        self.assertEqual([n.cat for n in root.children], ['NP', 'VP'])

    def test_check_node_table(self):
        self.tree.determine_tokenspan_all()
        self.tree.renumber_ids()
        self.tree.check_node_table()
        for key, node in self.tree.node_table.items():
            self.assertEqual(node.id, key)


if __name__ == '__main__':
    unittest.main()
