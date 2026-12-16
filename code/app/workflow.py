import json
import uuid
import re
from pathlib import Path

from .model import HostedModel
from .policy import AGENTS, OWNERS, citation_ids, decide, findings_for, inspect
from .storage import Trace, save_decision
from .tools import EvidenceTools


def validate_plan(reply, evidence):
    agents = reply.get('agents')
    if not isinstance(agents, list) or any(not isinstance(a, str) or a not in AGENTS for a in agents) or len(set(agents)) != len(agents):
        raise ValueError('agents must be a unique array from duplicate, vendor_risk, matching, tax')
    required = {'duplicate', 'vendor_risk', 'matching'}
    if evidence['po'] and evidence['receipts']:
        required.add('tax')
    if not required <= set(agents):
        raise ValueError('Missing mandatory checks: ' + ', '.join(sorted(required - set(agents))))
    if not isinstance(reply.get('rationale'), str) or not reply['rationale'].strip():
        raise ValueError('Provide a concise routing rationale')


def policy_sections(text, numbers):
    sections = re.split(r'(?m)^## ', text)
    return '\n\n'.join('## ' + part for part in sections[1:] if part.split('.', 1)[0] in numbers)


def specialist_evidence(agent, e):
    keys = {'duplicate': ['invoice', 'peers', 'policy'],
            'vendor_risk': ['invoice', 'vendor', 'policy'],
            'matching': ['invoice', 'invoice_lines', 'po', 'po_lines', 'receipts', 'grn_lines', 'agreement', 'vendor_email', 'policy'],
            'tax': ['invoice', 'invoice_lines', 'items', 'policy']}[agent]
    result = {key: e[key] for key in keys}
    sections = {'duplicate': {'4'}, 'vendor_risk': {'5'}, 'matching': {'3', '6'}, 'tax': {'3'}}
    result['policy'] = policy_sections(e['policy'], sections[agent])
    return result


def run_case(case, data_dir, repo_dir, model=None, progress=print):
    if not isinstance(case, dict) or not isinstance(case.get('case_id'), str) or not isinstance(case.get('input'), dict):
        raise ValueError('Case requires string case_id and input object')
    trace_id = uuid.uuid4().hex
    root = Path(repo_dir)
    log = Trace(root / 'code/traces' / (trace_id + '.jsonl'))
    log('run_start', case_id=case['case_id'], trace_id=trace_id)
    try:
        tools = EvidenceTools(data_dir, log)
        e = tools.invoice_bundle(case['input'].get('invoice_id'))
        verified = inspect(e)
        model = model or HostedModel(log)
        summary = {'invoice_id': e['invoice']['invoice_id'], 'amount': e['invoice']['total'],
                   'vendor_status': e['vendor']['status'], 'po_exists': bool(e['po']),
                   'receipt_exists': bool(e['receipts']), 'duplicate_candidates': len(e['peers']),
                   'signed_agreement_present': bool(e['agreement'])}
        plan = model.ask('orchestrator', {
            'task': 'Plan this invoice investigation. Choose agents and their execution order. Return {"agents":[names],"rationale":"why"}. '
                    'Available specialists: duplicate (AP-POL 4), vendor_risk (5), matching (3.2-3.4,6), tax (3.5). '
                    'Always include duplicate, vendor_risk, matching; tax is required only if PO and goods receipts exist. '
                    'Prioritize likely decisive risks before expensive matching. The executor may stop on a conclusive escalation or missing documents.',
            'tool': 'invoice_triage', 'summary': summary, 'policy': policy_sections(e['policy'], {'7', '8'}),
            'output_limit': 'Keep rationale to one short sentence.'}, lambda r: validate_plan(r, e))
        log('orchestrator_plan', **plan)
        progress('Orchestrator plan: ' + ' -> '.join(plan['agents']))
        progress('Rationale: ' + plan['rationale'])
        completed, accepted = [], []
        allowed_citations = citation_ids(e)
        cited = set()
        for agent in plan['agents']:
            expected = findings_for(agent, verified)
            def validate(reply):
                codes = reply.get('reason_codes')
                if not isinstance(codes, list) or any(not isinstance(c, str) for c in codes) or len(set(codes)) != len(codes):
                    raise ValueError('reason_codes must be an array of unique strings')
                if set(codes) != set(expected):
                    if 'UNKNOWN_PO' in expected and 'MISSING_GRN' in codes:
                        raise ValueError('The PO does not exist, so delivery checks are not applicable. Report UNKNOWN_PO only; MISSING_GRN requires an existing PO.')
                    raise ValueError('Findings disagree with independent policy verification; recheck quantities, dates, signed revisions, tax and exact duplicate rules')
                if not isinstance(reply.get('explanation'), str) or not reply['explanation'].strip():
                    raise ValueError('Missing explanation')
                citations = reply.get('citations')
                if not isinstance(citations, list) or not citations or any(not isinstance(c, str) or c not in allowed_citations for c in citations):
                    raise ValueError('Citation format invalid. Copy exact strings from allowed_citations in the task, without prefixes/suffixes or combining IDs.')
            response = model.ask(agent, {
                'task': 'Independently check your assigned AP-POL sections. Return {"reason_codes":[],"explanation":"short evidence-based explanation","citations":["exact record ID"]}. '
                        'Use only these possible exception codes: ' + ', '.join(sorted(OWNERS[agent])) + '. '
                        'Return empty reason_codes if these checks pass. List all applicable assigned codes. '
                        'Citation policy section format: AP-POL#3.2. Amounts are INR. Price tolerance is inclusive +/-2%; GST rounding tolerance INR 1. '
                        'If PO is absent, report UNKNOWN_PO only: receipt, quantity and price checks require an existing PO. '
                        'If PO exists but all GRNs are absent, report MISSING_GRN without inventing quantity/price findings. '
                        'Signed revisions replace PO price only from their effective date. '
                        'Copy citations verbatim from allowed_citations, never combine IDs or add source prefixes.',
                'allowed_citations': sorted(allowed_citations),
                'tool_results': specialist_evidence(agent, e)}, validate)
            completed.append(agent)
            cited.update(response['citations'])
            accepted.extend(f for f in verified if f['reason_code'] in response['reason_codes'])
            log('specialist_verified', agent=agent, **response)
            progress(f"  {agent}: {', '.join(response['reason_codes']) or 'checks passed'}")
            reasons = {f['reason_code'] for f in accepted}
            # Only skip checks that cannot outrank an already verified reason.
            stop = ('DUPLICATE' in reasons or
                    ('duplicate' in completed and 'vendor_risk' in completed and reasons & {'VENDOR_BLOCKED', 'BANK_CHANGE_RISK'}) or
                    ({'duplicate', 'vendor_risk', 'matching'} <= set(completed) and reasons & {'UNKNOWN_PO', 'MISSING_GRN'}))
            if stop:
                log('orchestrator_short_circuit', completed=completed, skipped=[a for a in plan['agents'] if a not in completed], rationale='Remaining checks cannot outrank verified main reason under AP-POL 7.1')
                break
        result = {'case_id': case['case_id'], **decide(e, accepted), 'trace_id': trace_id,
                  'agents_run': completed, 'mode': 'live_models', 'part': 'A'}
        result['citations'] = sorted(set(result['citations']) | cited)
        save_decision(root, result, e)
        log('decision_saved', result=result)
        progress(f"Saved: {result['decision']} / {result['reason_code']} / INR {result['amount']:.2f}")
        return result
    except Exception as exc:
        log('run_failed', error_type=type(exc).__name__, error=str(exc))
        raise
