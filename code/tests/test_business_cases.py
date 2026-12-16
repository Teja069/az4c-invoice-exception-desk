"""Offline integration checks; this does not replace live CLI evaluation."""
import json
import tempfile
import unittest
from pathlib import Path

from app.__main__ import score_case
from app.tools import EvidenceTools
from app.workflow import run_case
from test_workflow import ScriptedModel

PACK = Path(__file__).resolve().parents[2]


class BusinessCases(unittest.TestCase):
    def test_ten_expected_business_cases_with_scripted_models(self):
        files = sorted((PACK/'code/tests/cases').glob('*.json'))
        self.assertGreaterEqual(len(files),10)
        for p in files:
            case = json.loads(p.read_text())
            expected = json.loads((PACK/'code/tests/expected'/p.name).read_text())
            evidence = EvidenceTools(PACK).invoice_bundle(case['input']['invoice_id'])
            with self.subTest(case=case['case_id']), tempfile.TemporaryDirectory() as temp:
                result = run_case(case,PACK,Path(temp),ScriptedModel(evidence),progress=lambda _:None)
                self.assertEqual(score_case(result,expected),1)
