#!/usr/bin/env python3
"""
Shacharit Attendance Sheet Generator
=====================================

Reads the FACTS SIS export CSV (LastName/FirstName, City, Grade Level,
Class Name, Class Section, TEACHER, Course Title, CourseID, ClassID)
and produces a single printable PDF with one page per class, per week:
Name | Grade | City | Mon | Tue | Wed | Thu | Fri, plus a notes area.

RE-RUN THIS ANY TIME ROSTERS CHANGE. There's no manual sheet-editing --
just re-export the CSV from FACTS (or hand-edit it) and run the script
again. Use --start-week to only regenerate weeks that haven't been
printed/used yet, instead of the whole year.

USAGE
-----
    python3 generate_sheets.py
    python3 generate_sheets.py --csv my_export.csv --output Fall.pdf
    python3 generate_sheets.py --start-week 12
    python3 generate_sheets.py --first-day 2027-01-04 --last-day 2027-05-27

SETUP (VS Code / GitHub Codespaces)
------------------------------------
    pip install -r requirements.txt
    python3 generate_sheets.py
"""

import argparse
import datetime
import sys
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

DAY_ABBR = ["Mon", "Tue", "Wed", "Thu", "Fri"]

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_CSV = SCRIPT_DIR / "shacharitData26-27.csv"
DEFAULT_OUTPUT = SCRIPT_DIR / "Shacharit_Attendance.pdf"
DEFAULT_FIRST_DAY = datetime.date(2026, 8, 26)
DEFAULT_LAST_DAY = datetime.date(2027, 5, 27)


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_roster(csv_path: Path) -> pd.DataFrame:
    """Load and clean the FACTS export. Expects these exact columns:
    'LastName, FirstName', 'City', 'Grade Level', 'Class Name',
    'Class Section', 'TEACHER', 'Course Title', 'CourseID', 'ClassID'.
    """
    df = pd.read_csv(csv_path)
    df.columns = [c.strip() for c in df.columns]

    required = {
        "LastName, FirstName", "City", "Grade Level", "Class Section",
        "TEACHER", "Course Title", "ClassID",
    }
    missing = required - set(df.columns)
    if missing:
        sys.exit(f"ERROR: CSV is missing expected column(s): {sorted(missing)}")

    df = df.rename(columns={
        "LastName, FirstName": "Name",
        "Grade Level": "Grade",
        "Class Section": "Section",
        "TEACHER": "Teacher",
        "Course Title": "CourseTitle",
    })
    df["Grade"] = df["Grade"].astype(int).astype(str)
    df["City"] = df["City"].astype(str).str.strip().str.title()
    df["CourseTitle"] = df["CourseTitle"].str.strip()
    df["Name"] = df["Name"].str.strip()
    df = df.sort_values(["CourseTitle", "Section", "Name"])
    return df


def build_class_groups(df: pd.DataFrame) -> list:
    """One entry per ClassID (a class section), each with its own roster."""
    groups = []
    for class_id, g in df.groupby("ClassID", sort=False):
        first = g.iloc[0]
        groups.append({
            "class_id": class_id,
            "course_title": first["CourseTitle"],
            "section": first["Section"],
            "teacher": first["Teacher"],
            "students": g[["Name", "Grade", "City"]].to_dict("records"),
        })
    groups.sort(key=lambda x: (x["course_title"], x["section"]))
    return groups


# ---------------------------------------------------------------------------
# Week calculation
# ---------------------------------------------------------------------------

def build_week_list(first_day: datetime.date, last_day: datetime.date) -> list:
    """Full Mon-Fri weeks covering first_day through last_day, regardless
    of holidays/breaks (every week gets a sheet, no skipping)."""
    monday0 = first_day - datetime.timedelta(days=first_day.weekday())
    friday_last = last_day + datetime.timedelta(days=(4 - last_day.weekday()))
    weeks = []
    cur = monday0
    while cur <= friday_last:
        weeks.append(cur)
        cur += datetime.timedelta(days=7)
    return weeks


