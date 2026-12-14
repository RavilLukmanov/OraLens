"""Measure local review without transport or browser rendering."""
from statistics import median
from time import perf_counter

from desktop import review

QUERY = "select a.id from a left join b on a.id=b.id where b.flag=1 and a.id = null;\n"


def main():
    for count in (1000, 4000):
        sql = QUERY * count
        timings = []
        for _ in range(3):
            start = perf_counter()
            result = review(dict(sql=sql))
            timings.append(perf_counter() - start)
            if len(result['findings']) != 2 * count:
                raise RuntimeError('Unexpected finding count')
        print(f'{count} statements, {2 * count} findings, {median(timings) * 1000:.0f} ms')


if __name__ == '__main__':
    main()
