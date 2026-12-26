"""Gate 1.5: Real source-code mutation testing.
Copies src/, scripts/, tests/, and outputs/ into a temporary sandbox, mutates the actual
implementation in src/allocations.py across 4 concrete semantic bugs, and runs the SAME pytest
suite against each mutant to prove every mutant is KILLED.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
PYTEST = Path(sys.executable).parent / "pytest"

MUTANTS = [
    {
        "id": "M1_swap_O_to_S",
        "description": "Mutate src/allocations.py: O_num = E.sum(axis=1) -> E.sum(axis=0) (conflates O with S)",
        "file": "src/allocations.py",
        "old": "O_num = E.sum(axis=1)  # (C, C) [i, j]",
        "new": "O_num = E.sum(axis=0)  # MUTATED: axis=0 (S instead of O)",
    },
    {
        "id": "M2_transpose_O",
        "description": "Mutate src/allocations.py: transpose O weight matrix (O = (O_num / B_j[np.newaxis, :]).T)",
        "file": "src/allocations.py",
        "old": "O = O_num / B_j[np.newaxis, :]",
        "new": "O = (O_num / B_j[np.newaxis, :]).T  # MUTATED: transposed",
    },
    {
        "id": "M3_conflate_set_D_into_E",
        "description": "Mutate src/allocations.py: mask_E drops (kk != jj), misclassifying 2-area Set D as 3-area Set E",
        "file": "src/allocations.py",
        "old": "mask_E = (ii != jj) & (ii != kk) & (kk != jj)",
        "new": "mask_E = (ii != jj) & (ii != kk)  # MUTATED: drops kk != jj",
    },
    {
        "id": "M4_drop_symmetric_return",
        "description": "Mutate src/allocations.py: drop O_sym[j, j] += returned_share (breaks symmetric budget conservation)",
        "file": "src/allocations.py",
        "old": "O_sym[j, j] += returned_share",
        "new": "pass  # MUTATED: dropped returned_share",
    },
    {
        "id": "M5_allow_negative_E_in_five_set",
        "description": "Mutate src/allocations.py: disable negative-entry check in decompose_five_sets",
        "file": "src/allocations.py",
        "old": "if not allow_negative and np.any(E < -tol):",
        "new": "if False:  # MUTATED: disabled negative-E guard",
    },
    {
        "id": "M6_ignore_zero_ties_in_donor_classifier",
        "description": "Mutate src/allocations.py: conflate zero ties into gainers (d_vals >= -tol)",
        "file": "src/allocations.py",
        "old": '"n_net_gainers": int((d_vals > tol).sum()),',
        "new": '"n_net_gainers": int((d_vals >= -tol).sum()),  # MUTATED: conflates ties into gainers',
    },
]


def main():
    results = []
    with tempfile.TemporaryDirectory(prefix="global_vat_gvc_mut_") as tmp:
        root = Path(tmp)
        for sub in ("src", "scripts", "tests", "outputs"):
            shutil.copytree(BASE / sub, root / sub)

        for m in MUTANTS:
            target = root / m["file"]
            orig = target.read_text(encoding="utf-8")
            assert m["old"] in orig, f"Mutation anchor not found for {m['id']}"
            target.write_text(orig.replace(m["old"], m["new"], 1), encoding="utf-8")
            try:
                proc = subprocess.run(
                    [str(PYTEST), "-q", "tests/test_mrio_and_allocations.py"],
                    cwd=root,
                    capture_output=True,
                    text=True,
                )
                killed = proc.returncode != 0
                failed_lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip().startswith("FAILED ")]
                results.append({
                    "mutant_id": m["id"],
                    "description": m["description"],
                    "pytest_exit_code": int(proc.returncode),
                    "killed": bool(killed),
                    "failing_tests": failed_lines,
                })
                print(f"{m['id']}: KILLED={killed} (exit={proc.returncode}, n_failed={len(failed_lines)})")
            finally:
                target.write_text(orig, encoding="utf-8")

    assert all(r["killed"] for r in results), "All real-code mutants must be killed by pytest!"
    (BASE / "outputs" / "MUTATION_AUDIT.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"Real-code mutation audit PASSED: {len(results)}/{len(results)} mutants KILLED by pytest.")


if __name__ == "__main__":
    main()
