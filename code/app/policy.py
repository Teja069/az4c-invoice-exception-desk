"""Deterministic verification of model findings against AP-POL 4.2."""
import re
from datetime import date, datetime
from decimal import Decimal

ORDER = ['DUPLICATE', 'VENDOR_BLOCKED', 'BANK_CHANGE_RISK', 'UNKNOWN_PO',
         'MISSING_GRN', 'QTY_SHORT', 'PRICE_VARIANCE', 'GST_MISMATCH']
AGENTS = ['duplicate', 'vendor_risk', 'matching', 'tax']
OWNERS = {'duplicate': {'DUPLICATE'}, 'vendor_risk': {'VENDOR_BLOCKED', 'BANK_CHANGE_RISK'},
          'matching': {'UNKNOWN_PO', 'MISSING_GRN', 'QTY_SHORT', 'PRICE_VARIANCE'}, 'tax': {'GST_MISMATCH'}}


def dec(value):
    return Decimal(str(value))


def signed_prices(text, invoice_date):
    if not re.search(r'\*\*Status:\*\*\s*Signed by both parties', text, re.I):
        return {}, []
    prices = {}
    for row in text.splitlines():
        cols = [c.strip() for c in row.strip().strip('|').split('|')]
        if len(cols) != 4 or not re.fullmatch(r'IT-\d+', cols[0]):
            continue
        effective = datetime.strptime(cols[3], '%d %B %Y').date()
        if date.fromisoformat(invoice_date) >= effective:
            prices[cols[0]] = dec(re.sub(r'[^\d.]', '', cols[2]))
    ids = re.findall(r'AGR-\d+', text[:200]) if prices else []
    return prices, ids


def inspect(e):
    inv, vendor = e['invoice'], e['vendor']
    findings = []
    def add(code, citations, details):
        findings.append({'reason_code': code, 'citations': sorted(set(citations)), 'details': details})
    norm = lambda s: re.sub(r'[\s\-/]', '', s).casefold()
    for peer in e['peers']:
        same_amount = dec(peer['total']) == dec(inv['total'])
        days = abs((date.fromisoformat(peer['invoice_date']) - date.fromisoformat(inv['invoice_date'])).days)
        if same_amount and (norm(peer['vendor_invoice_no']) == norm(inv['vendor_invoice_no']) or days <= 7):
            add('DUPLICATE', [peer['invoice_id'], inv['invoice_id'], 'AP-POL#4.1'], f"Same vendor/amount and normalized number or date within 7 days: {peer['invoice_id']}")
    if vendor['status'].casefold() == 'blocked':
        add('VENDOR_BLOCKED', [vendor['vendor_id'], 'AP-POL#5.2'], 'Vendor is blocked')
    changed = vendor.get('bank_account_changed_on')
    if changed:
        age = (date.fromisoformat(inv['invoice_date']) - date.fromisoformat(changed)).days
        if 0 <= age <= 30 and dec(inv['total']) > 500000:
            add('BANK_CHANGE_RISK', [vendor['vendor_id'], 'AP-POL#5.1'], f'Bank changed {age} days before invoice above INR 500000')
    if not e['po']:
        add('UNKNOWN_PO', [inv['po_id'], 'AP-POL#6.2'], 'PO is not present')
    elif e['po'][0]['vendor_id'] != inv['vendor_id']:
        raise ValueError('Invoice vendor differs from PO vendor; manual investigation required')
    elif not e['receipts']:
        add('MISSING_GRN', [inv['po_id'], 'AP-POL#6.1'], 'No goods receipt recorded')
    else:
        prices, agreements = signed_prices(e['agreement'], inv['invoice_date'])
        po_lines = {r['line_no']: r for r in e['po_lines']}
        invoice_quantities = {}
        for line in e['invoice_lines']:
            key = (line['po_line_no'], line['item_code'])
            invoice_quantities[key] = invoice_quantities.get(key, dec(0)) + dec(line['qty'])
        for line in e['invoice_lines']:
            po = po_lines.get(line['po_line_no'])
            if not po or po['item_code'] != line['item_code']:
                raise ValueError('Missing or inconsistent PO line; manual investigation required')
            receipts = [r for r in e['grn_lines'] if r['po_line_no'] == line['po_line_no'] and r['item_code'] == line['item_code']]
            qty = sum(dec(r['qty_received']) for r in receipts)
            cites = [line['line_id'], inv['po_id']] + [r['grn_id'] for r in receipts]
            invoiced = invoice_quantities[(line['po_line_no'], line['item_code'])]
            if invoiced > qty:
                add('QTY_SHORT', cites + ['AP-POL#3.2'], f"{line['line_id']}: line quantity {line['qty']}; total invoiced for PO line {line['po_line_no']}: {invoiced}, received {qty}")
            price = prices.get(line['item_code'], dec(po['unit_price']))
            if abs(dec(line['unit_price']) - price) > abs(price) * dec('0.02'):
                add('PRICE_VARIANCE', cites + agreements + ['AP-POL#3.3', 'AP-POL#3.4'], f"{line['line_id']}: invoiced price {line['unit_price']}, approved price {price}")
    items = {r['item_code']: r['gst_rate'] for r in e['items']}
    for line in e['invoice_lines']:
        if line['item_code'] not in items:
            raise ValueError('Item master missing; cannot validate GST')
        calculated = (dec(line['line_amount']) * dec(items[line['item_code']]) / 100).quantize(dec('0.01'))
        if dec(line['gst_rate']) != dec(items[line['item_code']]) or abs(dec(line['gst_amount']) - calculated) > 1:
            add('GST_MISMATCH', [line['line_id'], line['item_code'], 'AP-POL#3.5'], f"{line['line_id']}: invoiced GST rate {line['gst_rate']}%, amount INR {line['gst_amount']}; expected rate {items[line['item_code']]}%, amount INR {calculated}")
    if abs(dec(inv['gst_amount']) - sum(dec(r['gst_amount']) for r in e['invoice_lines'])) > 1:
        expected_gst = sum(dec(r['gst_amount']) for r in e['invoice_lines'])
        add('GST_MISMATCH', [inv['invoice_id'], 'AP-POL#3.5'], f"Invoice header GST INR {inv['gst_amount']}; expected sum of line GST INR {expected_gst} (rounding tolerance INR 1)")
    return findings


