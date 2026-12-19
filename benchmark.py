import argparse
import csv
import glob
import multiprocessing
import os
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


def run_in_child(path, name, send):
    n, cages = load(path)
    send.send(run(SOLVERS[name], n, cages))
    send.close()


def main():
    parser = argparse.ArgumentParser(description="Run every solver on every puzzle and save the counts.")
    parser.add_argument("puzzles", nargs="*", help="puzzle files (default: all of puzzles/*.txt)")
    parser.add_argument("--limit", type=float, default=300, help="seconds before a run is stopped, setup included (default 300)")
    parser.add_argument("--jobs", type=int, default=1, help="runs at once (default 1; more is faster, times noisier)")
    parser.add_argument("--out", default="results.csv", help="csv file for the results (default results.csv)")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be at least 1")

    paths = args.puzzles
    if not paths:
        paths = glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "puzzles", "*.txt"))
    if not paths:
        parser.error("no puzzle files found")
    sizes = {}
    for path in paths:
        sizes[path] = load(path)[0]
    paths.sort(key=lambda path: (sizes[path], os.path.basename(path)))

    todo = []
    for path in paths:
        for name in SOLVERS:
            todo.append((path, name))
    order = list(todo)

    header = ["puzzle", "n", "solver", "status", "assignments", "backtracks", "checks", "seconds"]
    line = "{:<16} {:>3} {:<17} {:<8} {:>12} {:>12} {:>14} {:>10}"
    print(line.format(*header), flush=True)

    # each run gets its own process so it can be stopped at the time limit
    rows = {}
    running = []
    while todo or running:
        while todo and len(running) < args.jobs:
            path, name = todo.pop(0)
            receive, send = multiprocessing.Pipe(False)
            process = multiprocessing.Process(target=run_in_child, args=(path, name, send))
            process.start()
            send.close()
            running.append((path, name, process, receive, time.perf_counter()))

        for job in list(running):
            path, name, process, receive, start = job
            try:
                if receive.poll():
                    result = receive.recv()
                elif time.perf_counter() - start > args.limit:
                    result = ["TIMEOUT", "", "", "", ">" + str(args.limit)]
                else:
                    continue
            except (EOFError, BrokenPipeError):
                result = ["ERROR", "", "", "", ""]  # child crashed before sending a result
            process.terminate()
            process.join()
            running.remove(job)

            row = [os.path.basename(path), sizes[path], name] + result
            rows[(path, name)] = row
            print(line.format(*row), flush=True)
            with open(args.out, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(header)
                for key in order:
                    if key in rows:
                        writer.writerow(rows[key])
        time.sleep(0.01)

    print("saved", args.out)


if __name__ == "__main__":
    main()
