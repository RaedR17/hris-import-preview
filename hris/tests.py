from django.test import TestCase
from . import logic
import io


def make_uploaded_file(content):
    return io.BytesIO(content.encode('utf-8'))


class DuplicateIdentityTests(TestCase):
    def test_duplicate_email_invalidates_both_rows(self):
        csv_content = (
            "employee_id,employee_name,email,manager_id,manager_email,department\n"
            "E1,Alice,alice@x.com,,,Eng\n"
            "E2,Bob,alice@x.com,,,Eng\n"
        )
        rows = logic.parse_csv(make_uploaded_file(csv_content))
        valid, errors = logic.validate_identities(rows)

        self.assertEqual(len(valid), 0)
        self.assertEqual(len(errors), 2)


class CycleDetectionTests(TestCase):
    def test_cycle_detected_and_downstream_employee_not_flagged(self):
        csv_content = (
            "employee_id,employee_name,email,manager_id,manager_email,department\n"
            "A,Alice,a@x.com,B,,Eng\n"
            "B,Bob,b@x.com,A,,Eng\n"
            "C,Carol,c@x.com,A,,Eng\n"
        )
        rows = logic.parse_csv(make_uploaded_file(csv_content))
        valid, _ = logic.validate_identities(rows)
        logic.resolve_managers(valid)
        cyclic_ids = logic.find_cycles(valid)

        self.assertEqual(cyclic_ids, {'A', 'B'})
        self.assertNotIn('C', cyclic_ids)