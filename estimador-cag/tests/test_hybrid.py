from app.generation.rag.retrieval.hybrid import reciprocal_rank_fusion


def test_rrf_rewards_chunks_found_by_both_branches():
    vector_ranking = [1, 2, 3]
    keyword_ranking = [3, 4]

    fused = reciprocal_rank_fusion([vector_ranking, keyword_ranking], k=60)

    # chunk 3 is third in one list and first in the other: it beats chunk 1
    assert fused[0] == 3
    assert set(fused) == {1, 2, 3, 4}


def test_rrf_with_one_ranking_keeps_its_order():
    assert reciprocal_rank_fusion([[7, 5, 9]], k=60) == [7, 5, 9]


def test_rrf_score_formula():
    # with k=0: chunk 10 gets 1/1 + 1/2 = 1.5, chunk 20 gets 1/2 + 1/1 = 1.5 (tie),
    # chunk 30 gets 1/3. On a tie the chunk seen first stays first.
    assert reciprocal_rank_fusion([[10, 20, 30], [20, 10]], k=0) == [10, 20, 30]


def test_rrf_bigger_k_flattens_the_first_positions():
    # vector: A first, B tenth. keyword: only B, at position 2.
    vector_ranking = ["A", "x1", "x2", "x3", "x4", "x5", "x6", "x7", "x8", "B"]
    keyword_ranking = ["y1", "B"]

    small_k = reciprocal_rank_fusion([vector_ranking, keyword_ranking], k=1)
    big_k = reciprocal_rank_fusion([vector_ranking, keyword_ranking], k=60)

    # with k=1 the first position weighs a lot and A wins; with k=60 B wins
    # because it appears in both lists
    assert small_k.index("A") < small_k.index("B")
    assert big_k.index("B") < big_k.index("A")


def test_rrf_empty_rankings():
    assert reciprocal_rank_fusion([[], []]) == []
