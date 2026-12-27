"""Cross-check the two ten-client outcomes and equally sized bursts on real gateways."""
from routes_check import totals

NINE = [[0,1,1,1], [1,1,1,0], [1,1,1,0]]


def check_tenth(before, after):
    assert before == NINE, before
    assert after == [[0,1,1,2], [1,1,1,0], [1,1,1,0]], after


def check_burst(matrix, stale):
    assert [sum(r) for r in matrix] == [13,13,13], matrix
    if stale:
        assert matrix == [[0,1,1,11], [1,1,1,10], [1,1,1,10]], matrix
    else:
        assert totals(matrix) == [10,10,10,9], matrix
