"""Acceptance criteria for the two measurements, independent of exact tie order."""
def totals(matrix):
    return [sum(column) for column in zip(*matrix)]


def check_witness(before, after):
    assert before == [[0,1,1,1], [1,1,1,0], [1,1,1,0]], before
    assert totals(before) == [2,3,3,1]
    assert after == [[1,1,1,1], *before[1:]], after
    assert totals(after) == [3,3,3,1]


def check_scale(first, idle, last):
    assert sum(totals(first)) == 1000
    assert idle == [row + [0] for row in first]
    assert sum(totals(last)) == 1200
    for old, new in zip(idle, last):
        inc = [n-o for n,o in zip(new,old)]
        assert sum(inc) in (66,67), inc
        assert min(inc) >= 0
        assert max(inc)-min(inc) <= 1, inc
