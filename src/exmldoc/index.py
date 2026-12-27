"""Position index for markables.

``MarkableIndex`` maps a start position (a word offset) to the list of
``(schema, obj)`` markables starting there and answers range queries.  It
is the thing ``Document.get_objects_by_class`` and the serializers use to
find the markables of a sentence without scanning the whole document.

Positions are word offsets that are added in reading order, so the key
list is sorted lazily: marking it dirty on insertion and sorting on the
next range query is cheaper than maintaining an ordered container, and
needs no third-party dependency (``sortedcontainers`` and its ``.iloc``
accessor are gone).
"""
import bisect


class MarkableIndex:
    """A dict from word offset to bucket of markables, with range queries.

    Reads and writes behave like a ``dict`` (including ``__missing__``
    creating an empty bucket, which is what ``Document.register_object``
    relies on); the difference is that iteration is by increasing
    position and range queries do not walk the whole document.
    """

    __slots__ = ("_buckets", "_keys")

    def __init__(self):
        self._buckets = {}
        self._keys = None  # None means "needs sorting"

    # -- dict-like access -------------------------------------------------

    def __getitem__(self, pos):
        try:
            return self._buckets[pos]
        except KeyError:
            bucket = []
            self._buckets[pos] = bucket
            self._keys = None
            return bucket

    def __setitem__(self, pos, bucket):
        self._buckets[pos] = bucket
        self._keys = None

    def __delitem__(self, pos):
        del self._buckets[pos]
        self._keys = None

    def __contains__(self, pos):
        return pos in self._buckets

    def __len__(self):
        return len(self._buckets)

    def get(self, pos, default=None):
        return self._buckets.get(pos, default)

    def clear(self):
        self._buckets.clear()
        self._keys = None

    # -- ordered access ---------------------------------------------------

    def _sorted_keys(self):
        if self._keys is None:
            self._keys = sorted(self._buckets)
        return self._keys

    def __iter__(self):
        return iter(self._sorted_keys())

    def bisect_left(self, pos):
        """Index of the first position that is not smaller than *pos*."""
        return bisect.bisect_left(self._sorted_keys(), pos)

    def keys_between(self, start=0, end=None):
        """All positions ``start <= pos < end``, in increasing order."""
        keys = self._sorted_keys()
        lo = bisect.bisect_left(keys, start)
        hi = len(keys) if end is None else bisect.bisect_left(keys, end)
        return keys[lo:hi]

    def iter_buckets(self, start=0, end=None):
        """Yield ``(pos, bucket)`` for ``start <= pos < end``."""
        buckets = self._buckets
        for pos in self.keys_between(start, end):
            yield pos, buckets[pos]

    def add(self, pos, item):
        """Append *item* to the bucket of *pos*, creating it if needed."""
        try:
            bucket = self._buckets[pos]
        except KeyError:
            self._buckets[pos] = [item]
            self._keys = None
        else:
            bucket.append(item)

    def delete_range(self, start=0, end=None):
        """Drop all positions ``start <= pos < end``."""
        for pos in self.keys_between(start, end):
            del self._buckets[pos]
        self._keys = None
