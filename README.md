# HRIS Import Preview

A small Django web app that lets a user upload an HRIS CSV export and view an
import preview: row counts, validation errors with source row numbers, root
employees, managers with direct-report counts, and employees involved in a
reporting cycle. No data is written to a database — this is analysis-only.

## Setup and run instructions

1. Clone or unzip this repository, then move into the project folder:
   ```
   cd hris-import-preview
   ```

2. Create and activate a virtual environment:
   ```
   python -m venv venv
   venv\Scripts\Activate.ps1      # Windows PowerShell
   ```

3. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

4. Run the development server:
   ```
   python manage.py runserver
   ```

5. Open a browser to `http://127.0.0.1:8000/`, choose a CSV file, and click
   Upload.

## Test instructions

Run the automated tests with:
```
python manage.py test
```

This runs two focused tests covering the two behaviors most likely to be
gotten wrong: duplicate identity handling (both rows with a duplicated
employee_id/email must be invalidated, not just the second one) and cycle
detection (only actual cycle members are flagged, not employees who merely
report into a cycle).

## Assumptions

- The uploaded file's content — not its filename or extension — determines
  whether it's treated as valid. A correctly-formatted CSV is accepted even
  if named `.txt`, and a malformed file is rejected even if named `.csv`.
  Validating structure rather than filename felt more robust for a real
  data-import tool.
- Row order in the file doesn't matter. All valid employees are indexed by
  ID and email before any manager relationship is resolved, so managers can
  appear before or after their direct reports in the source file.
- An employee with a manager error (not found, conflicting id/email
  references, or self-management) is still counted as an accepted employee,
  but does not produce a reporting relationship and is not treated as a
  root, per the exercise's stated rules.

## Known limitations

- **Encoding**: only UTF-8 (with or without a byte-order mark) is
  supported. A file saved in a different encoding, such as Windows-1252
  from an Excel export, fails with a clear decode error rather than being
  auto-detected and read. A fallback encoding attempt or a detection
  library (e.g. `chardet`) would fix this.
- **Memory usage**: the entire file is read and held in memory as Python
  objects for the duration of the analysis. This comfortably handles files
  approaching 100,000 rows, but doesn't scale to arbitrarily large files or
  give progress feedback on very large uploads. A production version would
  stream the file in chunks or process it as a background job.
- **No pagination**: the results page renders every error, root, manager,
  and cyclic employee in a single flat list. Fine at the scale this tool is
  meant for, but would get unwieldy with a file containing thousands of
  errors.

## Design notes

- Parsing, validation, and hierarchy logic live in `hris/logic.py`, kept
  completely separate from Django views so they can be tested directly with
  plain Python objects, without driving a browser.
- Duplicate `employee_id`/`email` detection is done in two passes: first
  counting occurrences across the whole file, then flagging any row whose
  count is greater than one. A single pass can't correctly do this, since a
  row can't be known to be a duplicate until every row has been seen.
- Cycle detection walks each employee's manager chain iteratively (not
  recursively, to avoid Python's recursion limit on long chains), caching
  each employee's resolved status (`cyclic` / `not_cyclic`) so no chain is
  walked more than once overall. This keeps cycle detection at O(n) time
  and O(n) space for n employees, rather than the O(n²) worst case of
  re-walking full chains from every starting point.

## Approximate time spent

About 70–80 minutes on implementation, within the suggested 90-minute budget.

## AI tools used

Used Claude (Anthropic) as a coding assistant while building this. I
reviewed, tested, and hand-traced the logic against the sample data at each
stage rather than accepting generated code as-is — for example, manually
tracing DIV-1701 → DIV-1702 → DIV-1703 → DIV-1701 in the sample file to
confirm the cycle-detection output was actually correct before trusting it,
and separately confirming that an employee who merely reports into that
cycle (rather than being part of it) is correctly excluded.

One specific decision I pushed back on: an early draft of the cycle
detection was closer to a straightforward recursive walk. I asked for an
iterative version instead, since a recursive approach risks hitting
Python's recursion limit on a very long, degenerate manager chain (e.g. a
file approaching 100,000 rows with one long reporting line) — the current
version uses an explicit loop with a status cache instead, which also
keeps the algorithm at O(n) rather than risking repeated re-walking of the
same chains.

I also caught and debugged a real issue myself during development: a
template file ended up missing its outer HTML structure after an edit,
which caused the page to render blank. I diagnosed this by checking the
raw HTTP response with curl (confirming the server was returning a
near-empty response rather than a browser/connection issue), then
inspecting and rewriting the template file directly.
