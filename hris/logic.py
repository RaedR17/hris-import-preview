import csv
import io


REQUIRED_HEADERS = {'employee_id', 'employee_name', 'email', 'manager_id', 'manager_email', 'department'}


def parse_csv(uploaded_file):
    """
    Reads the uploaded file and returns a list of (row_number, row_dict).
    Row numbering: header is row 1, so first data row is row 2.
    utf-8-sig handles a BOM if present, and does nothing if absent.
    Raises ValueError if required headers are missing (malformed file).
    """
    raw_bytes = uploaded_file.read()
    text = raw_bytes.decode('utf-8-sig')
    reader = csv.DictReader(io.StringIO(text))

    fieldnames = set(reader.fieldnames or [])
    missing = REQUIRED_HEADERS - fieldnames
    if missing:
        raise ValueError(f"Missing required column(s): {', '.join(sorted(missing))}")

    rows = []
    for i, row_dict in enumerate(reader, start=2):
        rows.append((i, row_dict))
    return rows


def clean_value(row_dict, key):
    """Get a value from the row, trimmed of whitespace. Never returns None."""
    value = row_dict.get(key) or ''
    return value.strip()


def normalize_row(row_number, row_dict):
    """Turn a raw CSV row into a clean dictionary with normalized values."""
    return {
        'row_number': row_number,
        'employee_id': clean_value(row_dict, 'employee_id'),
        'employee_name': clean_value(row_dict, 'employee_name'),
        'email': clean_value(row_dict, 'email').lower(),
        'manager_id': clean_value(row_dict, 'manager_id'),
        'manager_email': clean_value(row_dict, 'manager_email').lower(),
        'department': clean_value(row_dict, 'department'),
    }


def validate_identities(rows):
    """
    rows: list of (row_number, raw_row_dict) from parse_csv.
    Returns (valid_employees, errors).
    valid_employees: list of normalized employee dicts.
    errors: list of (row_number, message) tuples.
    """
    employees = [normalize_row(rn, r) for rn, r in rows]

    id_counts = {}
    email_counts = {}
    for e in employees:
        if e['employee_id']:
            id_counts[e['employee_id']] = id_counts.get(e['employee_id'], 0) + 1
        if e['email']:
            email_counts[e['email']] = email_counts.get(e['email'], 0) + 1

    valid = []
    errors = []

    for e in employees:
        if not e['employee_id'] or not e['email']:
            errors.append((e['row_number'], "Missing required employee_id or email"))
            continue
        if id_counts[e['employee_id']] > 1:
            errors.append((e['row_number'], f"Duplicate employee_id: {e['employee_id']}"))
            continue
        if email_counts[e['email']] > 1:
            errors.append((e['row_number'], f"Duplicate email: {e['email']}"))
            continue
        valid.append(e)

    return valid, errors

def resolve_managers(valid_employees):
    """
    Mutates each employee dict in place, adding:
      - 'resolved_manager_id': the employee_id of their manager, or None
      - 'manager_error': an error message, or None
    Returns a list of (row_number, error_message) for any manager errors.
    """
    by_id = {e['employee_id']: e for e in valid_employees}
    by_email = {e['email']: e for e in valid_employees}

    errors = []

    for e in valid_employees:
        e['resolved_manager_id'] = None
        e['manager_error'] = None

        has_id = bool(e['manager_id'])
        has_email = bool(e['manager_email'])

        if not has_id and not has_email:
            continue  # root — nothing to resolve

        manager_by_id = by_id.get(e['manager_id']) if has_id else None
        manager_by_email = by_email.get(e['manager_email']) if has_email else None

        if has_id and not manager_by_id:
            e['manager_error'] = f"Manager not found for manager_id: {e['manager_id']}"
        elif has_email and not manager_by_email:
            e['manager_error'] = f"Manager not found for manager_email: {e['manager_email']}"
        elif has_id and has_email and manager_by_id is not manager_by_email:
            e['manager_error'] = "manager_id and manager_email refer to different people"
        else:
            manager = manager_by_id or manager_by_email
            if manager['employee_id'] == e['employee_id']:
                e['manager_error'] = "Employee cannot be their own manager"
            else:
                e['resolved_manager_id'] = manager['employee_id']

        if e['manager_error']:
            errors.append((e['row_number'], e['manager_error']))

    return errors

def compute_roots_and_counts(valid_employees):
    """Returns (roots, report_counts)."""
    roots = [e for e in valid_employees
             if not e['manager_id'] and not e['manager_email']]

    report_counts = {}
    for e in valid_employees:
        mgr_id = e['resolved_manager_id']
        if mgr_id:
            report_counts[mgr_id] = report_counts.get(mgr_id, 0) + 1

    return roots, report_counts


def find_cycles(valid_employees):
    """
    Returns a set of employee_ids that are members of a reporting cycle.
    Walks each employee's manager chain, using a status cache so no
    chain is walked more than once overall.
    """
    by_id = {e['employee_id']: e for e in valid_employees}
    status = {}  # employee_id -> 'not_cyclic' or 'cyclic'
    cyclic_ids = set()

    for start in valid_employees:
        if start['employee_id'] in status:
            continue  # already resolved from a previous walk

        path = []          # employees visited in THIS walk, in order
        path_ids = set()   # for fast "have I seen this id in this walk" checks
        current = start

        while True:
            current_id = current['employee_id']

            if current_id in status:
                # We've reached a node whose fate we already know.
                # Everyone in our current path is not part of a NEW cycle here.
                break

            if current_id in path_ids:
                # We've looped back to something already in THIS walk = cycle found.
                cycle_start_index = path_ids_list_index(path, current_id)
                cycle_members = path[cycle_start_index:]
                lead_in = path[:cycle_start_index]

                for m in cycle_members:
                    status[m['employee_id']] = 'cyclic'
                    cyclic_ids.add(m['employee_id'])
                for m in lead_in:
                    status[m['employee_id']] = 'not_cyclic'
                break

            path.append(current)
            path_ids.add(current_id)

            next_id = current['resolved_manager_id']
            if not next_id or next_id not in by_id:
                # Chain ends here (root, or manager error) — nobody in path is cyclic
                for m in path:
                    status[m['employee_id']] = 'not_cyclic'
                break

            current = by_id[next_id]

    return cyclic_ids


def path_ids_list_index(path, employee_id):
    """Find the index of the employee with this id in the path list."""
    for i, e in enumerate(path):
        if e['employee_id'] == employee_id:
            return i
    return -1

def analyze(uploaded_file):
    rows = parse_csv(uploaded_file)
    total_rows = len(rows)
    valid_employees, identity_errors = validate_identities(rows)
    manager_errors = resolve_managers(valid_employees)
    roots, report_counts = compute_roots_and_counts(valid_employees)
    cyclic_ids = find_cycles(valid_employees)

    all_errors = sorted(identity_errors + manager_errors, key=lambda x: x[0])

    return {
        'total_rows': total_rows,
        'accepted_employees': valid_employees,
        'errors': all_errors,
        'roots': roots,
        'report_counts': report_counts,
        'cyclic_ids': cyclic_ids,
    }