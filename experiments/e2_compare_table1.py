"""Compare the paper's Table 1 with reality counts (duplicates allowed) up to level 5."""
import csv
import os

ALL_LEVELS: tuple[int, ...] = (3, 4, 5)


def expected_total(level: int) -> int:
    """Exact cumulative node count up to `level` under the 15-branching rule."""
    return 1 + 18 * (15**level - 1) // 14


def load_table1_csv(
    filepath: str,
    levels: tuple[int, ...] = ALL_LEVELS,
) -> dict[int, dict[int, int]]:
    """Load a Table 1 CSV file (`paper_table1.csv` or `reality_table1.csv`)."""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"CSV file '{filepath}' not found.")

    table: dict[int, dict[int, int]] = {lv: {} for lv in levels}
    with open(filepath, mode="r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if not row.get("cost"):
                continue
            cost = int(row["cost"])
            for lv in levels:
                raw_val = row.get(f"level_{lv}", "")
                table[lv][cost] = int(raw_val) if raw_val != "" else 0
    return table


def diagnose_cell(
    cost: int,
    level: int,
    paper: int,
    reality: int,
    paper_col: dict[int, int],
    paper_prev_col: dict[int, int] | None,
) -> tuple[str, str]:
    """
    Classify and explain a differing cell:
      - 'a': Paper omitted cumulative carry-over from level - 1.
      - 'b': Paper column sum differs from the exact 15-branching formula.
      - 'c': Paper value violates Rubik's cube symmetry orbit divisibility (% 6 != 0).
      - 'manual': Column totals match (shift between cost keys); inspect manually.
    """
    diff = reality - paper
    notes: list[str] = []
    cause = "manual"

    if paper_prev_col is not None:
        prev_val = paper_prev_col.get(cost, 0)
        if prev_val > 0 and diff == prev_val:
            cause = "a"
            notes.append(
                f"Diff ({diff:+d}) equals Level {level - 1} paper value ({prev_val}); "
                f"likely omitted cumulative carry-over."
            )

    if cost > 0 and paper % 6 != 0:
        if cause == "manual":
            cause = "c"
        notes.append(
            f"Paper value ({paper}) is not divisible by 6 (minimum non-trivial O_h orbit size); "
            f"likely transcription/counting typo."
        )

    paper_sum = sum(paper_col.get(c, 0) for c in range(49))
    exp_total = expected_total(level)
    if paper_sum != exp_total:
        if cause == "manual":
            cause = "b"
        notes.append(
            f"Paper Level {level} column sums to {paper_sum:,} vs expected {exp_total:,} "
            f"(column offset {paper_sum - exp_total:+d})."
        )
    elif cause == "manual":
        notes.append(
            "Column totals match expected formula; nodes shifted between cost keys "
            "(check heuristic definition or swapped rows in paper)."
        )

    return cause, " ".join(notes)


def compare_and_export(
    paper_table: dict[int, dict[int, int]],
    reality_table: dict[int, dict[int, int]],
    levels: tuple[int, ...] = ALL_LEVELS,
    table_csv: str = "data/table1_comparison.csv",
    diff_csv: str = "data/table1_discrepancies.csv",
) -> list[dict[str, int | str]]:
    dirname = os.path.dirname(table_csv)
    if dirname:
        os.makedirs(dirname, exist_ok=True)
    discrepancies: list[dict[str, int | str]] = []

    header = ["cost"]
    for lv in levels:
        header.extend([f"L{lv}_paper", f"L{lv}_reality", f"L{lv}_diff"])

    with open(table_csv, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)

        for cost in range(49):
            row: list[int] = [cost]
            for lv in levels:
                paper = paper_table.get(lv, {}).get(cost, 0)
                reality = reality_table.get(lv, {}).get(cost, 0)
                diff = reality - paper
                row.extend([paper, reality, diff])

                if diff != 0:
                    cause, note = diagnose_cell(
                        cost=cost,
                        level=lv,
                        paper=paper,
                        reality=reality,
                        paper_col=paper_table.get(lv, {}),
                        paper_prev_col=paper_table.get(lv - 1),
                    )
                    discrepancies.append(
                        {
                            "cost": cost,
                            "level": lv,
                            "paper": paper,
                            "reality": reality,
                            "diff": diff,
                            "cause": cause,
                            "note": note,
                        }
                    )
            writer.writerow(row)

    diff_dirname = os.path.dirname(diff_csv)
    if diff_dirname:
        os.makedirs(diff_dirname, exist_ok=True)

    with open(diff_csv, mode="w", newline="", encoding="utf-8") as f:
        fieldnames = ["cost", "level", "paper", "reality", "diff", "cause", "note"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(discrepancies)

    print(f"Saved side-by-side comparison to: {table_csv}")
    print(f"Saved discrepancy log to: {diff_csv}")
    print(f"Total differing cells (levels {min(levels)}-{max(levels)}): {len(discrepancies)}")
    return discrepancies


def print_markdown_preview(
    paper_table: dict[int, dict[int, int]],
    reality_table: dict[int, dict[int, int]],
    levels: tuple[int, ...] = ALL_LEVELS,
) -> None:
    """Print side-by-side Markdown table (Paper | Reality) for Levels 3-5."""
    print("\n> *Source: Generated via `experiments/e2_table1.py` and compared via `experiments/e2_compare_table1.py`.*\n")
    print("### Side-by-Side Comparison (Levels 3–5: Paper vs. Reality)\n")
    cols = ["Cost"] + [f"L{lv} Paper \\| Reality" for lv in levels]
    print("| " + " | ".join(cols) + " |")
    print("|" + "|".join(["---"] * len(cols)) + "|")
    for cost in range(49):
        cells = [str(cost)]
        for lv in levels:
            paper = paper_table.get(lv, {}).get(cost, 0)
            reality = reality_table.get(lv, {}).get(cost, 0)
            mark = " (!)" if reality != paper else ""
            cells.append(f"{paper:,} \\| {reality:,}{mark}")
        print("| " + " | ".join(cells) + " |")
    print()


if __name__ == "__main__":
    paper = load_table1_csv("data/paper_table1.csv", levels=ALL_LEVELS)
    reality = load_table1_csv("data/reality_table1.csv", levels=ALL_LEVELS)
    compare_and_export(paper, reality, levels=ALL_LEVELS)
    print_markdown_preview(paper, reality, levels=ALL_LEVELS)