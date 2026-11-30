# Shacharit Attendance Sheet Generator

Turns your FACTS roster export into a printable PDF of weekly attendance
sheets — one page per class, per week: `Name | Grade | City | Mon | Tue | Wed | Thu | Fri`,
plus a notes section at the bottom of each page.

## Setup (VS Code / GitHub Codespaces)

1. Put `generate_sheets.py`, `requirements.txt`, and your roster CSV in the
   same folder.
2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
3. Run it:
   ```
   python3 generate_sheets.py
   ```
   By default this looks for `shacharitData26-27.csv` in the same folder
   and writes `Shacharit_Attendance.pdf` next to it.

## Printing index

Page 1 of the PDF is a printing index: a table listing each week's date
range and the exact page range to print for it (e.g. "Week 1 — Aug 24–28 —
Pages 2–29"). Hand that page to whoever's printing so they don't have to
scroll through looking for the right week.

## When a student changes classes

There's no manual sheet-editing. Just:

1. Re-export the roster CSV from FACTS (or hand-edit the existing one).
2. Re-run the script.

If you don't want to reprint weeks that have already happened or already
been handed out, use `--start-week` to only regenerate what's left:

```
python3 generate_sheets.py --start-week 12
```

(`--start-week` is 0-based — the first week of school is week 0.)

## CSV format expected

The script expects the exact FACTS export columns:

```
LastName, FirstName | City | Grade Level | Class Name | Class Section |
TEACHER | Course Title | CourseID | ClassID | Course Level
```

If FACTS ever changes its export headers, update the `rename` mapping near
the top of `load_roster()` in `generate_sheets.py`.

## Useful options

```
python3 generate_sheets.py --csv other_export.csv --output Spring.pdf
python3 generate_sheets.py --first-day 2027-01-04 --last-day 2027-05-27
python3 generate_sheets.py --start-week 12 --end-week 20
```

Run `python3 generate_sheets.py --help` to see all options.

## Notes on the schedule

- Every calendar week between `--first-day` and `--last-day` gets a full
  Mon–Fri sheet, holidays included (no weeks are skipped).
- Classes are grouped by `ClassID`, so an unmatched student count usually
  means a name/City typo or a null `ClassID` in the CSV — check that first
  if a class page looks empty or short.
