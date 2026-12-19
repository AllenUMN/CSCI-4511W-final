import argparse
import os
import random
from math import prod

from ortools.sat.python import cp_model

from kenken import cage_values, hits_target, is_solved, load

# chance of each starting cage size; splitting cages later can make smaller ones
CAGE_SIZES = [2, 3, 4]
CAGE_WEIGHTS = [45, 35, 20]
MINUS_DIVIDE_CHANCE = 0.65


def make_grid(n, rng):
    # fill one row at a time, moving earlier picks in the row when a column gets stuck
    rows = []
    for _ in range(n):
        free = []
        for c in range(n):
            free.append([d for d in range(1, n + 1) if all(row[c] != d for row in rows)])
        column_of = {}

        def place(c, tried):
            rng.shuffle(free[c])
            for d in free[c]:
                if d in tried:
                    continue
                tried.add(d)
                if d not in column_of or place(column_of[d], tried):
                    column_of[d] = c
                    return True
            return False

        for c in rng.sample(range(n), n):
            place(c, set())
        row = [0] * n
        for d in column_of:
            row[column_of[d]] = d
        rows.append(row)

    grid = {}
    for r in range(n):
        for c in range(n):
            grid[(r, c)] = rows[r][c]
    return grid


def beside(cell):
    r, c = cell
    return [(r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)]


def make_groups(n, rng):
    # grow each group from a random free cell until it is full or boxed in
    cells = [(r, c) for r in range(n) for c in range(n)]
    free = set(cells)
    groups = []
    for start in rng.sample(cells, len(cells)):
        if start not in free:
            continue
        size = rng.choices(CAGE_SIZES, CAGE_WEIGHTS)[0]
        group = [start]
        free.remove(start)
        while len(group) < size:
            options = set()
            for cell in group:
                for other in beside(cell):
                    if other in free:
                        options.add(other)
            if not options:
                break
            cell = rng.choice(sorted(options))
            group.append(cell)
            free.remove(cell)
        groups.append(group)

    # a lone cell gives away its value, so join it to a group next to it
    for group in [g for g in groups if len(g) == 1]:
        options = []
        for other in groups:
            if other is not group and len(other) < 4 and any(cell in other for cell in beside(group[0])):
                options.append(other)
        if options:
            rng.choice(options).extend(group)
            groups.remove(group)
    return [sorted(group) for group in groups]


