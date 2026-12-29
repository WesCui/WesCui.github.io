"""Toy token IDs and full-block prefix matching, no inference engine required."""
from itertools import takewhile

def shared(first, second, block):
    pairs = takewhile(lambda pair: pair[0] == pair[1], zip(first, second))
    count = sum(1 for _ in pairs)
    return count, count // block * block

for position in (0, 31, 32, 47, 48, 63):
    a = list(range(64))
    b = a[:]
    b[position] = -1
    counts = [shared(a, b, k)[1] for k in (8, 16)]
    print(position, *counts)
    assert counts == [position - position % k for k in (8, 16)]
