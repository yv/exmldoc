"""Topological sorting of (parent, child) pairs.

``exmldoc`` needs this to order coextensive markables that the schema
declares as up/down or locality-related (see ``Document.reorder_updown``).
The function goes back to code posted to Usenet by Tim Peters, adapted by
RADLogic (LGPL 2.1); the rest of that module (level-wise sorting, cycle
finding) was never used here and is gone.
"""


class CycleError(Exception):
    """Raised when the dependency graph has no topological order.

    Attributes:
        sorted -- the items that could be ordered before the cycle
        num_parents -- number of predecessors of every remaining item
        children -- successors of every remaining item
    """

    def __init__(self, sorted_items, num_parents, children):
        super().__init__(sorted_items, num_parents, children)
        self.sorted = sorted_items
        self.num_parents = num_parents
        self.children = children


def topsort(pairlist):
    """Topologically sort a list of (parent, child) pairs.

    Returns the elements in dependency order, parents before their
    children; raises :class:`CycleError` if the pairs contain a cycle.

    >>> topsort([(1, 2), (3, 4), (5, 6), (1, 3), (1, 5), (1, 6), (2, 5)])
    [1, 2, 3, 5, 4, 6]
    """
    num_parents = {}  # element -> number of predecessors
    children = {}  # element -> list of successors
    for parent, child in pairlist:
        # Make sure every element is a key in num_parents.
        if parent not in num_parents:
            num_parents[parent] = 0
        if child not in num_parents:
            num_parents[child] = 0
        # Since child has a parent, increment child's num_parents count.
        num_parents[child] += 1
        # ... and parent gains a child.
        children.setdefault(parent, []).append(child)

    # Suck up everything without a parent.
    answer = [x for x in num_parents if num_parents[x] == 0]

    # For everything in answer, knock down the parent count on its children.
    # Note that answer grows *in* the loop.
    for parent in answer:
        del num_parents[parent]
        for child in children.pop(parent, []):
            num_parents[child] -= 1
            if num_parents[child] == 0:
                answer.append(child)

    if num_parents:
        # Everything in num_parents has at least one child -> there is a cycle.
        raise CycleError(answer, num_parents, children)
    return answer
