from paper_companion.index.vectors import chunk_words

TEXT = " ".join(f"w{i}" for i in range(10))  # "w0 w1 ... w9"


def test_short_text_is_one_chunk():
    assert chunk_words("only three words", size=5, overlap=2) == ["only three words"]


def test_chunk_count_and_size():
    chunks = chunk_words(TEXT, size=5, overlap=2)
    assert len(chunks) == 3
    assert all(len(c.split()) <= 5 for c in chunks)


def test_neighbours_share_overlap_words():
    chunks = chunk_words(TEXT, size=5, overlap=2)
    for a, b in zip(chunks, chunks[1:]):
        assert a.split()[-2:] == b.split()[:2]


def test_no_word_is_lost():
    chunks = chunk_words(TEXT, size=5, overlap=2)
    assert chunks[0].split()[0] == "w0"
    assert chunks[-1].split()[-1] == "w9"