def cage_options(cells, grid):
    # every target and operation that fits the grid's values in these cells
    values = [grid[cell] for cell in cells]
    if len(values) == 1:
        return [{"cells": cells, "target": values[0], "op": "="}]
    options = [{"cells": cells, "target": sum(values), "op": "+"},
               {"cells": cells, "target": prod(values), "op": "*"}]
    if len(values) == 2:
        small, big = sorted(values)
        options.append({"cells": cells, "target": big - small, "op": "-"})
        if big % small == 0:
            options.append({"cells": cells, "target": big // small, "op": "/"})
    return options


def other_solution(n, cages, grid, limit):
    # a solution different from grid, None if there is none, "unknown" if time ran out
    cells = [(r, c) for r in range(n) for c in range(n)]
    model = cp_model.CpModel()
    x = {}
    for cell in cells:
        x[cell] = model.NewIntVar(1, n, "")
    has = {}
    for cell in cells:
        for d in range(1, n + 1):
            has[cell, d] = model.NewBoolVar("")
        model.AddExactlyOne(has[cell, d] for d in range(1, n + 1))
        model.Add(x[cell] == sum(d * has[cell, d] for d in range(1, n + 1)))
    for i in range(n):
        model.AddAllDifferent([x[i, j] for j in range(n)])
        model.AddAllDifferent([x[j, i] for j in range(n)])
        for d in range(1, n + 1):
            model.AddExactlyOne(has[(i, j), d] for j in range(n))
            model.AddExactlyOne(has[(j, i), d] for j in range(n))
    for cage in cages:
        model.AddAllowedAssignments([x[cell] for cell in cage["cells"]], cage_values(cage, n))
    model.AddBoolOr([has[cell, grid[cell]].Not() for cell in cells])

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = limit
    result = solver.Solve(model)
    if result in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return {cell: solver.Value(x[cell]) for cell in cells}
    if result == cp_model.INFEASIBLE:
        return None
    return "unknown"


def connected(cells):
    seen = {cells[0]}
    todo = [cells[0]]
    while todo:
        for cell in beside(todo.pop()):
            if cell in cells and cell not in seen:
                seen.add(cell)
                todo.append(cell)
    return len(seen) == len(cells)


def rule_out(cages, grid, others, rng):
    # change one cage so that none of the other solutions found so far still work
    wrong = []
    for cage in cages:
        if any(others[-1][cell] != grid[cell] for cell in cage["cells"]):
            wrong.append(cage)
    rng.shuffle(wrong)

    # first choice: keep the cells and change the operation
    changes = []
    for cage in wrong:
        for option in cage_options(cage["cells"], grid):
            if option != cage:
                changes.append((cage, [option]))
    # otherwise split a cage, biggest first: into two pairs, or one cell and the rest
    for cage in sorted(wrong, key=lambda cage: -len(cage["cells"])):
        cells = cage["cells"]
        parts = []
        if len(cells) == 4:
            for cell in cells[1:]:
                parts.append(sorted([cells[0], cell]))
        for cell in cells:
            parts.append([cell])
        for part in parts:
            rest = [cell for cell in cells if cell not in part]
            if rest and connected(part) and connected(rest):
                for a in cage_options(part, grid):
                    for b in cage_options(rest, grid):
                        changes.append((cage, [a, b]))

    for old, new in changes:
        changed = [cage for cage in cages if cage is not old] + new
        works = False
        for other in others:
            if all(hits_target(cage, [other[cell] for cell in cage["cells"]]) for cage in changed):
                works = True
                break
        if not works:
            return changed
    raise ValueError("no change rules out the other solutions")


def make_puzzle(n, seed, limit):
    # returns the cages and their only solution, or None if the check ran out of time
    rng = random.Random(str(n) + "-" + str(seed))
    grid = make_grid(n, rng)
    cages = []
    for cells in make_groups(n, rng):
        options = cage_options(cells, grid)
        special = [cage for cage in options if cage["op"] in "-/"]
        if special and rng.random() < MINUS_DIVIDE_CHANCE:
            cages.append(rng.choice(special))
        else:
            cages.append(rng.choice(options))

    others = []
    while True:
        in_order = sorted(cages, key=lambda cage: cage["cells"])
        other = other_solution(n, in_order, grid, limit)
        if other == "unknown":
            return None
        if other is None:
            return in_order, grid
        others.append(other)
        cages = rule_out(cages, grid, others, rng)


def write_puzzle(path, n, cages, grid):
    labels = {}
    for i in range(len(cages)):
        for cell in cages[i]["cells"]:
            labels[cell] = "C" + str(i)
    with open(path, "w", newline="\n") as f:
        f.write(str(n) + "\n")
        for r in range(n):
            f.write(" ".join(labels[(r, c)] for c in range(n)) + "\n")
        for i in range(len(cages)):
            f.write("C" + str(i) + " " + str(cages[i]["target"]) + " " + cages[i]["op"] + "\n")

    # read it back and check that the grid we started from solves it
    if not is_solved(n, load(path)[1], grid):
        raise ValueError(path + ": generated puzzle does not match its grid")


def main():
    parser = argparse.ArgumentParser(description="Make random KenKen puzzles with exactly one solution.")
    parser.add_argument("sizes", nargs="+", type=int, help="grid sizes, for example 5 6 7")
    parser.add_argument("--count", type=int, default=5, help="puzzles per size (default 5)")
    parser.add_argument("--limit", type=float, default=240, help="seconds per solution check before a puzzle is skipped (default 240)")
    parser.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "puzzles"),
                        help="folder to save in (default: puzzles)")
    args = parser.parse_args()

    paths = {}
    for n in args.sizes:
        for i in range(1, args.count + 1):
            paths[(n, i)] = os.path.join(args.out, str(n) + "x" + str(n) + "_" + str(i) + ".txt")
            if os.path.exists(paths[(n, i)]):
                parser.error(paths[(n, i)] + " already exists; move it or use --out")
    os.makedirs(args.out, exist_ok=True)

    for n in args.sizes:
        seed = 0
        for i in range(1, args.count + 1):
            puzzle = None
            while puzzle is None:
                seed += 1
                puzzle = make_puzzle(n, seed, args.limit)
                if puzzle is None:
                    print("skipped seed", seed, "for size", n, "(solution check timed out)", flush=True)
            write_puzzle(paths[(n, i)], n, puzzle[0], puzzle[1])
            print("wrote", paths[(n, i)], flush=True)


if __name__ == "__main__":
    main()
