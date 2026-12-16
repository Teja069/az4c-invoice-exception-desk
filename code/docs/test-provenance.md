# Ten business cases

Expected answers are fixed test fixtures, never read by the run workflow.

| Case | Invoice | Basis |
|---|---|---|
| UC1-S01–S05 | Original sample triggers | Expected files copied unchanged from supplied samples |
| UC1-T06 | INV-26818 | Vendor V-1025 is blocked; INR 1160186.22; AP-POL 5.2 escalates |
| UC1-T07 | INV-24058 | Line 1 price 3001.64 versus PO 2914.21, about 3% above; INR 88548.38; hold |
| UC1-T08 | INV-28774 | Bank changed July 3; invoice July 9, 2026; INR 3990619.44; AP-POL 5.1 escalates |
| UC1-T09 | INV-28126 | Same vendor and INR 29489.95 as INV-20274; aja1042 and AJA-1042 normalize equally; escalate |
| UC1-T10 | INV-23146 | PO-6915 absent; INR 18606; AP-POL 6.2 escalates |

Unit tests also cover 2% price acceptance, 30-day bank boundary, INR 500000 threshold, seven-day duplicate boundary, precedence, signed-price effective dates, untrusted covering text and summed split-line quantities. These tests only change in-memory evidence, never source data.
