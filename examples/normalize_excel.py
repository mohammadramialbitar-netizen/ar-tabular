"""Example: Normalize Arabic columns and export an RTL Excel workbook."""

from pathlib import Path

import pandas as pd

from ar_tabular import NormalizationOptions, export_excel, normalize_dataframe


def main() -> None:
    df = pd.DataFrame(
        {
            "الرقم": ["001", "002", "003"],
            "الاسم": ["أَحْمَدُ محمد", "إبراهيم علي", "فاطمة حسن"],
            "الجهة": ["مديرية التنمية الإدارية", "مديرية الصحة", "مديرية التربية"],
            "القيمة": ["١٢٫٥", "١٬٠٠٠", "٢٥٠"],
        }
    )

    options = NormalizationOptions(normalize_ta_marbuta=False)
    cleaned = normalize_dataframe(
        df,
        columns=["الاسم", "الجهة", "القيمة"],
        options=options,
    )

    out_path = export_excel(
        cleaned,
        Path("normalized_arabic_report.xlsx"),
        sheet_name="البيانات الموحدة",
        rtl=True,
        overwrite=True,
    )
    print(f"Exported RTL workbook to: {out_path}")


if __name__ == "__main__":
    main()
