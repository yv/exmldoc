class PythonAlphabet:
    """Assigns a contiguous integer index to every object it has seen.

    Used for word IDs (``Document.word_ids``) and for the values of
    enumeration attributes.
    """

    def __init__(self):
        self.int2obj = []
        self.obj2int = {}

    def __getitem__(self, k):
        try:
            return self.obj2int[k]
        except KeyError:
            n = len(self.int2obj)
            self.int2obj.append(k)
            self.obj2int[k] = n
            return n

    def get_sym(self, i):
        """The object at index *i* (inverse of ``alphabet[obj]``)."""
        return self.int2obj[i]

    def __contains__(self, k):
        return k in self.obj2int

    def __len__(self):
        return len(self.int2obj)

    def __iter__(self):
        return iter(self.int2obj)

    @property
    def words(self):
        return self.int2obj
