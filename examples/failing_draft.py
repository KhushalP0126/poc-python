"""Intentionally non-compliant draft for the discrete verification demo."""

CACHE = []


def messy(items):
    global CACHE
    total = 0
    for a in items:
        for b in a:
            for c in b:
                if c > 0:
                    if c % 2 == 0:
                        if c % 3 == 0:
                            if c % 5 == 0:
                                if c % 7 == 0:
                                    CACHE.append(c)
                                    total += items[len(items)]
                                    total += c
    return total