def findings_for(agent, findings):
    return sorted({f['reason_code'] for f in findings if f['reason_code'] in OWNERS[agent]}, key=ORDER.index)


def citation_ids(e):
    """Allow exact evidence IDs, including policy sections for passing checks."""
    ids = {'AP-POL'}
    for key in ['invoice','vendor','invoice_lines','po','po_lines','receipts','grn_lines','peers','items']:
        rows = e[key] if isinstance(e[key],list) else [e[key]]
        for row in rows:
            ids.update(str(v) for k,v in row.items() if k in {'invoice_id','vendor_id','po_id','grn_id','item_code','line_id'})
    ids.update('AP-POL#'+n for n in re.findall(r'\*\*(\d+(?:\.\d+)*)[ .*]',e['policy']))
    ids.update('AP-POL#'+n for n in re.findall(r'(?m)^## (\d+)\.',e['policy']))
    ids.update(re.findall(r'AGR-\d+',e['agreement']))
    return ids


def decide(e, findings):
    reasons = sorted({f['reason_code'] for f in findings}, key=ORDER.index)
    main = reasons[0] if reasons else 'CLEAN_MATCH'
    decision = 'pay' if not reasons else ('escalate' if main in ORDER[:4] else 'hold')
    inv = e['invoice']
    citations = {inv['invoice_id'], inv['po_id'], e['vendor']['vendor_id'], 'AP-POL#7.1', 'AP-POL#8'}
    citations.update(r['line_id'] for r in e['invoice_lines'])
    citations.update(r['grn_id'] for r in e['receipts'])
    citations.update(signed_prices(e['agreement'], inv['invoice_date'])[1])
    for f in findings:
        citations.update(f['citations'])
    return {'decision': decision, 'reason_code': main, 'other_reasons': reasons[1:],
            'amount': float(dec(inv['total']).quantize(dec('0.01'))),
            'citations': sorted(citations), 'needs_human': decision != 'pay' or dec(inv['total']) > 500000,
            'lines': findings}
