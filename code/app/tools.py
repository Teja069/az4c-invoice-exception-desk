"""The only source-data access boundary. All connections are read-only."""
import re
import sqlite3
from pathlib import Path


class EvidenceTools:
    def __init__(self, data_dir, log=None):
        self.root = Path(data_dir).resolve()
        self.db = self.root / 'data/ap.sqlite'
        self.log = log or (lambda *args, **kwargs: None)
        if not self.db.is_file():
            raise FileNotFoundError(f'Missing data pack database: {self.db}')

    def connect(self):
        conn = sqlite3.connect(self.db.as_uri() + '?mode=ro', uri=True)
        conn.row_factory = sqlite3.Row
        return conn

    def query(self, name, sql, args=()):
        with self.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, args)]
        self.log('tool', tool=name, arguments=list(args), rows=len(rows))
        return rows

    def document(self, relative, required=False):
        path = (self.root / relative).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError('Document escapes DATA_DIR')
        if required and not path.is_file():
            raise FileNotFoundError(f'Missing required document: {relative}')
        text = path.read_text(encoding='utf-8') if path.is_file() else ''
        self.log('tool', tool='read_document', path=relative, characters=len(text))
        return text

    def invoice_bundle(self, invoice_id):
        if not isinstance(invoice_id, str) or not re.fullmatch(r'INV-[A-Za-z0-9-]+', invoice_id):
            raise ValueError('Invalid invoice_id')
        rows = self.query('get_invoice', 'SELECT * FROM invoices WHERE invoice_id=?', (invoice_id,))
        if len(rows) != 1:
            raise ValueError('Invoice not found or not unique')
        inv = rows[0]
        vendor = self.query('get_vendor', 'SELECT * FROM vendors WHERE vendor_id=?', (inv['vendor_id'],))
        if len(vendor) != 1:
            raise ValueError('Missing or ambiguous vendor; cannot safely decide')
        if not re.fullmatch(r'V-[A-Za-z0-9-]+', inv['vendor_id']):
            raise ValueError('Invalid vendor id')
        result = {
            'invoice': inv, 'vendor': vendor[0],
            'invoice_lines': self.query('get_invoice_lines', 'SELECT * FROM invoice_lines WHERE invoice_id=? ORDER BY line_no', (invoice_id,)),
            'po': self.query('get_po', 'SELECT * FROM purchase_orders WHERE po_id=?', (inv['po_id'],)),
            'po_lines': self.query('get_po_lines', 'SELECT * FROM po_lines WHERE po_id=?', (inv['po_id'],)),
            'receipts': self.query('get_goods_receipts', 'SELECT * FROM goods_receipts WHERE po_id=?', (inv['po_id'],)),
            'grn_lines': self.query('get_received_lines', 'SELECT l.* FROM grn_lines l JOIN goods_receipts g ON g.grn_id=l.grn_id WHERE g.po_id=?', (inv['po_id'],)),
            'peers': self.query('find_duplicate_candidates', 'SELECT invoice_id,vendor_invoice_no,invoice_date,total FROM invoices WHERE vendor_id=? AND invoice_id<>? AND ABS(total-?)<0.005', (inv['vendor_id'], invoice_id, inv['total'])),
            'items': self.query('get_item_tax_rates', 'SELECT i.item_code,i.gst_rate FROM items i WHERE i.item_code IN (SELECT item_code FROM invoice_lines WHERE invoice_id=?)', (invoice_id,)),
            'policy': self.document('docs/ap_policy.md', required=True),
            'agreement': self.document(f"docs/vendor_agreements/{inv['vendor_id']}.md"),
            'vendor_email': self.document(f'docs/vendor_emails/{invoice_id}.md'),
        }
        if not result['invoice_lines']:
            raise ValueError('Invoice has no lines; cannot safely decide')
        return result
