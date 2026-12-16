import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
    temp.replace(path)


class Trace:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def __call__(self, event, **fields):
        text = json.dumps({'time': timestamp(), 'event': event, **fields}, ensure_ascii=False, default=str)
        for name in ('GROQ_API_KEY', 'GEMINI_API_KEY'):
            key = os.environ.get(name)
            if key:
                text = text.replace(key, '[REDACTED]')
        text = re.sub(r'gsk_[A-Za-z0-9]{20,}|AIza[\w-]{30,}|sk-[\w-]{20,}', '[REDACTED]', text)
        with self.path.open('a', encoding='utf-8') as stream:
            stream.write(text + '\n')


def save_decision(root, result, evidence):
    folder = Path(root) / 'mock_system'
    folder.mkdir(parents=True, exist_ok=True)
    invoice_id = evidence['invoice']['invoice_id']
    if result['decision'] == 'hold':
        outbox = folder / 'outbox'
        outbox.mkdir(exist_ok=True)
        details = '\n'.join('- ' + line['details'] for line in result['lines'])
        text = (f'# Invoice {invoice_id}: payment on hold\n\nDear {evidence["vendor"]["name"]},\n\n'
                f'We have held your invoice for INR {result["amount"]:.2f}.\n\n{details}\n\n'
                'Please send a corrected invoice or credit note for quantity, price or tax differences; '
                'for a delivery discrepancy, provide proof of delivery so stores can verify and post the GRN.\n\nAccounts Payable\n')
        (outbox / (invoice_id + '.md')).write_text(text, encoding='utf-8')
    record = {'invoice_id': invoice_id, 'status': result['decision'], 'reason': result['reason_code'],
              'amount': result['amount'], 'needs_human': result['needs_human'],
              'approval_mode': 'part_a_no_human_gate', 'trace_id': result['trace_id'], 'time': timestamp()}
    with (folder / 'erp_payment_status.jsonl').open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(record) + '\n')
