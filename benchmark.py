import time

from kenken import is_solved, load, make_csp
from solvers import SOLVERS, CountingCSP


def run(solver, n, cages):
    variables, domains, neighbors, constraint = make_csp(n, cages)
    csp = CountingCSP(variables, domains, neighbors, constraint)
    start = time.perf_counter()
    answer = solver(csp)
    seconds = time.perf_counter() - start
    if answer is not None and is_solved(n, cages, answer):
        status = "solved"
    else:
        status = "WRONG"
    return [status, csp.nassigns, csp.nbacktracks, csp.nchecks, round(seconds, 4)]


def main():
    return


if __name__ == "__main__":
    main()