# ---------------------------------------------------------------------------
# PDF rendering
# ---------------------------------------------------------------------------

def make_styles():
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "SheetTitle", parent=styles["Heading1"], fontSize=15,
        alignment=TA_LEFT, spaceAfter=2,
    )
    sub_style = ParagraphStyle(
        "SheetSub", parent=styles["Normal"], fontSize=10.5,
        alignment=TA_LEFT, spaceAfter=1, textColor=colors.HexColor("#333333"),
    )
    week_style = ParagraphStyle(
        "WeekLabel", parent=styles["Normal"], fontSize=10.5,
        alignment=TA_LEFT, spaceAfter=8, textColor=colors.HexColor("#333333"),
    )
    return title_style, sub_style, week_style


def build_class_page(class_group: dict, week_monday: datetime.date, styles) -> list:
    title_style, sub_style, week_style = styles
    friday = week_monday + datetime.timedelta(days=4)
    day_dates = [week_monday + datetime.timedelta(days=i) for i in range(5)]

    story = []
    story.append(Paragraph("Shacharit Attendance", title_style))
    story.append(Paragraph(
        f"{class_group['course_title']} &nbsp;&mdash;&nbsp; Section {class_group['section']}"
        f" &nbsp;&mdash;&nbsp; Rabbi/Teacher: {class_group['teacher']}",
        sub_style,
    ))
    story.append(Paragraph(
        f"Week of {week_monday.strftime('%B %-d, %Y')} &ndash; {friday.strftime('%B %-d, %Y')}",
        week_style,
    ))

    header = ["Name", "Grade", "City"] + [
        f"{DAY_ABBR[i]}<br/>{day_dates[i].strftime('%-m/%-d')}" for i in range(5)
    ]
    cell_style = ParagraphStyle("cell", fontSize=8.5, alignment=TA_CENTER, leading=10)
    name_style = ParagraphStyle("namecell", fontSize=9, alignment=TA_LEFT, leading=11)
    header_style = ParagraphStyle("header", fontSize=8.5, alignment=TA_CENTER,
                                   leading=10, textColor=colors.white)

    table_data = [[Paragraph(h, header_style) for h in header]]
    for s in class_group["students"]:
        table_data.append([
            Paragraph(s["Name"], name_style),
            Paragraph(s["Grade"], cell_style),
            Paragraph(s["City"], cell_style),
            "", "", "", "", "",
        ])

    col_widths = [2.15 * inch, 0.5 * inch, 1.15 * inch] + [0.62 * inch] * 5
    row_heights = [0.34 * inch] + [0.27 * inch] * len(class_group["students"])

    tbl = Table(table_data, colWidths=col_widths, rowHeights=row_heights, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
        ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#999999")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f2f2")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    story.append(tbl)

    story.append(Spacer(1, 0.12 * inch))
    reminders_title_style = ParagraphStyle("remindtitle", fontSize=9.5,
                                            fontName="Helvetica-Bold",
                                            textColor=colors.HexColor("#333333"),
                                            spaceAfter=2)
    reminders_style = ParagraphStyle("remind", fontSize=8.5,
                                      textColor=colors.HexColor("#333333"),
                                      leading=11, spaceAfter=1)
    reminder_lines = [
        "P or a check - 8:15",
        "L- After 8:15 until 8:25 -L",
        "AT - After 8:25 but you see the student",
        "A - Don't see the student at all",
        "Students have 5 minutes from the arrival of the bus to get to their davening",
    ]
    story.append(Paragraph("Reminders!", reminders_title_style))
    for line in reminder_lines:
        story.append(Paragraph(line, reminders_style))

    story.append(PageBreak())
    return story


def build_index_page(weeks: list, num_classes: int, week_num_offset: int, styles) -> list:
    """A single printing-index page listing which page range to print for
    each week, so an admin doesn't have to open the whole PDF to find it."""
    title_style, sub_style, _week_style = styles

    story = []
    story.append(Paragraph("Shacharit Attendance &mdash; Printing Index", title_style))
    story.append(Paragraph(
        "Each week below is one continuous page range in this PDF. "
        "Print that range to hand out that week's sheets.",
        sub_style,
    ))
    story.append(Spacer(1, 0.14 * inch))

    header_style = ParagraphStyle("idxheader", fontSize=9, alignment=TA_CENTER,
                                   leading=11, textColor=colors.white)
    cell_style = ParagraphStyle("idxcell", fontSize=8.5, alignment=TA_CENTER, leading=10)

    header = ["Week #", "Week Of", "Pages to Print"]
    table_data = [[Paragraph(h, header_style) for h in header]]

    start_page = 2  # page 1 is this index page
    for i, week_monday in enumerate(weeks):
        friday = week_monday + datetime.timedelta(days=4)
        week_num = week_num_offset + i + 1
        end_page = start_page + num_classes - 1
        table_data.append([
            Paragraph(str(week_num), cell_style),
            Paragraph(
                f"{week_monday.strftime('%b %-d')} &ndash; {friday.strftime('%b %-d, %Y')}",
                cell_style,
            ),
            Paragraph(f"{start_page}&ndash;{end_page}", cell_style),
        ])
        start_page = end_page + 1

    col_widths = [0.9 * inch, 3.4 * inch, 1.6 * inch]
    row_heights = [0.3 * inch] + [0.2 * inch] * len(weeks)

    tbl = Table(table_data, colWidths=col_widths, rowHeights=row_heights, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
        ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#999999")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f2f2")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]))
    story.append(tbl)
    story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_date(s: str) -> datetime.date:
    return datetime.datetime.strptime(s, "%Y-%m-%d").date()


def parse_args():
    p = argparse.ArgumentParser(
        description="Generate Shacharit attendance sheets (PDF) from a FACTS roster CSV.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--csv", type=Path, default=DEFAULT_CSV,
                    help=f"Path to roster CSV (default: {DEFAULT_CSV.name})")
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT,
                    help=f"Output PDF path (default: {DEFAULT_OUTPUT.name})")
    p.add_argument("--first-day", type=parse_date, default=DEFAULT_FIRST_DAY,
                    help="First day of school, YYYY-MM-DD (default: 2026-08-26)")
    p.add_argument("--last-day", type=parse_date, default=DEFAULT_LAST_DAY,
                    help="Last day of school, YYYY-MM-DD (default: 2027-05-27)")
    p.add_argument("--start-week", type=int, default=0,
                    help="0-based index of the first week to include. "
                         "Use this to regenerate only upcoming weeks "
                         "(e.g. --start-week 12 skips the first 12 weeks) "
                         "instead of reprinting the whole year.")
    p.add_argument("--end-week", type=int, default=None,
                    help="0-based index of the last week to include (inclusive). "
                         "Default: through the last week of the year.")
    return p.parse_args()


def main():
    args = parse_args()

    if not args.csv.exists():
        sys.exit(f"ERROR: CSV not found at {args.csv}")

    df = load_roster(args.csv)
    class_groups = build_class_groups(df)
    weeks = build_week_list(args.first_day, args.last_day)

    end_index = args.end_week + 1 if args.end_week is not None else None
    weeks = weeks[args.start_week:end_index]

    if not weeks:
        sys.exit("ERROR: No weeks selected -- check --start-week/--end-week.")

    total_students = sum(len(g["students"]) for g in class_groups)
    print(f"{len(class_groups)} classes, {total_students} students, "
          f"{len(weeks)} week(s) -> {len(class_groups) * len(weeks)} pages")
    print(f"Weeks: {weeks[0]} through {weeks[-1]}")

    styles = make_styles()
    doc = SimpleDocTemplate(
        str(args.output), pagesize=letter,
        topMargin=0.45 * inch, bottomMargin=0.45 * inch,
        leftMargin=0.55 * inch, rightMargin=0.55 * inch,
    )

    story = build_index_page(weeks, len(class_groups), args.start_week, styles)
    for week_monday in weeks:
        for class_group in class_groups:
            story.extend(build_class_page(class_group, week_monday, styles))

    doc.build(story)
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
