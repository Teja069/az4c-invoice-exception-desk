import json
import tempfile
import unittest
from pathlib import Path

from app.workflow import run_case
from app.model import ModelFailure
from app.policy import findings_for, inspect
from app.tools import EvidenceTools

PACK = Path(__file__).resolve().parents[2]


class ScriptedModel:
    """Test double only: never exposed as a production CLI mode."""
    def __init__(self, evidence, invalid=0):
        self.evidence = evidence
        self.invalid = invalid
        self.calls = []

    def ask(self, role, payload, validate):
        self.calls.append(role)
        if self.invalid:
            raise ModelFailure('Injected invalid response')
        if role == 'orchestrator':
            result = {'agents': ['duplicate', 'vendor_risk', 'matching'] + (['tax'] if self.evidence['po'] and self.evidence['receipts'] else []), 'rationale': 'Investigate applicable policy checks'}
        else:
            result = {'reason_codes': findings_for(role, inspect(self.evidence)), 'explanation': 'Checked evidence against AP-POL', 'citations': [self.evidence['invoice']['invoice_id']]}
        validate(result)
        return result


class WorkflowTests(unittest.TestCase):
    def case(self, name):
        return json.loads((PACK / 'samples' / name).read_text())

    def test_complete_hold_writes_erp_and_letter(self):
        case = self.case('UC1-S02.json')
        evidence = EvidenceTools(PACK).invoice_bundle(case['input']['invoice_id'])
        model = ScriptedModel(evidence)
        with tempfile.TemporaryDirectory() as temp:
            result = run_case(case, PACK, Path(temp), model=model)
            self.assertEqual(result['reason_code'], 'QTY_SHORT')
            rows = (Path(temp) / 'mock_system/erp_payment_status.jsonl').read_text().splitlines()
            self.assertEqual(json.loads(rows[0])['status'], 'hold')
            self.assertTrue((Path(temp) / f"mock_system/outbox/{case['input']['invoice_id']}.md").is_file())
            self.assertIn('orchestrator', model.calls)
            self.assertTrue((Path(temp) / 'code/traces' / (result['trace_id'] + '.jsonl')).is_file())

    def test_failure_never_writes_erp(self):
        case = self.case('UC1-S01.json')
        evidence = EvidenceTools(PACK).invoice_bundle(case['input']['invoice_id'])
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ModelFailure):
                run_case(case, PACK, Path(temp), model=ScriptedModel(evidence, invalid=1))
            self.assertFalse((Path(temp) / 'mock_system/erp_payment_status.jsonl').exists())

    def test_missing_receipt_changes_team(self):
        case = self.case('UC1-S05.json')
        evidence = EvidenceTools(PACK).invoice_bundle(case['input']['invoice_id'])
        model = ScriptedModel(evidence)
        with tempfile.TemporaryDirectory() as temp:
            result = run_case(case, PACK, Path(temp), model=model)
            self.assertEqual(result['reason_code'], 'MISSING_GRN')
            self.assertNotIn('tax', model.calls)


if __name__ == '__main__':
    unittest.main()
