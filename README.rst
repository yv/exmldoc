ExmlDoc
=======

exmldoc is a library for loading ``.exml.xml`` files either produced by PyTree or by the
ExportXMLv2 Java library, and for writing them back out again. The EXML file format is one of
the file formats used for the TüBa-D/Z treebank of German and offers the possibility to store
multilayer linguistic annotations in a (mostly) human-readable format.

It requires Python 3.12 or newer and has no runtime dependencies.
``pip install "exmldoc[lxml]"`` swaps the standard-library XML parser for lxml, which copes
with slightly broken EXML.

Loading a document
------------------

.. code-block:: python

  import exmldoc
  from exmldoc.tree import Tree

  doc = exmldoc.load('file.exml.xml')

For example, to enumerate all sentences:

.. code-block:: python

  for sent in doc.get_objects_by_class(Tree):
      print(doc.words[sent.span[0]:sent.span[1]])

or to access the token objects:

.. code-block:: python

  for sent in doc.get_objects_by_class(Tree):
      for token in doc.w_objs[sent.span[0]:sent.span[1]]:
          print(token.word, token.cat, token.lemma)

``load`` also takes an open binary file object, so a document can come from anywhere:

.. code-block:: python

  import io
  doc = exmldoc.load(io.BytesIO(exml_bytes))

By default word forms are ``str``. With ``encoding='latin1'`` (or ``'utf-8'``, ``'ascii'``, ...)
they are returned as ``bytes`` in that encoding, transliterated where the encoding cannot
represent a character.

Writing a document
------------------

.. code-block:: python

  doc.save('file_processed.exml.xml')      # .gz for gzip, always UTF-8

Both XML and JSON are serializations of the same in-memory model:

.. code-block:: python

  chunk = doc.json_chunk()                 # a JSON-serializable dict per text
  other = exmldoc.make_syntax_doc()
  other.json_insert(chunk)

Streaming a corpus
------------------

Documents are read and written one text at a time, so memory does not grow with the size of
the corpus:

.. code-block:: python

  doc = exmldoc.make_syntax_doc()
  reader = exmldoc.XMLCorpusReader(doc, 'file.exml.xml')
  with open('out.exml.xml', 'w', encoding='utf-8') as f_out:
      exmldoc.write_corpus_xml(doc, reader, f_out)

``XMLCorpusReader.addNext()`` returns the number of words read so far, or ``None`` at the end
of the document; ``doc.clear_markables(start, end)`` drops a text once you are done with it.
``doc.inline_events(start, end)`` yields the SAX-like ``('start', ...)`` / ``('terminal', ...)``
/ ``('end', ...)`` events that the XML writer and the CQP exporter both consume.

CoNLL-U
-------

``exml2conll`` writes CoNLL-U (https://universaldependencies.org/format.html), with
``# sent_id``/``# text`` comments and the ten columns per token (FORM, LEMMA, UPOS from
``form``/``lemma``/``pos``, FEATS from ``morph``, HEAD/DEPREL from ``dephead``/``deprel``):

.. code-block:: python

  from exmldoc.exml2conll import ExportToCoNLL

  with open('corpus.conllu', 'w', encoding='utf-8') as f_out:
      ExportToCoNLL().write_conll('file.exml.xml', f_out, doc_id='file')

  # or one sentence at a time, without reading the whole document
  ExportToCoNLL().write_sentence(tree, f_out)

Without dependency information (``want_deps=False`` or ``--no-deps``) the HEAD and DEPREL
columns stay empty (``_``).

Command line
------------

  ``python -m exmldoc IN.exml.xml OUT.exml.xml``
      read an EXML file and write it back in normal form

  ``exml2conll [-o out.conllu] IN.exml.xml``
      write CoNLL-U; for a directory, one ``<name>.conllu`` per ``<name>.exml.xml``

  ``exml2cqp [-S text] [-o out.txt] IN.exml.xml``
      write CQP-style columns (word, pos, lemma, morph) and S-attribute markup

Development
-----------

.. code-block:: sh

  python -m pip install -e ".[test]"
  pytest

The suite also runs under ``python -m unittest discover -s src/exmldoc/tests -t src``.
