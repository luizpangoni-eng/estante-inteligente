import pytest
from app.model import similarity, rank_books


def test_cosine():
    assert similarity({'terror'}, {'terror'}) == 1
    assert similarity({'terror'}, {'romance'}) == 0
    assert similarity({'terror'}, {'terror', 'gotico'}) == pytest.approx(2 ** -0.5)


def test_empty_profile():
    assert similarity(set(), {'terror'}) == 0


def test_ranking_and_explanation():
    books = [{'id': 1, 'tags': ['romance']}, {'id': 2, 'tags': ['terror']}]
    result = rank_books(books, ['terror'], 1)
    assert result[0]['id'] == 2
    assert result[0]['matched_tags'] == ['terror']


def test_deterministic_tie():
    books = [{'id': 2, 'tags': ['terror']}, {'id': 1, 'tags': ['romance']}]
    assert [b['id'] for b in rank_books(books, [], 2)] == [1, 2]
