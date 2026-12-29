from extension import collider_rules as study


def test_final_neighbors_separate_banks_and_depth():
    triples, queries = study.schedule_queries([[0, 1], [1, 2], [0, 3], [2, 4]])
    assert (0, 1, 2) in triples
    assert [z for a, b, z in queries if (a, b) == (0, 2)] == [(), (1,), (3,), (4,), (1, 3), (1, 4)]
    assert len(set(queries)) == len(queries)


def test_ties_and_empty_bank_abstain():
    triples = {(0, 1, 2)}
    calls = [[0, 2, [], .05], [0, 2, [1], .01]]
    assert study.vote(triples, calls, .05) == ([], [(0, 1, 2)])
    calls[0][-1] = .8
    assert study.vote(triples, calls, .05) == ([(0, 1, 2)], [])
    calls[1][-1] = .7
    assert study.vote(triples, calls, .05) == ([], [(0, 1, 2)])
    assert study.vote(triples, calls[1:], .05) == ([], [])
