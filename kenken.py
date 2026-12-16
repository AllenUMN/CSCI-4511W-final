from itertools import product
from math import prod


def load(path):
    return


def hits_target(cage, values):
    if cage["op"] == "+":
        return sum(values) == cage["target"]
    if cage["op"] == "*":
        return prod(values) == cage["target"]
    if cage["op"] == "-":
        return max(values) - min(values) == cage["target"]
    if cage["op"] == "/":
        return max(values) == min(values) * cage["target"]
    return values[0] == cage["target"] 


def has_repeat(cells, values):
    for i in range(len(cells)):
        for j in range(i):
            if values[i] == values[j] and (cells[i][0] == cells[j][0] or cells[i][1] == cells[j][1]):
                return True
    return False


def cage_values(cage, n):
    cells = cage["cells"]
    valid = []
    for values in product(range(1, n + 1), repeat=len(cells)):
        if hits_target(cage, values) and not has_repeat(cells, values):
            valid.append(values)
    return valid


def make_csp(n, cages):
    cells = []
    for r in range(n):
        for c in range(n):
            cells.append((r, c))

    domains = {}
    neighbors = {}
    for cell in cells:
        domains[cell] = list(range(1, n + 1))
        neighbors[cell] = []
        for other in cells:
            if (cell[0] == other[0] or cell[1] == other[1]) and cell != other:
                neighbors[cell].append(other)

    for i in range(len(cages)):
        domains[i] = cage_values(cages[i], n)
        neighbors[i] = list(cages[i]["cells"])
        for cell in cages[i]["cells"]:
            neighbors[cell].append(i)

    variables = []
    for cell in cells:
        variables.append(cell)
        for i in range(len(cages)):
            if max(cages[i]["cells"]) == cell:
                variables.append(i)

    def constraint(A, a, B, b):
        if isinstance(A, int):
            return a[cages[A]["cells"].index(B)] == b
        if isinstance(B, int):
            return b[cages[B]["cells"].index(A)] == a
        return a != b

    return variables, domains, neighbors, constraint


def is_solved(n, cages, answer):
    return
