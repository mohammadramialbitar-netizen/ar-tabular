"""Example: Detect fuzzy Arabic duplicate candidates and export a multi-sheet report."""

from pathlib import Path

import pandas as pd

from ar_tabular import export_excel, find_dataframe_duplicates, normalize_dataframe


def main() -> None:
    df = pd.DataFrame(
        {
            "الاسم": [
                "أحمد محمد علي",
                "احمد محمد على",
                "إبراهيم خالد",
                "ابراهيم خالد",
                "سارة محمود",
            ],
            "المدينة": ["حلب", "حلب", "دمشق", "دمشق", "حمص"],
        }
    )

    cleaned = normalize_dataframe(df, columns=["الاسم"])
    duplicates = find_dataframe_duplicates(df, column="الاسم", threshold=0.90)

    out_path = export_excel(
        {"البيانات": cleaned, "التكرارات المحتملة": duplicates},
        Path("arabic_duplicates_report.xlsx"),
        rtl=True,
        overwrite=True,
    )
    print(f"Found {len(duplicates)} duplicate candidate pairs -> {out_path}")


if __name__ == "__main__":
    main()
