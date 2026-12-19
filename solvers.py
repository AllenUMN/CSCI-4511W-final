import os
import sys

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "aima-python"))

from aima.csp import AC3, CSP, backtracking_search, forward_checking


class CountingCSP(CSP):
    """This adds a backtrack counter"""

    def __init__(self, variables, domains, neighbors, constraint):
        super().__init__(variables, domains, neighbors, constraint)
        self.nbacktracks = 0

    def unassign(self, var, assignment):
        self.nbacktracks += 1
        super().unassign(var, assignment)

    def goal_test(self, state):
        before = self.nchecks
        solved = super().goal_test(state)
        self.nchecks = before
        return solved


def mrv(assignment, csp):
    # fewest values that fit the current assignment; ties go to the first variable in order
    best = None
    best_count = None
    for var in csp.variables:
        if var in assignment:
            continue
        count = 0
        for value in csp.choices(var):
            if csp.nconflicts(var, value, assignment) == 0:
                count += 1
                if best_count is not None and count >= best_count:
                    break  # can't beat best, stop counting
        if best is None or count < best_count:
            best = var
            best_count = count
            if count == 0:
                break  # dead end, pick it now so we backtrack right away
    return best


def mac(csp, var, value, assignment, removals):
    queue = set()
    for other in csp.neighbors[var]:
        queue.add((other, var))
    result = AC3(csp, queue, removals)
    return result[0]


def solve_plain(csp):
    return backtracking_search(csp)


def solve_mrv(csp):
    return backtracking_search(csp, select_unassigned_variable=mrv)


def solve_forward_checking(csp):
    return backtracking_search(csp, inference=forward_checking)


def solve_ac3(csp):
    result = AC3(csp)
    if not result[0]:
        return None
    return backtracking_search(csp, inference=mac)


SOLVERS = {
    "ac3": solve_ac3,
    "forward checking": solve_forward_checking,
    "mrv": solve_mrv,
    "plain": solve_plain
}
