
from pathlib import Path
from datetime import datetime

import pandas as pd
from sqlalchemy import text
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from src.database import engine


ROOT_DIR = Path(__file__).resolve().parents[2]
REPORT_DIR = ROOT_DIR / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

REPORT_QUERIES = {
    "Booking Summary": """
        SELECT * FROM staypulse.vw_booking_summary
    """,
    "Daily Occupancy": """
        SELECT * FROM staypulse.vw_daily_occupancy
    """,
    "Room Revenue": """
        SELECT * FROM staypulse.vw_daily_room_revenue
    """,
    "Payment Summary": """
        SELECT * FROM staypulse.vw_payment_summary
    """,
    "Guest Reviews": """
        SELECT * FROM staypulse.vw_review_summary
    """,
    "Weekly Top Issues": """
        SELECT * FROM staypulse.vw_weekly_top_issues
        ORDER BY week_start DESC,
                 physical_property_id, issue_rank
    """,
    "Digital Adoption": """
        SELECT * FROM staypulse.vw_digital_adoption
    """,
    "Smart Lock Health": """
        SELECT * FROM staypulse.vw_smart_lock_health
    """,
    "Communication SLA": """
        SELECT * FROM staypulse.vw_communication_sla
    """,
    "Complaint Performance": """
        SELECT * FROM staypulse.vw_complaint_performance
    """
}


def fetch_data():
    datasets = {}

    with engine.connect() as connection:
        for sheet_name, query in REPORT_QUERIES.items():
            df = pd.read_sql(text(query), connection)

            # Excel does not support timezone-aware dates.
            for column in df.columns:
                if isinstance(df[column].dtype, pd.DatetimeTZDtype):
                    df[column] = (
                        df[column].dt.tz_convert("UTC")
                        .dt.tz_localize(None)
                    )

            datasets[sheet_name] = df
            print(f"{sheet_name}: {len(df):,} records")

    return datasets


def build_summary(datasets):
    occupancy = datasets["Daily Occupancy"]
    reviews = datasets["Guest Reviews"]
    digital = datasets["Digital Adoption"]
    locks = datasets["Smart Lock Health"]

    srn = occupancy["srn"].sum()
    urn = occupancy["urn"].sum()

    eligible = digital["eligible_events"].sum()
    completed = digital["completed_precheckins"].sum()

    live_locks = locks[
        locks["operational_status"] == "Live"
    ]

    metrics = [
        ("Total Bookings",
         len(datasets["Booking Summary"]), "Count"),

        ("Contracted Room Nights",
         occupancy["crn"].sum(), "Count"),

        ("Sellable Room Nights", srn, "Count"),

        ("Used Room Nights", urn, "Count"),

        ("Occupancy",
         urn / srn if srn else None, "Percentage"),

        ("Total Reviews", len(reviews), "Count"),

        ("Average Guest Rating",
         reviews["normalized_rating"].mean(), "Out of 10"),

        ("Eligible Check-ins", eligible, "Count"),

        ("Completed Pre-check-ins", completed, "Count"),

        ("Digital Adoption",
         completed / eligible if eligible else None,
         "Percentage"),

        ("Live Smart Locks", len(live_locks), "Count"),

        ("Low Battery Locks",
         (live_locks["battery_level"] <= 20).sum(), "Count"),

        ("Communication SLA Records",
         len(datasets["Communication SLA"]), "Count"),

        ("Complaint Records",
         len(datasets["Complaint Performance"]), "Count")
    ]

    return pd.DataFrame(
        metrics,
        columns=["Metric", "Value", "Unit"]
    )


def format_sheet(worksheet):
    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = worksheet.dimensions

    worksheet.sheet_view.showGridLines = False

    for cell in worksheet[1]:
        cell.fill = PatternFill(
            fill_type="solid",
            fgColor="17365D"
        )
        cell.font = Font(
            color="FFFFFF",
            bold=True
        )
        cell.alignment = Alignment(
            horizontal="center",
            vertical="center"
        )

    worksheet.row_dimensions[1].height = 28

    for column in worksheet.columns:
        max_length = max(
            len(str(cell.value))
            if cell.value is not None else 0
            for cell in column
        )

        column_letter = get_column_letter(
            column[0].column
        )

        worksheet.column_dimensions[
            column_letter
        ].width = min(max(max_length + 3, 14), 55)

    for row in worksheet.iter_rows(min_row=2):
        for cell in row:
            if cell.row % 2 == 0:
                cell.fill = PatternFill(
                    fill_type="solid",
                    fgColor="F0F4F8"
                )


def generate_report():
    print("Generating StayPulse Excel report...\n")

    datasets = fetch_data()
    summary = build_summary(datasets)

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    output_file = (
        REPORT_DIR /
        f"StayPulse_Operations_Report_{timestamp}.xlsx"
    )

    with pd.ExcelWriter(
        output_file,
        engine="openpyxl"
    ) as writer:

        summary.to_excel(
            writer,
            sheet_name="Executive Summary",
            index=False
        )

        for sheet_name, df in datasets.items():
            df.to_excel(
                writer,
                sheet_name=sheet_name,
                index=False
            )

        for worksheet in writer.book.worksheets:
            format_sheet(worksheet)

        summary_sheet = writer.book["Executive Summary"]

        for row in range(2, summary_sheet.max_row + 1):
            unit = summary_sheet.cell(row, 3).value
            value_cell = summary_sheet.cell(row, 2)

            if unit == "Percentage":
                value_cell.number_format = "0.00%"
            elif unit == "Count":
                value_cell.number_format = "#,##0"
            else:
                value_cell.number_format = "0.00"

        summary_sheet.column_dimensions["A"].width = 36
        summary_sheet.column_dimensions["B"].width = 20

    print("\nReport generated successfully!")
    print(f"Location: {output_file}")


if __name__ == "__main__":
    generate_report()
