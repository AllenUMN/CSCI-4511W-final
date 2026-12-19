from itertools import product
from math import prod


def load(path):
    # file: n, then n rows of cage labels, then one "label target op" line per cage
    lines = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                lines.append(line.split())

    n = int(lines[0][0])
    cells = {}
    for r in range(n):
        if len(lines[1 + r]) != n:
            raise ValueError(path + ": row " + str(r) + " does not have " + str(n) + " cells")
        for c in range(n):
            label = lines[1 + r][c]
            if label not in cells:
                cells[label] = []
            cells[label].append((r, c))

    cages = []
    seen = set()
    for label, target, op in lines[1 + n:]:
        if label not in cells or label in seen:
            raise ValueError(path + ": target line for unknown or repeated cage " + label)
        if op not in ("+", "-", "*", "/", "="):
            raise ValueError(path + ": unknown operation " + op)
        seen.add(label)
        cages.append({"cells": cells[label], "target": int(target), "op": op})
    if len(cages) != len(cells):
        raise ValueError(path + ": every cage needs a target line")
    return n, cages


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
    # only the cell values count; the cage variables are just a helper for the solvers
    for i in range(n):
        row = set()
        col = set()
        for j in range(n):
            row.add(answer.get((i, j)))
            col.add(answer.get((j, i)))
        if row != set(range(1, n + 1)) or col != set(range(1, n + 1)):
            return False

    for cage in cages:
        values = []
        for cell in cage["cells"]:
            values.append(answer[cell])
        if not hits_target(cage, values):
            return False
    return True
