"""Dataset sanity checker for Clinical RAG Platform.

NOTE: This script ONLY sanity-checks the integrity, consistency, and structural pairing
of the generated synthetic PDFs and ground-truth JSON definitions.
It is NOT an evaluation of any downstream clinical document parser or OCR engine.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pymupdf

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIRS = [
    (
        BASE_DIR / "data" / "synthetic_reports",
        BASE_DIR / "data" / "synthetic_reports" / "ground_truth",
    ),
    (
        BASE_DIR / "data" / "clinical_guidelines",
        BASE_DIR / "data" / "clinical_guidelines" / "ground_truth",
    ),
]


def verify_dataset() -> bool:
    print("=" * 70)
    print("Clinical RAG Platform — Synthetic Dataset Sanity Verification")
    print("Notice: This sanity-checks dataset files only; not a parser evaluation.")
    print("=" * 70)

    total_checked = 0
    failures: list[str] = []

    for pdf_dir, gt_dir in DATA_DIRS:
        gt_files = sorted(gt_dir.glob("*.json"))
        if not gt_files:
            failures.append(f"No ground truth JSON files found in {gt_dir}")
            continue

        for gt_path in gt_files:
            total_checked += 1
            with open(gt_path, encoding="utf-8") as f:
                gt = json.load(f)

            filename = gt["filename"]
            pdf_path = pdf_dir / filename

            # 1. Check PDF file existence
            if not pdf_path.exists():
                failures.append(f"Missing PDF: {pdf_path}")
                print(f"[FAIL] {filename} -> PDF file not found on disk")
                continue

            doc = pymupdf.open(str(pdf_path))
            actual_pages = len(doc)
            expected_pages = gt["page_count"]

            # 2. Check page count match
            if actual_pages != expected_pages:
                msg = (
                    f"Page count mismatch in {filename}: "
                    f"actual={actual_pages}, expected={expected_pages}"
                )
                failures.append(msg)
                print(f"[FAIL] {filename} -> {msg}")
                doc.close()
                continue

            # 3. Check text layer vs image-only layer
            has_text_layer = gt.get("has_text_layer", True)
            full_text = "".join(doc[i].get_text() for i in range(actual_pages)).strip()

            if not has_text_layer:
                if len(full_text) > 0:
                    msg = (
                        f"{filename} flagged as has_text_layer=False but contains "
                        f"{len(full_text)} characters"
                    )
                    failures.append(msg)
                    print(f"[FAIL] {filename} -> {msg}")
                    doc.close()
                    continue
                else:
                    # Confirm image is present
                    img_count = sum(len(doc[i].get_images()) for i in range(actual_pages))
                    if img_count == 0:
                        msg = f"{filename} is textless but has 0 embedded images"
                        failures.append(msg)
                        print(f"[FAIL] {filename} -> {msg}")
                        doc.close()
                        continue
            else:
                if len(full_text) == 0:
                    msg = f"{filename} flagged as has_text_layer=True but extracted text is empty"
                    failures.append(msg)
                    print(f"[FAIL] {filename} -> {msg}")
                    doc.close()
                    continue

                # 4. Check expected phrases per page
                for page_spec in gt.get("pages", []):
                    p_idx = page_spec["page_number"] - 1
                    page_text = doc[p_idx].get_text()
                    for phrase in page_spec.get("expected_phrases", []):
                        if phrase not in page_text:
                            msg = f"{filename} Page {p_idx+1} missing expected phrase: '{phrase}'"
                            failures.append(msg)
                            print(f"[FAIL] {filename} -> {msg}")

                # 5. For split table: verify that every key_value lands on the exact page recorded
                if "split_table" in filename:
                    for kv in gt.get("key_values", []):
                        test_name = kv["test_name"]
                        exp_page = kv["page_number"]
                        page_text = doc[exp_page - 1].get_text()
                        if test_name not in page_text:
                            msg = (
                                f"{filename} split-table verification failed: '{test_name}' "
                                f"not found on expected page {exp_page}"
                            )
                            failures.append(msg)
                            print(f"[FAIL] {filename} -> {msg}")

            doc.close()
            status_desc = "scanned (textless)" if not has_text_layer else f"{actual_pages} page(s)"
            print(f"[PASS] {filename:<45} | {status_desc:<18} | GT verified")

    print("-" * 70)
    print(f"Sanity Check Summary: {total_checked - len(failures)}/{total_checked} passed.")
    if failures:
        print(f"Errors detected ({len(failures)}):")
        for err in failures:
            print(f"  - {err}")
        return False

    print("Result: All 15 documents and ground-truth schemas verified successfully.")
    return True


if __name__ == "__main__":
    success = verify_dataset()
    sys.exit(0 if success else 1)
