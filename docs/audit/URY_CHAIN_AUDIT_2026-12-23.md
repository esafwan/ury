# URY (version-16) — End-to-End Chain Readiness Audit

Date: 2026-12-23 · Branch audited: `version-16` @ a3467bf8 · Method: read-only source audit (seven parallel review tracks), lead review, and spot re-verification of every blocker and high finding listed below. Runtime evidence comes from a disposable v16 bench (see §5); claims without it are labelled.

## 0. Development branch
`version-16` is the development branch. It carries the newest merged release work (PR #692/#693, 2026-12-11). `version-2` was last touched 2026-11-03, `develop` 2026-11-09, and `version-15` 2026-10-07 (the last `v3.0.0-beta.2` tag). Refs newer than 2026-12-11 are only unmerged feature or fix branches. Checked out and in sync with origin.

## 1. Executive verdict — NOT chain-ready (conditional single-branch pilot only)
URY covers the front of house well for one branch: captain ordering, KOT routing, KDS, split bills and a URY-native production-posting engine, with many unit tests. It is **not ready for a multi-branch chain rollout**, for four reasons:
1. **Ledger integrity breaks in four places.** Captain-created bills paid by the cashier never reach the shift close or GL (CLOSE-01). Bulk Production cancel leaves stock and GL live. The round-off JE posts phantom income on cash change. The consolidated Sales Invoice loses `is_consolidated`.
2. **There is no branch isolation or approval layer.** Any manager can read any branch's reports (runtime-proven). Dashboards, realtime channels and table merge/transfer/reprint endpoints are open to any logged-in user. Discounts up to 100% need no approval. There is no audit reason on voids.
3. **Back office is mostly ERPNext Desk or missing.** There is no refund or cash in/out in the cashier app, no incoming QC, no supplier return UI and no central-kitchen → branch transfer or in-transit flow. Stock movements are shadow records only.
4. **Core service and back-office flows break at runtime.** Unpaid orders can't be voided without enabling partial payment. Open bills are re-priced when the menu price changes. Wastage capture crashes (DB error 1054). **Multi-cashier close and stock-correction flows have confirmed defects**, including a retry loop that never stops and fractional quantities truncated.

Self-order, kiosk and pay-at-table (P1) are **not production-usable**. The payment terminal is a stub with no callback or reconciliation, and add-ons are shown but not billed.

## 1b. Finding register
All 112 findings (plus CLOSE-01 Blocker, CLOSE-02 Medium and CLOSE-03 Low from the close-under-concurrency probe, Appendix R8, and KCON-01..06 from the printed-KOT concurrency probe, Appendix R9; 14 Blockers in total). In R9, concurrent edits admit one writer with no lost update (KCON-01 pass), and KOT-1 (KDS hides live lines after a confirmed partial cancel) was reproduced at runtime. with final severity and evidence level (29 reproduced at runtime, 4 not reproduced and downgraded, 63 code-confirmed, 11 adjusted, 5 unverifiable, 0 refuted), plus a list of resolved conflicts, are in **Appendix F** right after the ranked table. The register is authoritative where appendix text differs.

## 2. Journey coverage matrix
| Journey | Status | Source of truth | Depends on |
|---|---|---|---|
| Menu → branch / room / order-type price | Partial (room-wise price list overwritten, MENU-01) | Price List via URY Menu | URY + config |
| Captain dine-in order → KOT | Complete (no idempotency on retry) | Draft POS Invoice | URY |
| Takeaway | Partial (duplicate on retry, ORD-002) | POS Invoice | URY |
| Delivery | Partial (runtime: invoice, KOT and pay work; no driver/dispatch/status) | POS Invoice.order_type | — |
| Aggregator | Partial | POS Invoice + Aggregator Settings | config |
| Amend / void after fire | Partial (KDS hides whole ticket, KOT-1) | URY KOT | URY |
| Table transfer / merge | Partial (no ownership or branch check, ORD-003/006) | URY Table, POS Invoice | URY |
| Split bill | Complete (table freed early, ORD-004) | POS Invoice siblings | URY |
| Merge bill payment | Partial (FIN-04) | POS Invoice pair | URY |
| KDS prep → ready → serve | Complete (KOTs older than 3h dropped, KOT-11) | URY KOT execution | URY |
| Print failure / retry | Partial (logged only, KOT-5) | URY Print Job | URY |
| POS open (single cashier) | Complete | POS Opening Entry | ERPNext + URY gate |
| Payments single / mixed / change | Partial (FIN-02 phantom JE) | POS Invoice | ERPNext + URY hook |
| Refund / return / cash in-out | Broken (runtime: refund never reaches GL, RT-REFUND; cash-out ignored at close, RT-CASH); ERPNext Desk only | — | ERPNext Desk / manual |
| Shift close single / multi cashier | Partial / broken (FIN-06/07) | POS Closing Entry | ERPNext v16 |
| Consolidation → GL | Partial (FIN-01/03) | Sales Invoice | ERPNext |
| Demand → MR → draft PO | Partial (plan-driven only, no par levels, no approval) | ERPNext MR/PO | URY + ERPNext |
| Receiving, incoming QC, supplier return | Complete via ERPNext (runtime: QI blocks/accepts 7, rejects 3; return reverses Bin and GL); no URY involvement | ERPNext PR / QI / returns | ERPNext manual |
| Central kitchen → branch / inter-branch | Works via ERPNext transfer/in-transit (runtime); URY Stock Movement and reservations not updated | — | — |
| Store → department transfer | Complete (single step) | Stock Entry | URY |
| Stock count → correction | Partial with defects (PROC-01/02/03/06) | Stock Correction → SE | URY |
| Recipe/BOM, MTO production posting | Complete with posting policy on; ingredients unconsumed with it off (PROD-07) | Posting Intent → SE | URY flag |
| Batch production / cancel | Defective (PROD-01/02) | Bulk Production → SE | URY |
| Yield / variance | Partial (informational only, PROD-09) | URY Yield Check | URY |
| Wastage approval | Partial (bypassable, PROD-06) | URY Wastage → SE | URY |
| Production QC, batch/expiry, substitutions | Partial (runtime: ERPNext auto-batches POS sales; URY not batch-aware; BOM edit leaves the recipe cache stale) | — | — |
| Manager approvals / overrides | Missing (only Sales Plan workflow; approval branch unmerged) | — | — |
| Cross-branch reporting | Partial and unscoped (MGR-01) | raw SQL dashboards | URY |
| Self-order (P1) | Broken for guests (runtime: 403 on availability; add-ons dropped; sequential resubmit duplicates) | Ordering Session → POS Invoice | URY |
| Pay-at-table / terminal (P1) | Missing (interface stub) | — | — |

## 3. Prioritized findings — rollout blockers and highs (lead-verified)
Severity: **B** = rollout blocker, **H** = high. Type: **D** = confirmed defect, **R** = code-based risk, **G** = capability gap.

| # | ID | Sev | Type | Evidence | Expected vs actual · example | Fix |
|---|---|---|---|---|---|---|
| 00 | CLOSE-01 | B | D (runtime-reproduced, shift close under concurrency) | `ury/ury/hooks/ury_pos_closing_entry.py:127-150` (selects `owner == closing user`, mirroring ERPNext's submit check) | Dine-in invoices created by a captain and paid by the cashier are never picked up by the cashier's POS Closing. In a 20-invoice shift, 6 paid invoices (750.00; about 300 cash and 360 card physically collected) never reached closing, consolidation or GL. The 12 cashier-owned invoices reconciled exactly (SI 707.50 → 708, GL 1416 = 1416). | Select by POS Opening Entry / profile, not owner (set `owner`/`custom_cashier` to the shift cashier at payment, or override the core owner check). Until then, the cashier must create every bill. |
| 0a | DEEP-01 | B | D (runtime-reproduced) | `ury/ury/report_api/utils.py:4-18` (`require_manager`, role-only) + all 27 `report_api/*` endpoints | A URY Manager assigned only to Branch A called `get_today_sales` / `get_daywise_sales` / `get_daywise_invoices` for Branch B and received B's 200.00 sale. | Resolve the permitted branches per user and reject others; key caches per scope. |
| 0b | DEEP-VOID (Q2/D3) | B | D (runtime-reproduced) | `ury/ury/doctype/ury_order/ury_order.py:2762-2766` | Voiding an unpaid draft (printed or not) submits it first, and ERPNext v16 raises `PartialPaymentValidationError`. The order can't be voided, so the table and draft stay open and the close is blocked. It works only if the POS Profile has `allow_partial_payment=1`, which also loosens payment control. | Cancel drafts with `delete`/void status (or `flags.ignore_validate` on payment) without enabling partial payment globally. |
| 0c | DEEP-PRICE (D4) | H | D (runtime-reproduced) | `sync_order` re-pricing (`ury_order.py` ~2280-2352) | Item A was fired at 100, then the Item Price changed to 120. Adding item B re-rated A to 120 on the open bill. Price changes mid-shift silently overcharge open tables. | Freeze the line rate at first fire; re-price only new lines. |
| 0d | DEEP-03 | B | D (runtime-reproduced: a Branch B socket received Branch A's full KOT payload with customer, items and invoice, plus table events) | `ury_kot.py:176`, `ury_print.py:228`, `hooks/ury_pos_invoice.py:478,644`, `api/table_occupancy.py:29` | Realtime events go to site-wide channels named by branch, with no user or room scoping. Any logged-in user can subscribe to another branch's KOT, print and invoice events (customer and staff data). | `publish_realtime(room=…)` with branch rooms authorized on join. |
| 0e | DEEP-02 | M | D (runtime-reproduced) | `ury/ury/report_api/day_close.py:48-54` | Day-close counts every open Work Order site-wide; another branch's WO blocks Branch A's close. | Filter by branch or company warehouse. |
| 0f | RT-REFUND (E1) | B | D (runtime-reproduced) | ERPNext return path + `ury/ury/class_overrides/pos_invoice_merge_log.py:86,111` (consolidation) | A POS return made in the open shift submitted cleanly, but at close it got no consolidated credit note, and the consolidated SI still posted +250 to GL. The refund never reaches the ledger. A return after close against the consolidated SI fails with `StockOverReturnError`. No cancel KOT is created. | Fix consolidation (FIN-01), consolidate returns into a credit note, add a URY refund flow with manager approval. |
| 0g | ORD-RACE-01 (C1) | H | D (runtime-reproduced over HTTP) | `sync_order` new-invoice path (`ury_order.py:1995`) | Two terminals (or a double-tap) ordering on the same empty table at once → two draft invoices + two KOTs for one table. Edits to an existing invoice are safe (TimestampMismatch); double pay is safe. | Row-lock the URY Table / unique open-invoice-per-table constraint. |
| 0h | RT-CASH (E2) | H | G (runtime-confirmed) | no URY cash-movement flow; POS Closing expected cash | A 40 cash-out JE during the shift did not change the closing's expected cash (stayed 100), so the drawer can't reconcile. | Add cash in/out to the shift, included in expected cash. |
| 0i | KCON-03 | H | D (runtime-reproduced, two HTTP terminals) | `ury/ury/doctype/ury_order/ury_order.py:2686-2770` (`cancel_order`) | A paid invoice can be cancelled through `cancel_order`: it ends cancelled with its payment row kept and a cancel KOT raised, with no paid-state or manager gate (where the role holds cancel rights). Money was taken but the sale is voided. | Block `cancel_order` on paid invoices; route through a return/refund with manager approval. |
| 1 | PROD-01 | B | D | `ury/ury/doctype/bulk_production/bulk_production.py:115-123` | Cancel should reverse SLE/GL. Actual: raw `db.set_value(docstatus=2)`, so the stock and value stay posted while the document reads Cancelled. Produce 10 kg gravy, then cancel: 10 kg and its value stay in the ledger, unreconcilable. | Call `frappe.get_doc(...).cancel()`; repair existing data with a patch. |
| 2a | TEST-02 | B | D (runtime-reproduced) | `ury/ury/api/ury_wastage.py:217-222`; `ury/ury/api/ury_issue_authorization.py:199` | Both still sum `URY Wastage.wasted_qty`, which moved to the child table. On a real DB this raises `OperationalError 1054`, so wastage capture/approval and issue-authorization balances fail. Mocked tests hide it. | Sum the child-table qty; add a DB-backed test. |
| 2b | TEST-01 | H | D (test-reproduced) | `ury/ury_pos/api.py:1183-1198` (reintroduced in c96d10ff) | Before 05:00 the cutoff becomes `posting_date <= today`. A shift opened last evening, or at 00:30, still in the current business day, is treated as an unclosed old session, which blocks late-night trading. | Use `< business_date` where business_date = today − 1 day before 05:00. |
| 2 | FIN-02 | B | D | `ury/ury/hooks/ury_sales_invoice.py:88-95` | diff = `rounded_total - paid_amount`, ignoring `change_amount`. A 480 bill with 500 tendered gives diff −20, under the 10% ceiling of 48, so a 20 cash-discount JE is posted on every cash bill with change. | Use `rounded_total - (paid_amount - change_amount)`, or rely on ERPNext write-off. |
| 3 | FIN-01 | B | D | `ury/ury/class_overrides/pos_invoice_merge_log.py:86,111` | `is_consolidated=1` is set but not `flags.is_consolidated`, so ERPNext resets it. Reservation close-out is skipped, loyalty points accrue twice, and the SI can be cancelled on its own. | Merge `origin/fix/consolidated-flag`; handle FIN-03 (write-off double posting) in the same change. |
| 4 | MGR-01 | B | D | `ury/ury/api/ury_dashboard.py:327` (+424, 448, 551, 624, 734, 795, 907) | Branch and company come from the caller, with no role or branch check; the cache is per branch. Any logged-in user (a captain, say) can read chain-wide sales. | Enforce user→branch permission; key the cache per permitted scope. |
| 5 | ORD-003/006, MGR-02, KOT-6 | B | D | `ury_order.py:52` (merge_tables_batch), `:496` unmerge, `:2500-2560` table_transfer; `ury/ury/printing/api.py:12` | Mutating endpoints with no branch or ownership check. Any user can free or merge another branch's tables, or reprint any job to any printer (the reprint part alone is Medium). | Add a shared `assert_branch_access(user, branch)` plus role checks. |
| 6 | MGR-03 | B | G | `ury_order.py:2771-2776` | Cashiers can discount up to 100% with no reason, approval or cap. | Per-role caps, manager PIN approval and a reason code (finish the approval-control branch). |
| 7 | FIN-06/07 | H | D | `ury/ury/hooks/ury_pos_closing_entry.py:213-216` | Multi-cashier close overwrites the main cashier's counted cash; sub-cashier invoices are not consolidated. | Send `custom_closing_amount` from the client; consolidate sub-closings. |
| 8 | FIN-04 | M (not reproduced in Q6: merged Cash+Card sums matched) | R | `ury/ury/hooks/ury_pos_invoice.py:618-659` | Merged-bill payments are rewritten: a primary paid card 60 + cash 60 can leave the secondary with only a cash 60 row (card lost); split-mode primaries duplicate rows. A failed secondary submit is swallowed. | Allocate payments explicitly; fail atomically. |
| 9 | MENU-01 | H | D | `ury/ury/hooks/ury_pos_invoice.py:491-520` | The room-wise menu price list is always overwritten by the active menu, because the `else` hangs off the Aggregators `if`. Room A at 120 bills at the default 100. | Use `elif`, or return after the table/room branch. |
| 10 | ORD-002 | H | D (runtime-reproduced) | `ury_order.py:1995`; `pos/src/.../CaptainOrder.tsx:227-290` | No idempotency key, so a takeaway retry creates a duplicate invoice and KOTs. | Client request id plus a unique server-side key. |
| 11 | ORD-004 | H | R | `ury/ury/hooks/ury_pos_invoice.py:697-732` | Submit frees the table even when a sibling split draft is unpaid. | Free the table only when no open draft remains on it. |
| 12 | KOT-1 | H | D | `ury/ury/api/ury_kot_display.py:173,299-302` | A confirmed partial cancel hides the whole original KOT. Cut biryani from 3 to 2 and the 2 naan vanish from the KDS. | Hide only the cancelled lines. |
| 13 | KOT-2 | H | D | `ury/ury/api/ury_kot_validation.py:48-60,118` | Fallback KOTs from the scheduler mix units' items and read legacy fields. | Reset the item list per unit and use the routing service. |
| 14 | PROC-01 | H | D | `ury/ury/doctype/stock_correction/stock_correction.py:245` | `if "lock" or ...` is always true, so retries never stop (enqueue loop, or recursion with fewer than 10 items). | `if "lock" in str(e).lower()` with a retry cap. |
| 15 | PROC-02 | H | D | `stock_correction.py:86-107`, `:583-644` | Marked cancelled even when cancelling the Stock Entry failed; the cancel endpoint has no permission check. | Make cancel transactional; add a permission check. |
| 16 | PROC-03 | L (not reproduced at runtime: −0.75 kg valued 75.0 correctly; the int() path wasn't hit) | R | `stock_correction.py:211` | `int(qty_difference)`: a −0.75 kg correction gives value 0 (and −1.5 kg gives −1). | Use `flt`. |
| 17 | PROC-06 | M (verifier-adjusted) | R | `ury/ury/hooks/ury_pos_closing_entry.py:303-325` | Backdated correction against the ledger at a past time applies intervening movements twice. | Post at count time against the live balance. |
| 18 | PROD-02 | H | D | `bulk_production.py:160-169` | Uses BOM `qty`, not `stock_qty`, so a BOM row in g with a stock UOM of kg is wrong by 1000×. | Use `stock_qty`. |
| 19 | PROD-07 | H | R | `ury/ury/api/ury_feature_flags.py:88-126` | With the posting policy off (the default), MTO ingredients are never consumed, so COGS and stock drift. | Make policy-on the chain default, or block the sale. |
| 20 | PROD-04 | M | D | `ury/ury/api/ury_manufacture_enforcement.py:92-93` | An unconditional `return` disables the Work Order requirement. | Gate it behind a setting. |
| 21 | MENU-03/04 | H (P1) | D (runtime-reproduced over HTTP: guest availability returns 403; add-ons dropped on submit; prices are server-side) | `self-order/src/hooks/useOrderingSession.ts:259-276`; `ury/ury/api/ury_availability.py:288` | Guest submit calls an auth-only endpoint (likely fails). Self-order add-ons are shown but neither sent nor billed (staff POS adds them as separate priced lines, which is OK). | Guest-safe availability; carry add-ons through. |
| 22 | MENU-12/13 | H (P1) | G/R | `ury/ury/api/payment_terminal.py:152` | The terminal is a stub; any user can register a simulated provider that approves anything. | Restrict to System Manager; build callback and reconciliation. |
| 23 | MENU-02 | M | R | `ury/ury/doctype/ury_menu/ury_menu.py:76-105` | Every menu save deletes and re-inserts all Item Prices via raw SQL, with no history and a mid-service gap. | Upsert changed rows only. |

Test-suite triage (stale tests, mitigations) is in Appendix T. Medium and low findings (KOT-4/5/9/10/11/12, FIN-05/08-13, PROC-04/05/07-12, PROD-05/06/08-14, MGR-04/05+, MENU-05-15, ORD-005/007-014) are listed in full, with file:line, examples and fixes, in the appendices below.

## 4. Financial worked example (dine-in, cash)
Menu item 100 × 4 = 400 ex-tax; 5% GST on top gives 420.00; staff discount 10% on the net total gives 378.00 ex-tax + 18.90 tax = 396.90; rounded_total 397 (+0.10 round-off). The customer pays 500 cash, change 103. ERPNext POS Invoice: paid 500, change 103. Consolidation at close posts Debtors 397 / Sales 360 + Tax 18.90 + round-off 0.10 (the exact base depends on the discount setting). **Defect (FIN-02):** URY's hook computes 397 − 500 = −103, which exceeds the 10% ceiling (39.7), so no JE is posted here. With a 20 tender on a 19.90 bill (rounded 20, change 0) nothing is posted either. But tendering 500 on a 480 bill (change 20 ≤ 48) posts a spurious 20 JE. Variance therefore depends on the size of the change: an intermittent ledger error that is hard to find in reconciliation. Service charge: no URY-native service-charge line was found, so it depends on ERPNext taxes/charges configuration.

## 5. Not verified / evidence needed
- No live bench run. Concurrency races (order numbers, double-click make_invoice), realtime delivery, CUPS print failures and guest self-order calls all need bench and Playwright runs. The likely tests are `ury/ury_pos/test_e2e_p0_p1_flow.py` plus new concurrency tests.
- Business-day boundary across midnight (FIN-08) and ERPNext v16 queued-consolidation timing need a staging close test.
- Whether the MTO sale warehouse equals the production warehouse (PROD-07) depends on site configuration.
- Unmerged fixes (`fix/consolidated-flag`, `fix/make-invoice-submitted-guard`, `feature/approval-control-system-v16`, `feat/purchase-packet-uom`, `feat/stock-correction-type`) were not assessed as merged; they likely close FIN-01, part of MGR-03, and the UOM/correction gaps.
- **Verification pass:** all 98 appendix findings were re-checked against source by three independent verification reviewers. 81 confirmed, 15 confirmed with adjusted lines or severity, 0 refuted, 2 unverifiable from source (MENU-15, MGR-10). Verdict tables are in Appendix V; where they differ from the appendix text, they win. The lead also re-read items 1–6, 9, 11, 12, 13, 14, 16, 18 and 20 directly.
- **Safe local tests (pure Python, no DB):** logic copied verbatim reproduces FIN-02 (480 bill paid with 500 gives a −20 JE; an exact tender gives none), PROC-01 (the condition is True for 'duplicate entry') and PROC-03 (−0.75 → 0; −1.5 × 400 → −400 instead of −600).
- **Runtime evidence (disposable bench `uryaudit`, Frappe 16.65 / ERPNext 16.63, URY `version-16` from a detached worktree, so the repo was untouched):**
  - Seven journey probes through the real APIs (Appendix R, `test_audit_runtime_probe.py`): `Ran 7 tests`, 2 pass, 5 defects reproduced.
    - P1 dine-in → KOT: OK.
    - P2 amend after fire → partial-cancel KOT: OK.
    - P3 duplicate takeaway → 2 invoices + 2 KOTs (**ORD-002 reproduced**).
    - P4 transfer with an unrelated table frees that table (**ORD-003 reproduced**).
    - P5 pay a split sibling frees the table while the source is unpaid (**ORD-004 reproduced**).
    - P6 500 cash on a 480 bill → 20 JE `ACC-JV-2026-00001` (**FIN-02 reproduced**; the hook was called directly with the real SI's fields).
    - P7 cashier 100% discount accepted, total 0 (**MGR-03 reproduced**).
  - URY's own suites: KOT generate/cancel/route/display, merge log, returns, POS invoice hooks and production transfer pass (~100 tests). The closing, wastage and fulfilment-posting suites fail (Appendix T): two real regressions (TEST-01, TEST-02), the rest stale tests. The shift-close gate is therefore effectively untested.
- **Probe wave 2 (front of house, Appendix R2):** 7 tests.
  - Pass: item void → cancel KOT with total 200; reprint creates no KOT (but rebuilds the whole invoice, KOT-8); stale concurrent edit rejected (ORD-005 not reproduced); Cash 100 + Card 200 mixed payment OK; partial payment rejected by ERPNext; merged-bill payments correct (FIN-04 not reproduced).
  - Defects: full void of an unpaid order fails (DEEP-VOID). Shift close → consolidation → GL: SI total 730 = Σ POS invoices, GL balanced at 1460, but `is_consolidated`=0 (**FIN-01 reproduced**), a 20 round-off JE was posted for change (**FIN-02 reproduced end-to-end**), and the SI shows outstanding 20.
- **Probe wave 2 (back office, Appendix R3):** 7 tests, 5 defects.
  - **PROD-01 reproduced** (SLE stays live, Bin unchanged after cancel).
  - **PROD-02 reproduced** (a 500 g BOM row consumed 500 kg).
  - **PROC-01 reproduced** (a non-lock error re-invoked `create_stock_entries` repeatedly; the probe capped it at 6).
  - **TEST-02 reproduced** (`OperationalError 1054`).
  - **PROD-04 reproduced** (Manufacture without a WO accepted).
  - PROC-03 was not reproduced. Stock Correction cancel bypassed the negative-stock check (ledger −5, Bin 0).
- **Probe wave 3 (senior gap analysis, Appendix R4):** DEEP-01, DEEP-02, DEEP-VOID and DEEP-PRICE reproduced. Inclusive 5% tax with a 10% discount was exact: net 270, tax 13.5, grand 283.5, rounded 284.
- **Wave 4 (Appendix R5, R6):** every journey previously marked missing was traced through the ERPNext path at runtime (refund, cash-out, delivery, CK transfer, QC, supplier return, BOM change, batch), and concurrency, guest self-order, realtime and printing were exercised over live HTTP/socket. New: RT-REFUND, RT-CASH, ORD-RACE-01. Reproduced: DEEP-03, MENU-03/04, KOT-5/6. Concurrent edit, double pay and order-number uniqueness behaved correctly.
- **Missing journeys:** confirmed absent by code search, not merely unexamined (Appendix M).
- **Wave 5 (Appendix R7):** DEEP-05 reproduced: `bench migrate` reverted every customer edit to the fixture-managed Role, Role Profile, Module Profile and Workflow, and the bare `Client Script` fixture (`hooks.py:811`) would export site-local scripts. DEEP-04 reproduced: the 'yesterday' reports use the OS/DB timezone (UTC), so between 00:00 and 05:30 IST they report two days back.
- **Not verifiable in this environment:** physical printer output (no printer or pycups; the print path, silent failures and unauthenticated retry were verified up to the CUPS call) and multi-day production load. Evidence needed: a staging day-run with a real thermal printer over a full trading week.

---
# Appendices — detailed track sections

# Appendix F — Reconciled finding register
# URY Audit Finding Register (reconciled)

Total findings: 112. Branch version-16 @ a3467bf8. Paths relative to `ury/ury/` (app package) unless prefixed `pos/`, `self-order/`, `mosaic/`. Severity precedence: lead (00_head) > runtime result > verifier > original.

## Counts

| Severity | Count |
|---|---|
| Blocker | 13 |
| High | 22 |
| Medium | 53 |
| Low | 24 |
| Info | 0 |

| Evidence level | Count |
|---|---|
| RUNTIME-REPRODUCED | 29 |
| RUNTIME-NOT-REPRODUCED (downgraded) | 4 |
| CODE-CONFIRMED (verifier) | 63 |
| CODE-ADJUSTED | 11 |
| UNVERIFIABLE | 5 |
| REFUTED | 0 |

Source key: 00 lead head; 01-07 track sections; V1/V2/V3 = verify_01_02 / verify_03_04 / verify_05_07; 08,10,11,14,15,16 runtime probes; 09 test triage; 12 missing journeys; 13 deep gap analysis. Evidence note: TEST-01 is test-run reproduced; TEST-03/04/05 are test-triage findings (code-level). DEEP-04/05/06 and MGR-10/MENU-15 had no verifier or probe.

## Register

| ID | Title | Final severity | Evidence level | Type | Journey | Primary file:line | Source |
|---|---|---|---|---|---|---|---|
| DEEP-01 | Report APIs lack branch scoping | Blocker | RUNTIME-REPRODUCED | defect | Cross-branch reporting | `report_api/utils.py:4-18` | 13,14,00 |
| DEEP-03 | Realtime events leak across branches | Blocker | RUNTIME-REPRODUCED | defect | KDS / realtime | `doctype/ury_kot/ury_kot.py:176` | 13,16,00 |
| DEEP-VOID | Unpaid order cannot be voided | Blocker | RUNTIME-REPRODUCED | defect | Void / cancel | `doctype/ury_order/ury_order.py:2762-2766` | 10,14,00 |
| FIN-01 | Consolidated SI loses is_consolidated flag | Blocker | RUNTIME-REPRODUCED | defect | Consolidation to GL | `class_overrides/pos_invoice_merge_log.py:86,111` | 04,V2,10,00 |
| FIN-02 | Round-off JE books change as discount | Blocker | RUNTIME-REPRODUCED | defect | Payments / change | `hooks/ury_sales_invoice.py:82-100 (diff ~:90)` | 04,V2,08,10,00 |
| MGR-01 | Dashboard endpoints lack role/branch check | Blocker | CODE-CONFIRMED (verifier) | defect | Cross-branch reporting | `api/ury_dashboard.py:326-345 (+423-436,447,550,623,733,794,906)` | 07,V3,00 |
| MGR-02 | Merge/unmerge/retry-print lack authorization | Blocker | CODE-CONFIRMED (verifier) | defect | Table merge / print | `doctype/ury_order/ury_order.py:54-130,496-520` | 07,V3,00 |
| MGR-03 | Discounts uncapped, no approval or reason | Blocker | RUNTIME-REPRODUCED | gap | Manager approvals | `doctype/ury_order/ury_order.py:2773-2776` | 07,V3,08,00 |
| ORD-003 | table_transfer skips table/invoice ownership check | Blocker | RUNTIME-REPRODUCED | defect | Table transfer | `doctype/ury_order/ury_order.py:2500-2565 (free 2551-2556)` | 02,V1,08,00 |
| ORD-006 | Merge/unmerge tables lack authz/branch check | Blocker | CODE-CONFIRMED (verifier) | defect | Table merge | `doctype/ury_order/ury_order.py:47-75,496-526` | 02,V1,00 |
| PROD-01 | Bulk Production cancel leaves stock/GL live | Blocker | RUNTIME-REPRODUCED | defect | Batch production cancel | `doctype/bulk_production/bulk_production.py:115-127 (write :123)` | 06,V3,11,00 |
| RT-REFUND | Refund never reaches GL via consolidation | Blocker | RUNTIME-REPRODUCED | defect | Refund / return | `class_overrides/pos_invoice_merge_log.py:86,111` | 15,00 |
| TEST-02 | Wastage lookups read removed wasted_qty column | Blocker | RUNTIME-REPRODUCED | defect | Wastage capture/approval | `api/ury_wastage.py:217-222 (+api/ury_issue_authorization.py:199)` | 09,11,00 |
| DEEP-PRICE | Open bills re-priced on menu price change | High | RUNTIME-REPRODUCED | defect | Order amend / pricing | `doctype/ury_order/ury_order.py:~2280-2352` | 14,00 |
| FIN-03 | Round-off JE double-posts after FIN-01 fix | High | CODE-CONFIRMED (verifier) | defect | Consolidation to GL | `hooks/ury_sales_invoice.py:98 (taxes_and_totals.py:1291-1303)` | 04,V2 |
| FIN-06 | Multi-cashier mode: Sub Closing never consolidates | High | CODE-CONFIRMED (verifier) | defect | Shift close multi-cashier | `ury_pos/api.py:729; hooks/ury_pos_closing_entry.py:147` | 04,V2,00 |
| FIN-07 | Multi-cashier close overwrites main counted cash | High | CODE-CONFIRMED (verifier) | defect | Shift close multi-cashier | `hooks/ury_pos_closing_entry.py:199-219` | 04,V2,00 |
| KOT-1 | Partial cancel hides whole original KOT | High | CODE-CONFIRMED (verifier) | defect | Amend/void after fire; KDS | `api/ury_kot_display.py:164-190,302` | 03,V2,00 |
| KOT-2 | Scheduler fallback KOTs mix units' items | High | CODE-CONFIRMED (verifier) | defect | KOT routing | `api/ury_kot_validation.py:56,62,74,118` | 03,V2,00 |
| MENU-01 | Room/order-type price list overwritten on save | High | CODE-CONFIRMED (verifier) | defect | Menu pricing | `hooks/ury_pos_invoice.py:481-520 (else 514-519)` | 01,V1,00 |
| MENU-03 | Guest self-order calls auth-only availability | High | RUNTIME-REPRODUCED | defect | Self-order | `self-order/src/hooks/useOrderingSession.ts:259-270; api/ury_availability.py:288` | 01,V1,16,00 |
| MENU-04 | Self-order add-ons dropped, not billed | High | RUNTIME-REPRODUCED | defect | Self-order | `self-order/src/hooks/useOrderingSession.ts:272-276` | 01,V1,16,00 |
| MENU-12 | Payment terminal is a stub, no callback | High | CODE-CONFIRMED (verifier) | gap | Pay-at-table / terminal | `api/payment_terminal.py:1-173` | 01,V1,00 |
| MENU-13 | Any user can register simulated terminal provider | High | CODE-CONFIRMED (verifier) | risk | Pay-at-table / terminal | `api/payment_terminal.py:152-159` | 01,V1,00 |
| ORD-001 | kot_execute trusts client-supplied items | High | CODE-CONFIRMED (verifier) | defect | Captain order / KOT | `api/ury_kot_generate.py:563-581` | 02,V1 |
| ORD-002 | No idempotency key; retry duplicates order | High | RUNTIME-REPRODUCED | defect | Takeaway / captain order | `doctype/ury_order/ury_order.py:1995-2013,2162-2172` | 02,V1,08,00 |
| ORD-004 | Submit frees table despite open split sibling | High | RUNTIME-REPRODUCED | defect | Split bill | `hooks/ury_pos_invoice.py:693-732` | 02,V1,08,00 |
| ORD-RACE-01 | Concurrent first orders duplicate table invoice | High | RUNTIME-REPRODUCED | defect | Captain order concurrency | `doctype/ury_order/ury_order.py:1995` | 16,00 |
| PROC-01 | Stock Correction retry condition always true | High | RUNTIME-REPRODUCED | defect | Stock count correction | `doctype/stock_correction/stock_correction.py:~245` | 05,V3,11,00 |
| PROC-02 | Stock Correction cancel swallows failures, no perm | High | RUNTIME-NOT-REPRODUCED (downgraded) | defect | Stock count correction | `doctype/stock_correction/stock_correction.py:~85-107,583-644` | 05,V3,11,00 |
| PROC-04 | Stock Movement/Issue Authorization shadow ledgers | High | CODE-CONFIRMED (verifier) | gap | Central kitchen transfer | `api/ury_stock_service.py:1-10` | 05,V3,15 |
| PROD-02 | Bulk Production uses BOM qty not stock_qty | High | RUNTIME-REPRODUCED | defect | Batch production | `doctype/bulk_production/bulk_production.py:160-177` | 06,V3,11,00 |
| PROD-07 | Default policy leaves MTO ingredients unconsumed | High | CODE-CONFIRMED (verifier) | risk | MTO production posting | `api/ury_fulfilment_posting_service.py:1170-1190 (api/ury_stock_policy.py)` | 06,V3,00 |
| RT-CASH | Cash-out ignored in closing expected cash | High | RUNTIME-REPRODUCED | gap | Cash in/out; shift close | `(no URY flow; ERPNext POS Closing expected cash)` | 15,00 |
| TEST-01 | Before-5am cutoff flags current session overdue | High | RUNTIME-REPRODUCED | defect | POS open / business day | `ury_pos/api.py:1183-1198` | 09,00 |
| DEEP-02 | Day-close counts all branches' Work Orders | Medium | RUNTIME-REPRODUCED | defect | Day close | `report_api/day_close.py:48-54` | 13,14,00 |
| DEEP-04 | Yesterday reports ignore timezone/business day | Medium | UNVERIFIABLE | defect | Chairman / morning reports | `report/sales_insights_yesterday/sales_insights_yesterday.py:14` | 13 |
| DEEP-05 | Client Script fixture unfiltered; migrate overwrites | Medium | UNVERIFIABLE | risk | Deploy / fixtures | `hooks.py:811 (807-810,825-826)` | 13 |
| FIN-04 | Merged-bill payment rewrite can drop card row | Medium | RUNTIME-NOT-REPRODUCED (downgraded) | risk | Merge bill payment | `hooks/ury_pos_invoice.py:618-630,659-664` | 04,V2,10,00 |
| FIN-05 | Client rounding differs from server rounding | Medium | CODE-CONFIRMED (verifier) | risk | Payments | `pos/src/components/PaymentDialog.tsx:99` | 04,V2 |
| FIN-08 | Consolidated SI date follows closing date | Medium | CODE-CONFIRMED (verifier) | risk | Consolidation to GL | `class_overrides/pos_invoice_merge_log.py:84,113` | 04,V2 |
| FIN-09 | Closing allows open drafts, no variance gate | Medium | CODE-CONFIRMED (verifier) | gap | Shift close | `hooks/ury_pos_closing_entry.py (no draft check)` | 04,V2 |
| FIN-10 | Discount cap only when staff policy matches | Medium | CODE-ADJUSTED | risk | Discounts | `doctype/ury_order/ury_order.py:2776-2820; hooks/ury_pos_invoice.py:284-285` | 04,V2 |
| FIN-11 | No refund/cash in-out in cashier app | Medium | CODE-CONFIRMED (verifier) | gap | Refund / cash in-out | `doctype/ury_order/ury_order.py:2686` | 04,V2,12,15 |
| FIN-12 | Paid-invoice cancel and settle trust client inputs | Medium | CODE-ADJUSTED | risk | Settlement / cancel | `doctype/ury_order/ury_order.py:2686-2770,2835,2941` | 04,V2 |
| KOT-10 | Realtime published before commit | Medium | CODE-CONFIRMED (verifier) | risk | KDS realtime | `doctype/ury_kot/ury_kot.py:168-176` | 03,V2 |
| KOT-11 | KDS drops KOTs older than 3 hours | Medium | CODE-CONFIRMED (verifier) | defect | KDS | `api/ury_kot_display.py:193,208-219` | 03,V2,00 |
| KOT-12 | Cancellation services trust caller-supplied actor | Medium | CODE-ADJUSTED | risk | KOT cancellation | `api/ury_kot_cancellation_service.py:282,334,408,576` | 03,V2 |
| KOT-3 | Only managers can acknowledge cancelled KOT | Medium | CODE-CONFIRMED (verifier) | gap | KDS | `api/ury_kot_display.py:69-76` | 03,V2 |
| KOT-4 | Order numbers gap-prone, first-order race | Medium | CODE-CONFIRMED (verifier) | risk | KOT order numbering | `api/ury_kot_order_number.py:39-85` | 03,V2 |
| KOT-5 | Failed KOT print invisible to floor | Medium | RUNTIME-REPRODUCED | defect | Print failure / retry | `doctype/ury_kot/ury_kot.py:59-66; printing/kot_print_jobs.py:215-232` | 03,V2,16 |
| KOT-6 | retry_print_job has no authz/branch check | Medium | RUNTIME-REPRODUCED | defect | Print failure / retry | `printing/api.py:12-80` | 03,V2,16,00 |
| KOT-7 | KDS lacks preparing step; partial-serve failure | Medium | CODE-CONFIRMED (verifier) | gap | KDS prep/serve | `mosaic/src/components/kot.vue:477-512; api/ury_kot_display.py:9-32` | 03,V2 |
| KOT-8 | Reprint rebuilds whole invoice, not KOT | Medium | RUNTIME-REPRODUCED | gap | Reprint | `api/ury_kot_reprint.py:91-123` | 03,V2,10 |
| KOT-9 | Unrouted item only toasts, KOT skips it | Medium | CODE-CONFIRMED (verifier) | risk | KOT routing | `api/ury_kot_generate.py:312-328; api/ury_kot_routing.py:41-69` | 03,V2,00 |
| MENU-02 | Menu save deletes/reinserts all Item Prices | Medium | CODE-CONFIRMED (verifier) | risk | Menu pricing | `doctype/ury_menu/ury_menu.py:79-96 (76-80)` | 01,V1,00 |
| MENU-05 | Self-order skips Item.disabled/availability check | Medium | CODE-CONFIRMED (verifier) | defect | Self-order | `api/self_ordering.py:589-607,704-712` | 01,V1 |
| MENU-06 | Self-order menu/price list resolution differs | Medium | CODE-ADJUSTED | defect | Self-order | `api/self_ordering.py:589-598,714` | 01,V1 |
| MENU-07 | Menu rate shown differs from billed Item Price | Medium | CODE-CONFIRMED (verifier) | risk | Menu pricing | `ury_pos/api.py:45-64; doctype/ury_order/ury_order.py:1088-1093` | 01,V1 |
| MENU-08 | No idempotency on add_customer_items | Medium | RUNTIME-REPRODUCED | risk | Self-order | `api/self_ordering.py:541-775` | 01,V1,16 (see SELF-IDEM-01) |
| MENU-09 | Guest endpoints: no rate limit, writes per call | Medium | CODE-CONFIRMED (verifier) | risk | Self-order | `api/self_ordering.py:68-93,247-288,335-982` | 01,V1 |
| MENU-10 | QR signing secret/staff PIN readable by Cashier | Medium | CODE-CONFIRMED (verifier) | defect | Self-order | `doctype/ury_self_ordering_profile/ury_self_ordering_profile.json` | 01,V1 |
| MGR-05 | Quality Review permission query fails open | Medium | CODE-CONFIRMED (verifier) | defect | Opening checklist | `hooks/checklist.py:4-25` | 07,V3 |
| MGR-06 | Audit trail (track_changes) missing on controls | Medium | CODE-CONFIRMED (verifier) | gap | Manager controls | `doctype/staff_discount_policy etc. *.json` | 07,V3 |
| MGR-07 | getBranch returns first Branch row only | Medium | CODE-CONFIRMED (verifier) | risk | Multi-branch user | `ury_pos/api.py:93-107` | 07,V3 |
| ORD-005 | Optimistic concurrency not atomic, skipped sometimes | Medium | RUNTIME-NOT-REPRODUCED (downgraded) | risk | Captain order concurrency | `doctype/ury_order/ury_order.py:2131-2172; hooks/ury_pos_invoice.py:522-573` | 02,V1,10,16 |
| ORD-007 | merge_bills lacks ownership/printed-state gates | Medium | CODE-CONFIRMED (verifier) | risk | Merge bill | `ury_pos/api.py:1969-2095` | 02,V1 |
| ORD-008 | Settlement endpoints lack role/branch checks | Medium | CODE-CONFIRMED (verifier) | risk | Settlement | `doctype/ury_order/ury_order.py:2827-2870,2940-2948` | 02,V1 |
| ORD-009 | cancel_order lacks ownership/state gate | Medium | CODE-CONFIRMED (verifier) | risk | Void / cancel | `doctype/ury_order/ury_order.py:2686-2776` | 02,V1 |
| ORD-010 | Amend after fire ignores kitchen progress | Medium | CODE-CONFIRMED (verifier) | gap | Amend after fire | `api/ury_kot_generate.py:582-640; hooks/ury_pos_invoice.py:337-388` | 02,V1 |
| ORD-011 | Delivery has no lifecycle | Medium | CODE-CONFIRMED (verifier) | gap | Delivery | `(absence) api/, doctype/` | 02,V1,12,15 |
| PROC-05 | Stock service concurrency/input handling gaps | Medium | CODE-CONFIRMED (verifier) | risk | Store transfer | `api/ury_stock_service.py:66-80,194-196` | 05,V3 |
| PROC-06 | Backdated correction posting may double-count | Medium | CODE-ADJUSTED | risk | Stock count correction | `hooks/ury_pos_closing_entry.py:299-340` | 05,V3,00 |
| PROC-07 | Stock count gate accepts any SR | Medium | CODE-CONFIRMED (verifier) | defect | Stock count gate | `utils/stock_count_gate.py:~25-75` | 05,V3 |
| PROC-08 | Wrong POS Opening anchor in reserved qty | Medium | CODE-CONFIRMED (verifier) | risk | Reservations | `api/ury_stock_check.py:10-14,41-45` | 05,V3 |
| PROC-09 | No purchase UOM/packet handling or par levels | Medium | CODE-ADJUSTED | gap | Demand to MR/PO | `api/ury_production_plan_material_request.py:347,399,500,520` | 05,V3 |
| PROC-10 | No approval/value cap on corrections and POs | Medium | CODE-CONFIRMED (verifier) | gap | Stock correction / PO | `doctype/stock_correction/stock_correction.json:~333-351` | 05,V3 |
| PROD-03 | Bulk Production FG value is BOM standard cost | Medium | CODE-CONFIRMED (verifier) | risk | Batch production costing | `doctype/bulk_production/bulk_production.py:~177-195` | 06,V3 |
| PROD-04 | Manufacture-requires-Work-Order is dead code | Medium | RUNTIME-REPRODUCED | defect | Production enforcement | `api/ury_manufacture_enforcement.py:92-93` | 06,V3,11,00 |
| PROD-05 | Batch start/receive not idempotent, no cost | Medium | CODE-CONFIRMED (verifier) | risk | Batch production | `api/ury_batch_manufacture_service.py:186-190,336,381-397,423` | 06,V3 |
| PROD-06 | Wastage approval gaps and bypass | Medium | CODE-CONFIRMED (verifier) | defect | Wastage approval | `api/ury_wastage.py:36-40,146-151; doctype/ury_wastage/ury_wastage.py:41-52` | 06,V3 |
| PROD-08 | Stuck posting intents can block closing | Medium | CODE-ADJUSTED | risk | Fulfilment posting | `api/ury_fulfilment_posting_service.py:1727-1750` | 06,V3 |
| PROD-09 | Cost variance feature never yields a variance | Medium | CODE-CONFIRMED (verifier) | defect | Yield / variance | `api/ury_cost_variance_attribution.py:203-213,224-226` | 06,V3 |
| PROD-10 | Food-cost resolver uses wrong UOM/price list | Medium | CODE-CONFIRMED (verifier) | risk | Food cost alerts | `services/bom_cost_resolver.py:40,100,111-126` | 06,V3 |
| PROD-12 | No batch/expiry traceability in production-to-sale | Medium | CODE-CONFIRMED (verifier) | gap | Batch / expiry | `(absence) api/ury_fulfilment_posting_service.py etc.` | 06,V3,15 |
| SELF-IDEM-01 | Self-order sequential resubmit duplicates items | Medium | RUNTIME-REPRODUCED | defect | Self-order | `api/self_ordering.py:541-775` | 16 |
| TEST-03 | Closing-gate tests stale after pos_invoices rename | Medium | CODE-CONFIRMED (verifier) | gap | Test coverage | `hooks/ury_pos_closing_reconciliation.py:193` | 09 |
| TEST-04 | Posting/wastage unit tests mock outdated APIs | Medium | CODE-CONFIRMED (verifier) | gap | Test coverage | `api/ury_fulfilment_posting_service.py:469-473` | 09 |
| DEEP-06 | f-string SQL in patches and a report | Low | UNVERIFIABLE | risk | Code hygiene | `patches/v3_0/repair_waiter_user_values.py:16,23` | 13 |
| FIN-13 | Duplicate make_invoice on submitted bill returns 500 | Low | CODE-CONFIRMED (verifier) | defect | Payments | `doctype/ury_order/ury_order.py:2832` | 04,V2 |
| KOT-13 | KDS hygiene and data-leak items | Low | CODE-CONFIRMED (verifier) | defect | KDS | `api/ury_kot_display.py:371,375,392,110-112` | 03,V2 |
| KOT-14 | Concurrent saves rely only on modified check | Low | CODE-CONFIRMED (verifier) | risk | Captain order concurrency | `doctype/ury_order/ury_order.py:~2280,2359` | 03,V2 |
| KOT-15 | Line key includes price/comment, forces re-fire | Low | CODE-CONFIRMED (verifier) | risk | Amend after fire | `api/ury_order_reservation_service.py:~59-70,95-105` | 03,V2 |
| MENU-11 | Table QR token static, no expiry | Low | CODE-CONFIRMED (verifier) | gap | Self-order | `api/self_ordering.py:111-132` | 01,V1 |
| MENU-14 | Payment Request can repeat for draft invoice | Low | CODE-ADJUSTED | defect | Self-order payment | `api/self_ordering.py:861-937` | 01,V1 |
| MENU-15 | Per-item tax not handled in self-order path | Low | UNVERIFIABLE | gap | Menu pricing | `doctype/ury_order/ury_order.py:1085-1121` | 01,V1 |
| MGR-04 | cancel_order side effects before status check | Low | CODE-ADJUSTED | defect | Void / cancel | `doctype/ury_order/ury_order.py:2685-2770` | 07,V3,10 |
| MGR-08 | Guest site-name leak, no PIN limit | Low | CODE-CONFIRMED (verifier) | risk | Self-order | `api/ury_kot_display.py:110; api/self_ordering.py:380` | 07,V3 |
| MGR-09 | Scheduler job failure handling uneven | Low | CODE-CONFIRMED (verifier) | risk | Chairman jobs | `chairman_jobs.py:35-55,~98` | 07,V3 |
| MGR-10 | Chain-level reporting permission-light | Low | UNVERIFIABLE | gap | Chain reporting | `api/chairman_tools.py:273-294` | 07,V3 |
| ORD-012 | sync_order overwrites optional header fields | Low | CODE-CONFIRMED (verifier) | defect | Captain order | `doctype/ury_order/ury_order.py:2257-2258` | 02,V1 |
| ORD-013 | sync_branch_table_occupancy unauthenticated, global | Low | CODE-ADJUSTED | risk | Table occupancy | `api/table_reservation.py:638-727` | 02,V1 |
| ORD-014 | No offline/network resilience in captain app | Low | CODE-CONFIRMED (verifier) | gap | Captain order | `pos/src/captain/pages/CaptainOrder.tsx:255-266` | 02,V1 |
| PAY-ERR-01 | make_invoice wrong table/invoice gives 500 | Low | RUNTIME-REPRODUCED | defect | Payments | `doctype/ury_order/ury_order.py (set_paid_amount)` | 16 |
| PROC-03 | Fractional qty truncated in correction valuation | Low | RUNTIME-NOT-REPRODUCED (downgraded) | risk | Stock count correction | `doctype/stock_correction/stock_correction.py:~196-217` | 05,V3,11,00 |
| PROC-11 | Goods-in QC controls absent in URY | Low | CODE-CONFIRMED (verifier) | gap | Receiving / QC | `(absence) Quality Inspection not in URY code` | 05,V3,15 |
| PROC-12 | Reservation lifecycle depends on single hook | Low | CODE-CONFIRMED (verifier) | risk | Reservations | `api/ury_reservation_service.py:1556-1559,~1790-1835` | 05,V3 |
| PROD-11 | No auto write-off for cancelled cooked dishes | Low | CODE-CONFIRMED (verifier) | gap | Cancel / waste | `api/ury_kot_cancellation_service.py:~600-630` | 06,V3 |
| PROD-13 | Actual yield never affects stock or cost | Low | CODE-CONFIRMED (verifier) | gap | Yield / variance | `hooks/ury_bom.py:7-47` | 06,V3 |
| PROD-14 | Stale/contradictory docs may mislead operators | Low | CODE-ADJUSTED | risk | Documentation | `api/ury_preproduced_fulfilment_service.py:~309` | 06,V3 |
| SELF-QTY-01 | Self-order accepts qty 0.001 (zero line) | Low | RUNTIME-REPRODUCED | defect | Self-order | `api/self_ordering.py (add_customer_items)` | 16 |
| TEST-05 | e2e P0/P1 test setUp fixture ordering | Low | CODE-CONFIRMED (verifier) | gap | Test coverage | `ury_pos/test_e2e_p0_p1_flow.py:56,228` | 09 |

## Conflicts resolved

1. KOT-6: track rated High, lead row 5 lists it with the Blockers, but the lead's own text says the reprint part alone is Medium and the verifier says High is overstated. Resolved: Medium (RUNTIME-REPRODUCED authz gap, 16). ORD-003/006 and MGR-02 stay Blocker per lead.
2. MENU-12/13: verifier rates MENU-13 Low (inert) and MENU-12 High (Medium if not promised); lead says High (P1) for both. Resolved: High for both, lead authoritative. Type for MENU-13 kept as risk.
3. MENU-02: verifier High; lead says Medium. Resolved: Medium.
4. DEEP-03: 13 says High code-based risk; lead and probe 16 say Blocker, runtime-reproduced. Resolved: Blocker, RUNTIME-REPRODUCED.
5. FIN-04: verifier High (mechanism real, example corrected); runtime Q6 not reproduced and lead says Medium. Resolved: Medium, RUNTIME-NOT-REPRODUCED.
6. PROC-03: verifier Medium; runtime valued correctly and lead says Low. Resolved: Low, RUNTIME-NOT-REPRODUCED.
7. PROC-02: probe R4 could not reproduce the swallowed-failure path (found a different issue: cancel bypasses negative-stock check, Bin/ledger drift). Lead and verifier keep High. Resolved: High held per lead, evidence RUNTIME-NOT-REPRODUCED.
8. PROC-06: track rated High; verifier Medium (deliberate design). Lead says Medium. Resolved: Medium.
9. MGR-04: track rated Medium; verifier Low; probe Q2 shows the path is unreachable at runtime (DEEP-VOID fails first). Resolved: Low, CODE-ADJUSTED.
10. ORD-005: track/verifier Medium; probe Q4 did not reproduce the stale-edit race, but ORD-RACE-01 (16) reproduced the new-order race. Resolved: ORD-005 Medium, RUNTIME-NOT-REPRODUCED for the edit path; the new-order race is tracked as ORD-RACE-01 (High).
11. ORD-003: probe shows a missing consistency check (user had transfer rights), not a permission bypass, yet lead lists it as Blocker. Resolved: Blocker per lead.
12. MENU-04: track rated said staff POS also lacks add-on contract; verifier and runtime say only self-order is affected. Resolved: High, self-order only.
13. MENU-08 vs SELF-IDEM-01: same defect (no idempotency on add_customer_items), reproduced in probe 16. Kept as two rows (MENU-08 original, SELF-IDEM-01 runtime ID); count once when triaging.
14. DEEP-VOID vs MGR-04/ORD-009: void failure is a runtime defect (Blocker); MGR-04/ORD-009 stay code-level risks.
15. FIN-03: lead lists it under FIN-01 (fix together); verifier High (latent). Resolved: High, CODE-CONFIRMED.
16. TEST-01: lead gives High; 09 labels it class "a" real regression. Resolved: High.
17. FIN-06/07: lead High; verifier High "(if used)/(multi-cashier)". Resolved: High.
18. MENU-14: track rated Low, verifier Info/Low. Resolved: Low.
19. PROC-04: verifier High "arguably Medium". Resolved: High (original), CODE-CONFIRMED.
20. New IDs from probe 16 with no appendix section: PAY-ERR-01, SELF-IDEM-01, SELF-QTY-01 (all added, Low/Medium). Lead's "Q2/D3" and "D4" aliases map to DEEP-VOID and DEEP-PRICE.
# 01 Menu, pricing, self-ordering, pay-at-table (read-only audit, branch version-16)

Method: source reading only. No tests run, no repo files changed. "Needs verification" marks anything I could not prove from code alone.

## A. Journeys

### J1. Menu setup to price on order line
- Actor: URY Manager. Trigger: save URY Menu (`doctype/ury_menu/ury_menu.py`).
- Steps: `validate` (L11) fills a blank `rate` from `Item.standard_rate`. `on_update` (L63) calls `make_price_list`, which creates or reuses a Price List with `restaurant_menu=<menu>`, deletes ALL Item Price rows in it (L84-88), then inserts one Item Price per menu row (L90-106), including disabled rows.
- Source of truth: the URY Menu Item rate is copied into Item Price. The POS invoice rate is read from Item Price, not from the menu row (`price_items_for_invoice`, `doctype/ury_order/ury_order.py:1044-1121`).
- End state: the order line gets `rate = price_list_rate = Item Price` of `invoice.selling_price_list`, and ERPNext taxes are applied through the invoice's `taxes_and_charges` (branch default template).
- Status: complete in URY alone, with the defects below (MENU-01, 02, 07).
- Client-supplied rate: NOT trusted. `price_items_for_invoice` ignores any rate in the payload, so there is no client price injection in `sync_order` or `add_customer_items`.

### J2. Branch, room and order-type price list precedence
- The menu shown is resolved by `get_branch_menu` (`utils/branch_settings.py:65-90`). The room row applies if room-wise menu is on. The order-type row applies only if `cashier and order_type`. Otherwise `custom_active_menu`.
- The price list is resolved separately in at least four places, with different rules:
  - `_resolve_or_create_pos_invoice` (`ury_order.py:940, 999`) uses the table's room menu or `get_menu_name(order_type)`.
  - `sync_order` (`ury_order.py:1955, 2270`) uses `invoice.selling_price_list`.
  - The `validate` hook `validate_price_list` (`hooks/ury_pos_invoice.py:481-520`) runs on every save and overwrites it. See MENU-01.
- Status: partial. Room-wise and order-type-wise pricing is not reliably honored at save time.

### J3. Modifiers (variants and add-ons)
- Setup: Item child tables `custom_pos_add_on_items` and `custom_pos_item_variants` (each has only an `item` Link). `hooks/ury_item.py:17-26` requires each to be on SOME URY Menu Item (any menu, any branch).
- Pricing: each variant or add-on is itself an Item with its own Item Price in the menu price list. There is no surcharge or price-delta field.
- Staff POS: the React cart computes `basePrice + sum(addon.price)` client-side (`pos/src/store/pos-store.ts:236`). I found no server-side add-on handling in `sync_order` or `price_items_for_invoice`. I could not find where add-ons enter the sync payload. Needs verification, see MENU-04.
- Self-order: add-ons and variants are never sent to the server (`self-order/src/hooks/useOrderingSession.ts:25-39, 272-276`).
- Status: partial in the data model, missing in self-order.

### J4. Self-order via QR table or pickup
- Actor: anonymous customer. Trigger: scan a signed QR.
- Steps:
  - `get_ordering_context(token)` verifies the HMAC token (`api/self_ordering.py:135-167, 335-353`) and opens an `URY Ordering Session`. The raw token is returned and only its sha256 is stored.
  - `get_customer_menu`, then `add_customer_items`, then `get_customer_order`, `request_bill`, `create_payment_request`.
- State: session Active, then Expired by idle timeout (L259-288, sliding). `session.invoice` is set on the first order.
- Server-side checks in `add_customer_items` (L541-775): item must be on the menu from `resolve_restaurant_menu` (disabled=0 only), qty > 0, max 50 lines, comment truncated to 200 chars, rate re-derived server-side, and the reservation gate runs when enabled. KOT failure rolls back the whole request.
- End state: a draft POS Invoice with `custom_order_source`, `custom_ordering_session` and KOTs. Payment happens at the counter or via ERPNext Payment Request.
- Status: partial. See MENU-03, 05, 06, 08, 09.

### J5. Kiosk and table tablet
- Device auth: `device_id` plus a 40-char credential, stored as sha256 (L174-215). The Selectable-table tablet is bound by one shared per-profile `staff_pin` (L356-391).
- Status: partial. See MENU-10, 11.

### J6. Pay-at-table and payment terminal
- `api/payment_terminal.py` is an interface only. The default provider throws. Nothing in the app calls `get_payment_terminal_provider()`, and there is no `create_payment_terminal_transaction` endpoint (ripgrep finds only the comment at L22).
- Online payment goes through ERPNext Payment Request (`self_ordering.py:861-937`), which needs a Phone-type Mode of Payment linked to a Payment Gateway Account.
- Status: missing for terminal and pay-at-table. See MENU-12, 13.

---

## B. Findings

### MENU-01 (High, confirmed defect) Room-wise and order-type-wise menu price lists are overwritten on every invoice save
- Roles affected: Cashier, Captain, Customer, Manager, Accountant.
- Evidence: `ury/ury/hooks/ury_pos_invoice.py:481-520`, wired as `validate` at L23. The `if doc.restaurant_table:` block (L489-501) sets the room's price list. The next statement is a separate `if doc.order_type == "Aggregators": ... else:` (L503/514). For every non-aggregator order the `else` runs `menu_name = settings.custom_active_menu` (L515) and overwrites `selling_price_list` with the DEFAULT menu's price list.
- Expected: a table in a room with its own menu is priced from that room's menu (as `ury_order.py:940` and `get_restaurant_and_menu_name` intend). A Take Away order on an order-type-wise branch is priced from the Take Away menu (`get_menu_name`, `ury_order.py:996`).
- Actual: the invoice header is reset to the default menu's price list at every validate.
- Why tests miss it: `hooks/test_branch_series_and_price_list.py:232-244` mocks `frappe.db.get_value`, so its "PL-ROOM" expectation is satisfied by the mock's single return value, and the test never checks that the `else` clobbers it.
- Worked example: the Rooftop room menu prices Latte at 220 and the default menu prices it at 180. `sync_order` on a Rooftop table builds lines from `invoice.selling_price_list` (L2270), which was set from the room menu on first creation, so the first KOT sync may price at 220. On the next `invoice.save()` the hook flips the list to the default (180). The next appended line, or any `price_items_for_invoice` call on the reloaded doc, then uses 180. One bill can mix 220 and 180 lines. Alternatively, an item that exists only on the room menu fails with "No item price found ... in Price List" (L1100).
- Impact: wrong revenue per room or channel, a mismatch between the menu the customer saw and the price charged, and unpredictable blocking errors.
- Fix: make the `else` pair with `if not doc.restaurant_table`, or compute the menu once through a single shared resolver (including order-type) and use it everywhere. Add a test with real `get_value` data and two distinct price lists.
- Needs verification on a live bench: the mixed-price sequence. The overwrite itself is clear from the code.

### MENU-02 (High, confirmed defect) Menu save deletes every Item Price in the menu's price list, and rewrites rates even for disabled items
- Evidence: `doctype/ury_menu/ury_menu.py:84-88, 90-106`. `delete from tabItem Price where price_list=%s` followed by re-insert, with no filter on `item_code` or `valid_from`.
- Expected: only menu-managed prices change.
- Actual: any Item Price added by hand to that list (an item temporarily not on the menu, a manager override, a bulk import) vanishes on the next menu save. Open (unsubmitted) orders on that list then hit "No item price found" on their next sync. Raw `delete from` skips doc events and the version log, so there is no audit trail for price history (ERPNext accounting is not affected, as POS Invoice items store their own rate).
- Impact: a mid-service menu edit can break tables already ordering. A price change has no history.
- Fix: upsert per item, delete only rows for items removed from the menu, and keep price history through valid_from/valid_upto. Needs verification: whether `frappe.get_doc(...).insert()` triggers an "Item Price already exists" duplicate check in the same transaction (the delete runs first, so probably not).

### MENU-03 (High, code-based risk, likely blocker for guest self-order) Self-order submit calls an `allow_guest=False` availability endpoint
- Evidence: `self-order/src/hooks/useOrderingSession.ts:259-270` calls `getItemAvailability` for every cart line before `addItems`. `self-order/src/lib/availability.ts:140` calls `ury.ury.api.ury_availability.get_item_availability`. That endpoint is `@frappe.whitelist(allow_guest=False)` (`api/ury_availability.py:288`). Its `_verify_branch_scope` additionally requires a `URY User` row for the branch or a manager role (L144-160), which a Guest never has.
- Expected: the customer's own session token authorizes a customer-safe availability read.
- Actual: a Guest request to this method is rejected (permission or login error). The `catch` at L277 shows "Could not place the order", so the order cannot be placed at all when `context.branch` and `context.company` are set, which the server always sets (`self_ordering.py:302-309`).
- Needs verification: that a live Guest call is rejected. A deployment that serves the self-order SPA on a logged-in service user would hide this.
- Impact: customer-facing ordering is blocked, or ordering requires an unsafe shared login. The unit tests mock the call.
- Fix: add a session-authenticated `get_customer_availability(session, item_codes)` in `self_ordering.py`, and make `add_customer_items` enforce availability server-side (see MENU-05).

### MENU-04 (High, capability gap) Add-ons and variants are not priced, taxed or sent to the kitchen in self-order, and have no server contract in staff POS
- Evidence: the self-order payload contains only `item, qty, comment` (`useOrderingSession.ts:272-276`). `add_customer_items` accepts nothing else (`self_ordering.py:600-615`). `get_customer_product` returns variants and add-ons with rates (L449-496), so the customer sees them and can pick them in the UI. The UI notes that `variant`/`addons` are "NOT sent" (L29-32).
- Staff POS: the cart adds `addon.price` client-side (`pos/src/store/pos-store.ts:236`). I found no server-side code that validates or prices add-ons, and `price_items_for_invoice` prices only the item codes it is given. Needs verification: how POS turns selected add-ons into invoice lines. If they are sent as separate item lines, they are priced from Item Price (safe), and tax follows the invoice template. If they are folded into a line comment, they are not billed.
- Worked example (self-order): a Burger at 200 with a Cheese add-on at 30 shown in the UI. The customer taps Add Cheese and sees a 230 total. The invoice is created with Burger at 200 only. The kitchen never sees the cheese, and the customer is billed 200.
- Impact: a customer-facing mismatch between what is shown and what is billed or cooked, and a revenue leak or complaint source. Add-ons that are separate Items also need their own production unit and routing to reach the kitchen.
- Fix: accept `addons` and `variant` as item codes in `add_customer_items`, validate each against the parent's `custom_pos_add_on_items` or `custom_pos_item_variants`, price from Item Price, and append them as lines linked to the parent. Hide the selectors until then.

### MENU-05 (Medium, confirmed defect) Self-order availability is not enforced on the server unless reservation control is enabled
- Evidence: `add_customer_items` checks only `menu_names` from `resolve_restaurant_menu` (disabled=0, menu membership, L589-615). The stock or production gate is `reconcile_order_reservations`, run only `if ... reservation_control_enabled` (L704-712). `Item.disabled` is not checked, unlike `_validate_sync_items_against_menu` (`ury_order.py:1418`) on the staff path.
- Impact: with reservation control off, a customer can order sold-out or disabled items by calling the API directly. The only protection is the browser pre-check, which is MENU-03.
- Fix: check `Item.disabled` and call the same availability resolver server-side in `add_customer_items`.

### MENU-06 (Medium, confirmed defect) Self-order resolves the menu in a different way from the invoice price list, and picks an arbitrary menu for course
- Evidence:
  - Menu allow-list: `resolve_restaurant_menu(branch, room=None, order_type=..., cashier=False)` (`self_ordering.py:403-409, 589-598`). With `cashier=False`, order-type menus are never used, and `room=None` ignores room menus. A table in a room-wise branch is therefore validated and displayed against the DEFAULT menu.
  - Pricing: the invoice price list comes from the table's room menu (`ury_order.py:906-941`), then is overwritten by MENU-01.
  - Course: `menu = frappe.db.get_value("URY Menu", {"branch": invoice.branch}, "name")` (`self_ordering.py:714`). With several menus per branch this returns an arbitrary one, so `custom_course` can be wrong or empty.
- Worked example: a branch with Default and Rooftop menus. The customer on a Rooftop table sees default-menu items and prices. The invoice may price from the Rooftop list. Items not on the Rooftop list fail with "No item price found" after the customer has already added them to the cart.
- Fix: use `_resolve_menu_for_sync(branch, table=session.table, order_type=...)` for the menu display, the allow-list, the price list and the course lookup.

### MENU-07 (Medium, code-based risk) Menu rate and Item Price can diverge, and URY Menu Item `rate` shown in the app is not the billed rate
- Evidence: the POS menu returns `URY Menu Item.rate` (`ury_pos/api.py:45-64`). The bill uses Item Price (`ury_order.py:1088-1093`). They match only after a successful `make_price_list`. `Item Price.price_list_rate` is edited by hand or by an ERPNext Pricing Rule (rules are bypassed because `rate` is set directly) without updating the menu row. `price_items_for_invoice` also takes the FIRST Item Price per item (`setdefault`, L1093) with no `valid_from`/`valid_upto`/`uom`/min-qty filter, so a second dated row can be picked arbitrarily.
- Impact: the display price differs from the charged price, and there is no happy-hour or time-based pricing. Pricing Rules and ERPNext discounts are not applied.
- Fix: one source of truth. Either read the menu row rate in `price_items_for_invoice` or block manual edits of menu-owned Item Price rows. Filter by date validity and order by `valid_from desc`.

### MENU-08 (Medium, code-based risk) No idempotency or duplicate-submit guard on `add_customer_items`
- Evidence: `self_ordering.py:541-775`. There is no request id and no dedupe. Each call appends new rows (L718-719) and sends KOT deltas. The UI clears the cart only after success (`useOrderingSession.ts:277-279`).
- Impact: a double-tap, a retry after a slow response, or a network retry on a mobile QR page produces duplicated lines and KOTs, with food cooked twice. Guest customers cannot cancel (the append-only design), so staff must void.
- Fix: a client-generated `request_id` stored on the session (or the invoice row) with a unique constraint, returning the earlier result on repeat.

### MENU-09 (Medium, code-based risk) Unauthenticated endpoints: no rate limit, DB writes and commits per call, and a permanent Administrator mapping
- Evidence:
  - All 11 guest endpoints (`self_ordering.py:335-982`) have no `frappe.rate_limit`. `get_ordering_context` inserts a session row and commits (L254) on every call, and `_resolve_session` saves the session on every call (L279-286) under an Administrator elevation.
  - `_ensure_admin_branch_mapping` (L68-93) appends "Administrator" to the Branch's `URY User` table, saving the Branch doc with `ignore_permissions`. That is a permanent side effect, and it means Administrator is a "branch user" in every report or permission query that uses that table (for example `getBranch()` in `ury_pos/api.py:93-107` and `_verify_branch_scope`).
  - `get_order_status`, `get_customer_order` and `get_payment_status` return invoice data keyed only by session, which is fine, but the session token is the only credential and is sent as a plain parameter, so it can end up in access logs if sent as a GET query.
- Impact: a cheap DB-growth or CPU denial of service (a valid QR link is enough), and noise in Branch assignments.
- Fix: `@frappe.rate_limit` per IP and per token, avoid writes on read endpoints (throttle `last_activity` updates), use a dedicated technical user instead of the Administrator mapping, and expire or purge old sessions with a scheduler job (not found in `hooks.py` scheduler: needs verification).

### MENU-10 (Medium, confirmed defect) QR signing secret and staff PIN are readable by the Cashier role
- Evidence: `doctype/ury_self_ordering_profile/ury_self_ordering_profile.json` gives URY Cashier `read`. `qr_signing_secret` and `staff_pin` are plain `Data` fields at permlevel 0 (not `Password`). `ury_self_ordering_profile.py:12` auto-generates the secret.
- Impact: any cashier can read the secret and mint a valid QR token for ANY table of that profile (`_sign`, L107), or read the table PIN used to rebind tablets (L380). Knowing a table token also permits remote ordering for that table.
- Fix: set the two fields to permlevel 1 (manager only) or use the Password fieldtype with `get_password`. Allow rotating the secret and surface a "regenerate QR" action.

### MENU-11 (Low, capability gap) Table QR is static and not bound to presence
- Evidence: `generate_qr_token` signs `profile|table` only (L111-132), with no expiry or nonce, and rotating needs changing the profile secret (which invalidates all tables).
- Impact: a photo of a table QR lets anyone order remotely onto that table. The only mitigation is the staff KOT check. A malicious or prank order drops into the kitchen and onto the bill with no way to flag it. Consider per-table rotation or a staff confirmation step (`allow_add_to_running_table` partly covers this).

### MENU-12 (High, capability gap) Payment terminal and pay-at-table have no working integration, and nothing calls the provider
- Evidence: `api/payment_terminal.py:1-173` states it is an interface only. `get_payment_terminal_provider()` has no caller. There is no `create_payment_terminal_transaction` endpoint, no callback or webhook endpoint, and no signature verification. `URY Payment Terminal Transaction` has `transaction_id` unique (the only idempotency primitive), but nothing writes to it except the Simulated provider.
- Reconciliation to invoice: no Payment Entry, no POS Invoice payment row, and no link back to the invoice other than the `invoice` Link on the transaction. The customer-payment path `create_payment_request` relies on ERPNext Payment Request and the gateway webhook, and the module explicitly does not verify webhooks (`self_ordering.py:850-857`).
- Impact: pay-at-table by card on a captain handheld or kiosk is not available. Anything marketed as pay-at-table requires manual cashier settlement.
- Fix: implement a vendor adapter plus a signed callback endpoint that is idempotent on `transaction_id` and posts one payment row on the POS Invoice.

### MENU-13 (Medium, confirmed defect) `register_simulated_terminal_provider` is whitelisted with no role check
- Evidence: `api/payment_terminal.py:152-159`, `@frappe.whitelist()`. Any logged-in user can call it. It swaps the process-global provider (`global _payment_terminal_provider`) to a simulator whose `start_transaction` marks any amount as `Approved` instantly (L99-124).
- Impact: currently inert because nothing consumes the provider (MENU-12). If a real consumer is added, any authenticated user can flip a worker to approve-all in production, and the swap is per-process, so behavior would differ between gunicorn workers.
- Fix: remove the whitelist, or restrict it to System Manager and developer mode.

### MENU-14 (Low, confirmed defect) `create_payment_request` for a draft invoice can be repeated and each call creates a new Payment Request
- Evidence: `self_ordering.py:861-937`. There is no lookup for an existing open Payment Request before `make_payment_request` (L897-904), and the invoice can still be modified afterwards (customer adds items after the request is made, so the Payment Request amount is stale). `get_payment_status` only returns the latest by creation.
- Impact: duplicate or stale payment requests, and a paid amount that does not match the final bill. Needs verification of ERPNext's own duplicate handling for POS Invoice.
- Fix: reuse an open request, and block `add_customer_items` once a request is paid or pending, or cancel and recreate it on change.

### MENU-15 (Low, capability gap) Item-level tax per item is not handled in the self-order or menu path
- Evidence: `price_items_for_invoice` sets no `item_tax_template`. Tax is only the invoice-level `taxes_and_charges` from the branch default (`ury_order.py:938, 1963`). Item Tax Template on the Item (for example a 5% vs 18% split) is applied by ERPNext's own `set_missing_values`/taxes calculation on save (needs verification), but add-ons as separate items inherit only their own Item Tax Template.
- Impact: only a risk if the chain mixes GST rates per item. Verify with a mixed-rate test invoice.

---

## C. Positive controls verified (so the lead does not re-test them)
- Client cannot submit a rate: `price_items_for_invoice` ignores payload rates (L1103-1117). Self-order does not read `rate` from `items` at all.
- Item must be in the resolved menu and not disabled: `add_customer_items` L589-607 and `get_customer_product` L437-439.
- QR tokens are HMAC-SHA256 signed and compared with `hmac.compare_digest`. The table must belong to the profile's branch (L159-166).
- Sessions: only the sha256 of the token is stored, sliding idle timeout, status Expired. Device credential is hashed.
- Branch, table, profile and customer all derive from the session, never from client parameters.
- KOT failure rolls back the whole order (L765-773), so no silent kitchen loss.
- Table-already-occupied guard when `allow_add_to_running_table` is off (L565-580).

## D. Dependencies and manual work
- Menu to price needs the URY Menu saved (the Price List is auto-created) and the Branch `custom_active_menu`, `custom_room_wise_menu`, `custom_order_type_wise_menu` configured correctly.
- Self-order needs a URY Self Ordering Profile (branch, POS Profile, default customer, secret), a QR per table printed manually, a Mode of Payment on the POS Profile, and for online pay a Phone-type Mode of Payment plus a Payment Gateway Account. The terminal needs a vendor adapter that does not exist.
# 02 Captain / Customer Order Journeys (table to order to bill)

Scope: source-only read of `ury/ury/doctype/ury_order/ury_order.py` (UO), `ury/ury_pos/api.py`, `ury/ury/hooks/ury_pos_invoice.py` (HK), `ury/ury/api/ury_kot_generate.py` (KG), `ury/ury/api/table_reservation.py`, `pos/src/captain/pages/CaptainOrder.tsx`. No tests run, nothing modified.

## 1. Source of truth

There is no "URY Order" record (`class URYOrder(Document): pass`, UO:45). The draft **POS Invoice** (docstatus 0) is the order. URY KOT rows are derived (diff of previous vs current lines, KG:565). `URY Table.occupied` / `latest_invoice_time` is a denormalised cache written from at least six places (sync_order, table_transfer, release_tables_after_print, release_merged_tables hook, cancel, sync_branch_table_occupancy). Truth for "is the table busy" is really "exists draft POS Invoice with invoice_printed=0", but the flag is what the floor UI shows.

## 2. Journey records

| Journey | Actor | Trigger | Steps / state transitions | Source of truth | End state | Status | Dependency |
|---|---|---|---|---|---|---|---|
| Dine-in | Captain (URY Captain), cashier | Table tap | get_table_order_context -> sync_order(items, last_modified_time) creates/updates draft POS Invoice (UO:1995), kot_execute diffs lines and creates KOT per production unit, table set occupied=1 (UO:2389) -> bill print sets invoice_printed and frees table (public/js/pos_print.js:31 -> UO:420) -> make_invoice (UO:2827) submits, frees table | POS Invoice draft | Submitted invoice, table free | complete (happy path) | URY-native + POS Profile flags (remove_items, transfer_role_permissions, role_allowed_for_billing, custom_enable_payment_without_printing) |
| Takeaway | Cashier/captain | New order, no table | Same sync_order, `table=None`, no table lookup, `invoice=None` creates a new draft each call | POS Invoice | Submitted | partial: no idempotency (ORD-002) | URY-native |
| Delivery | Cashier | order_type "Delivery" | Same as takeaway. No delivery-specific record (driver, address, status, dispatch) found in this scope. | POS Invoice | Submitted | missing: delivery lifecycle beyond order_type string (capability gap, ORD-011) | ERPNext Customer address / manual |
| Aggregator | Cashier | order_type "Aggregators" + aggregator_id | sync_order resolves price list from Branch.Aggregator Settings by customer (UO:2300-2306, validate_price_list HK:510); customer locked on change (UO:1776); aggregator_id stored in custom_aggregator_id | POS Invoice + Aggregator Settings (child of Branch) | Submitted with aggregator MOP | partial: manual entry, no inbound API/webhook, no aggregator order-status sync in scope | config (Aggregator Settings) + manual keying |
| Amend after fire | Captain | Edit cart on open order | Full cart resent, items replaced (UO:2352), kot_execute emits "New Order"/"Order Modified" for positive deltas and cancel-KOT for negatives (KG:582-640). Reduction gate: `_can_remove_sent_items` (UO:1190) | POS Invoice lines + KOT | OK | complete in code; kitchen-state awareness unverified (ORD-010) | POS Profile `remove_items` |
| Void/cancel order | Manager/cashier | cancel_order (UO:2686) | releases tables, cancel_kot, release reservations, submit then cancel the draft | POS Invoice docstatus 2 | cancelled | partial: no ownership check, no branch check on same-session user other than getBranch (ORD-009) | URY-native |
| Table transfer | Role in transfer_role_permissions | table_transfer (UO:2500) | set occupied on new, free `table`, save invoice, retarget unverified KOTs (UO:3005) | POS Invoice.restaurant_table | moved | partial: defect ORD-003 | URY-native |
| Captain transfer | transfer role | captain_transfer (UO:2576) | changes invoice.waiter | POS Invoice.waiter | ok | complete | URY-native |
| Split bill | Captain/cashier | split_bill (UO:592) | moves lines to new sibling draft, reservations reconciled; branch + ownership gates present | POS Invoice (siblings via custom_split_group) | siblings | complete; but table-free interaction ORD-004 | URY-native |
| Merge bill | Captain/cashier | merge_bills (ury_pos/api.py:1969) | cross-links two drafts, mirrors detail rows | POS Invoice pair | linked | partial: ORD-007 | URY-native |
| Merge tables | anyone logged in | merge_tables_batch (UO:55) | writes `merged_with` cluster | URY Table.merged_with | merged | defect ORD-006 | URY-native |
| Customer change | Captain | sync_order customer param | allowed on any open order except Aggregators (UO:1776); skipped when order type is changed (UO:2183 `if not order_type_change`) | POS Invoice.customer | ok | complete | URY-native |

## 3. Findings

### ORD-001 (High, confirmed defect / code-based risk) kot_execute is a public whitelisted endpoint that trusts client-supplied items
- Evidence: `ury/ury/api/ury_kot_generate.py:564-565` (`@frappe.whitelist() def kot_execute`), `:580-581` (`load_json(current_items)`, `load_json(previous_items)` straight from the request). Only gate is `frappe.has_permission("POS Invoice","write",doc=...)` at `:573-575`. None of sync_order's ownership, billed-state, branch, room, menu validation or pricing runs.
- Expected: KOTs generated only from the saved invoice lines.
- Actual: any user with write permission on a POS Invoice can post arbitrary current_items and have the kitchen produce them, with nothing added to the bill; or post an empty current list to raise cancel KOTs.
- Example: Captain B calls `kot_execute("ACC-PSINV-1", "Guest", "T5", [{"item":"STEAK","qty":2}], [])`. Two steaks print in the kitchen, invoice unchanged.
- Impact: food leakage / theft channel, stock reservation drift, kitchen/billing mismatch. Not visible in invoice audit trail.
- Fix: make `kot_execute` private (drop whitelist) and call only from sync_order; or recompute items from the saved invoice server-side.

### ORD-002 (High, code-based risk) No idempotency key for sync_order; retries duplicate takeaway/delivery/aggregator orders and Dine-In retry reports a false failure
- Evidence: sync_order signature has no request id (`UO:1995-2013`). Non-table path with `invoice=None` always builds a new unsaved invoice (`_resolve_or_create_pos_invoice`, UO:966-1004 else-branch, `invoice_name` None). Frontend sends no key and has no offline queue or in-flight dedupe beyond the `isSubmitting` flag (`CaptainOrder.tsx:227,290`; `pos/src/lib/order-api.ts:115-116`).
- Expected: a retried request after a dropped response returns the same invoice.
- Actual: takeaway/delivery: second call creates a second invoice and second KOT set. Dine-In: second call hits "Table occupied" Failure (UO:2163-2172) because a draft already exists, the captain toast says "Failed to send the order" (`CaptainOrder.tsx:262-266`) although the order and KOT already exist, inviting manual re-entry on another path.
- Example: Wi-Fi drops after server commit on a takeaway order; cashier taps Send again: two invoices, two KOTs, kitchen cooks double.
- Fix: client-generated `client_request_id` stored on the invoice (unique index) and returned on replay; treat "same id" as success.

### ORD-003 (High, confirmed defect) table_transfer does not verify `table` belongs to `invoice`, or that the invoice is open
- Evidence: UO:2500-2560. `current_table = get_doc("URY Table", table)` (2501) is freed at 2556-2560 with no check that `pos_invoice.restaurant_table == table`, `docstatus == 0`, or the caller's branch matches `pos_invoice.branch`.
- Expected: only the invoice's own table is freed.
- Actual: a caller with transfer role passes `table=<any other table>`: that table (with another live order) is flagged free while its draft is unpaid; the invoice itself keeps pointing at the new table and the old real table stays occupied (stuck flag until the self-heal sweep). The free/occupied read-check (`new_table.occupied == 1`, 2527) and set (2551) are not locked, so two simultaneous transfers to the same free table both succeed.
- Impact: table status leaks both ways; double seating.
- Fix: assert `pos_invoice.restaurant_table == table`, docstatus 0, branch match; `SELECT ... FOR UPDATE` on both table rows.

### ORD-004 (High, confirmed defect) on_submit hook frees the table unconditionally, even when another open order sits on it
- Evidence: `ury/ury/hooks/ury_pos_invoice.py:693-732` (`on_submit -> release_merged_tables`) sets `occupied=0` for the invoice's table with no open-invoice check. The careful check `_free_tables_if_no_open_invoices` (UO:543, called UO:2934) runs only after submit and is overridden because the hook already freed the table.
- Scenario: table T: bill A printed (print already frees T, UO:420-449), party B seated, draft B created (occupied=1 at UO:2389). A is paid: hook sets T occupied=0 while B is open and unpaid. Same for split siblings: paying sibling 1 frees T while sibling 2 is still a draft.
- Impact: floor shows a busy table as free; double seating; reservation locks bypassed. `sync_branch_table_occupancy` does not re-mark (it only frees, table_reservation.py:638-727).
- Fix: in the hook, reuse `_free_tables_if_no_open_invoices`; never `set_value occupied=0` blindly.

### ORD-005 (Medium, code-based risk) Optimistic concurrency is not atomic and is skipped for billing users; new-order race creates duplicate drafts
- Evidence: modified compare at UO:2131-2162 reads `invoice.modified` loaded earlier (no `for_update`), then writes at 2352-2358. The else branch (2162-2172: "Table occupied" guard) is skipped when `billing_user` is true, so a cashier whose client omits `last_modified_time` overwrites the full item list (2352 replaces all lines) with no staleness check. Duplicate-draft guard `restrict_existing_order` (HK:522-573, `before_insert`) is a plain `exists()` check with no lock or unique index and exempts `custom_split_from` invoices.
- Example: two captains (or captain + self-order session) open a free table simultaneously; both pass `get_order_invoice` (new_doc) and both insert; two draft invoices on one table.
- Mitigation present: captain ownership gate (UO:2111-2118) prevents two different captains editing one existing order; elevated/billing users are not blocked.
- Fix: row lock on the URY Table (or invoice) at sync start, unique draft-per-table constraint, require last_modified_time for every update.

### ORD-006 (High, confirmed defect) merge_tables_batch / merge_free_tables / unmerge_tables have no authorization or branch checks
- Evidence: UO:48-55 and UO:496-526 are `@frappe.whitelist()` with no `has_permission`, no `getBranch()`, writes via `frappe.db.set_value` (permission bypass) and `frappe.db.commit()` (UO:523).
- Impact: any authenticated user (any role, any branch) can merge or unmerge any branch's tables, corrupting cluster membership used by billing and occupancy; unmerge is refused only while drafts exist.
- Fix: require POS Profile transfer/billing role and branch match, as table_transfer does.

### ORD-007 (Medium, code-based risk) merge_bills lacks branch-of-user, ownership and printed-state gates
- Evidence: `ury_pos/api.py:1969-2095`. Only `has_permission("write")` on both invoices and same-branch pair check; no `_enforce_order_access`, no `getBranch()` comparison, and not blocked after invoice_printed. Contrast split_bill, which calls `_enforce_order_access(require_modify=True)` (UO:612-617).
- Impact: a captain can attach another captain's bill; a printed bill can silently change total via detail rows. make_invoice later allocates payments across both (UO:2867-2897), so a mis-merge mis-settles cash.
- Fix: reuse split_bill's gates.

### ORD-008 (Medium, code-based risk) Settlement endpoints lack billing-role / branch / ownership enforcement
- Evidence: `submit_order_invoice` (UO:2940-2948) loads with `get_doc` and submits with no `has_permission`, branch, or `role_allowed_for_billing` check beyond whatever the doctype perm gives on submit. `make_invoice` (UO:2827) uses `get_order_invoice` (read perm + branch) but never checks `role_allowed_for_billing`; the owning captain passes `_enforce_order_access` as `is_mine` (UO:1161,1172), so the cashier-only step relies on the client UI. Discount role check is server-side (UO:2846-2850), good.
- Impact: can't confirm exploitability without role matrix (depends on POS Invoice submit permission for Captain); flagged as risk.
- Fix: enforce `role_allowed_for_billing` and branch in both.

### ORD-009 (Medium, code-based risk) cancel_order has no ownership/state gate and cancels submitted (paid) invoices
- Evidence: UO:2686-2776. Gate = doctype `cancel` permission plus `getBranch()` match (2699-2706); no ownership, no check that kitchen has served items, reason not required (reason may be empty string, `release_order_reservations` handles blank). Calls `pos_invoice.cancel()` even for docstatus 1 (paid) invoices. `cancel_kot` (UO:2952-3002) cancels every issued KOT (`docstatus=2`) regardless of preparation status.
- Impact: any holder of cancel right in the branch can void any captain's order; fraud alert only when order older than threshold (2735-2755). Ledger reversal for paid orders is done by ERPNext cancel; that is acceptable but unguarded by reason.
- Fix: require non-empty reason, role gate, block cancel when kitchen status past "Ready For Prepare" unless manager.

### ORD-010 (Medium, capability gap / unverified) Amendments after fire are not checked against kitchen progress
- Evidence: kot_execute (KG:582-640) emits a "Partially cancelled" cancel-KOT for any negative delta without looking at the status of the original KOT (`change_table_in_kot` at UO:3005 does filter `order_status == "Ready For Prepare"`, showing awareness only for transfers). Reduction permission relies on `remove_items` or elevated role (UO:2284-2310).
- Impact: item already cooked/served can be removed from the bill with only a cancel ticket; no wastage record linkage found in this path (ury_wastage exists but is not called here).
- Also: `validate_invoice` (HK:337-388) enforces `remove_items` after print keyed by item_code only (multiple lines of same item collapse, HK:349-354), and ignores the elevated-manager override used by `_can_remove_sent_items`, so a manager correction after print is rejected as "Error while updating order" (UO:2357).
- Fix: surface KOT status per line, require manager approval + wastage record when status beyond New.

### ORD-011 (Medium, capability gap) Delivery has no lifecycle
No dispatch/driver/address/status handling found in scope; Delivery is only an `order_type` value on the invoice. Aggregator orders are keyed in manually (no inbound integration found in `ury/ury/api/`).

### ORD-012 (Low, confirmed defect) sync_order overwrites optional header fields on every update
- Evidence: UO:2262-2268: `invoice.custom_aggregator_id = aggregator_id` and `invoice.custom_restaurant_room = room` assigned unconditionally; a client omitting them on an edit nulls the aggregator reference and room. `no_of_pax` re-validated each save (UO:2255).
- Fix: assign only when provided.

### ORD-013 (Low, code-based risk) sync_branch_table_occupancy is unauthenticated-to-any-user and global
- Evidence: table_reservation.py:638-727, whitelisted, `branch=None` sweeps all branches; swallows all exceptions (`except Exception` log only). Any logged-in user can trigger repeated full scans. Also it releases tables whose only invoice is printed-unpaid (consistent with print-frees-table design but means a printed-unpaid table is shown free by design; track via getPosInvoice).

### ORD-014 (Low, code-based risk) Offline/network resilience absent in captain app
No service worker, queue or retry in `pos/src` (searched for workbox/serviceWorker/retry); a failed sync leaves the cart in memory only. Combined with ORD-002, double-send risk when staff retry manually.

## 4. Permission check summary on whitelisted endpoints

| Endpoint | Gate present | Gap |
|---|---|---|
| sync_order UO:1995 | POS Invoice write, owner/elevated/billing, branch, room, printed | none significant |
| get_order_invoice UO:1010 | read + branch | existing-draft path only; new-invoice template returned to any user |
| table_transfer UO:2500 | write + transfer role | no branch of caller, no table/invoice binding (ORD-003) |
| captain_transfer UO:2576 | write + transfer role + target eligibility | `currentCaptain` param unused/unchecked; no caller-branch check |
| cancel_order UO:2686 | cancel perm + branch | ORD-009 |
| make_invoice / submit_order_invoice | partial | ORD-008 |
| split_bill UO:592 | write, branch, ownership | good |
| merge_bills | write on both | ORD-007 |
| merge_tables_batch / unmerge_tables / merge_free_tables | none | ORD-006 |
| kot_execute | write only, client items | ORD-001 |
| getPosInvoiceItems / get_split_group / getInvoiceForCashier | read + branch / role scoped | good |

## 5. Tested / not tested
Static analysis only; existing tests not run. Not verified: stock reservation edge cases, kitchen-display behaviour on cancel KOT, serve/ PWA flows, self_ordering.py (customer-QR path) beyond its use of `_resolve_or_create_pos_invoice(check_permission=False)`.
# 03 - KOT routing and KDS (audit, source-only, branch version-16)

Paths relative to `/home/ubuntu/ury/ury/ury/` unless stated. All line numbers verified against HEAD a3467bf8.

## 1. Journeys

| # | Journey | Actor / trigger | Steps and state transitions | Source of truth | Status | Depends on |
|---|---|---|---|---|---|---|
| J1 | Order to KOT | Captain/cashier, `sync_order` (`doctype/ury_order/ury_order.py:2280-2364`) | `past_item` is read from the saved invoice (server side, :2280); diff by stable line key (`ury_kot_generate.py:565-620` (`kot_execute`)); positive delta becomes "New Order" (or "Order Modified" if a submitted KOT exists for invoice+unit, `ury_kot_generate.py:334` `invoice_exist`); KOT inserted+submitted; print queued after commit; realtime published | POS Invoice items; URY KOT | Complete | Production Unit config, `custom_kot_naming_series` on POS Profile |
| J2 | Routing | `resolve_production_units` (`api/ury_kot_routing.py:41-69`) | Item Group matched against every unit of the branch (many units allowed); only if none match, falls back to the Item Production Configuration unit; else no KOT plus a `msgprint` | URY Production Unit.item_groups | Complete; unrouted item is only a toast (KOT-9) | Master data |
| J3 | Qty decrease / remove after fire | Captain, needs `remove_items` permission (`ury_order.py:2300-2323`) | Negative delta or removed line becomes a "Partially cancelled" cancel-KOT per unit (`ury_kot_generate.py` (`kot_execute` cancel branch)); the chef must be a manager to acknowledge (`ury_kot_display.py:69-107`); on verify, the original KOT is hidden from KDS (`:164-190`) | URY KOT (type, verified) | Partial (KOT-1, KOT-3) | Roles |
| J4 | Full order cancel | `cancel_order` -> `cancel_kot` (`ury_order.py:2717`, `:2952-3005`) | Cancel-KOT per unit, then every open New/Modified KOT set `docstatus=2` (original disappears at once; `check_if_latest` uses the DB docstatus so the in-memory 2 is legal) | URY KOT | Complete | - |
| J5 | KDS prep -> ready -> served | Chef on Mosaic (`mosaic/src/components/kot.vue:459-535`) | Single "Serve" click loops over items calling `mark_item_ready` then `serve_item_execution` (fresh idempotency key each), then legacy `serve_kot` sets `order_status=Served`. `start_item_execution` (IN_PREPARATION) is never called by any frontend | URY KOT Item Execution (per item) + URY KOT.order_status (legacy) | Partial: no "preparing" step (KOT-7) | - |
| J6 | Reprint | Captain/cashier (`api/ury_kot_reprint.py:35-124`) | Rebuilds a synthetic KOT from current invoice lines per unit and prints | POS Invoice | Partial (KOT-8) | `custom_enable_kot_reprint`, printer rows |
| J7 | Print failure and retry | Print worker `pos` queue (`printing/kot_print_jobs.py`) | Per-printer failures logged and swallowed; no retry, no operator alert; `retry_print_job` exists (`printing/api.py:12`) but no POS/Mosaic caller | Error Log, URY Print Job | Partial (KOT-5, KOT-10) | `pos` RQ worker, CUPS |
| J8 | Order numbering | `POS Invoice.after_insert` (`api/ury_kot_order_number.py:25-85`) | `order_no = invoice_counter - counter at shift opening`; copied to KOT `order_no` | POS Opening Entry.custom_ury_last_invoice | Partial (KOT-4, KOT-11) | POS Opening Entry open |
| J9 | Scheduler safety net | cron every minute `kotValidationThread` (`hooks.py:378`) | Draft invoices 1-5 min old with no KOT get "Duplicate" KOTs per unit | URY KOT.validation_dedup_key | Defective (KOT-2) | - |
| J10 | KOT-level cancel services (`ury_kot_cancellation_service.py`, `ury_kot_execution_service.py`) | Intended: chef/manager | Separate URY KOT Execution state machine (QUEUED/IN_PREP/READY/SERVED/CANCELLED_*) | URY KOT Execution | Not wired to any frontend or to order_status (grep of `mosaic/src`, `pos/src`: only `resolve_cancellation_disposition` is called) | - |

Two parallel state machines exist (item-level execution used by Mosaic; KOT-level execution used by nobody) plus the legacy `order_status`. `get_order_kot_status` (`api/ury_order_kot_status.py`) reads item-level + order_status only.

## 2. Findings

### KOT-1 (High, confirmed defect) - Confirming a partial cancel hides the whole original KOT from the kitchen
- Roles: Chef, Captain, customer (food never made).
- Evidence: `api/ury_kot_display.py:164-190` `_get_cancel_confirmed_original_kots` includes type `Partially cancelled` (:173) and returns every name in `original_kot`; `kot_list` skips those KOTs entirely (`:302`, `if kot.name in cancelled_original_kots: continue`).
- Expected: a partial cancel (3 -> 2 biryani) should strike only the cancelled qty; the remaining lines stay on the screen.
- Actual: once a manager verifies the cancel-KOT, the original ticket (all its other lines, e.g. 2 biryani, 1 naan) vanishes from every KDS list.
- Example: KOT-A has 3 biryani + 2 naan, not yet cooked. Captain reduces biryani to 2. Cancel-KOT "Partially cancelled" is created for 1. Manager confirms. KOT-A is removed; 2 biryani and 2 naan are never shown/cooked.
- Impact: missing food, guest complaint, silent revenue/stock mismatch.
- Fix: hide the original only for type `Cancelled`; for `Partially cancelled` keep the original and render the cancelled qty (the item rows already carry `cancelled_qty`).

### KOT-2 (High, confirmed defect) - Scheduler fallback KOT creation is wrong in three ways
- Evidence: `api/ury_kot_validation.py:56` `production_items = []` is initialised once outside the per-unit loop (:62) and never reset (:74 appends) so unit B's KOT contains unit A's items. `:48` reads `pos_profile.kot_naming_series` (legacy field) while the live path uses `custom_kot_naming_series` (`ury_kot_generate.py` `kot_execute`); `:118` reads `posInvoice.order_no` (not a POS Invoice field; real one is `custom_ury_order_number`). It also routes by Item Group only (no configured-unit fallback, `:64-72`) so the commit 08437bb4 behaviour is not applied. `process_invoice` is also invoked with a row dict (`:22`), `owner = waiter if not invoice.restaurant_table else waiter` (:46) is a no-op conditional.
- Expected: same routing as the live path, one KOT per unit with only that unit's items, correct series and order number.
- Actual: kitchen A (e.g. bar) receives the grill's items and vice versa; KOT named without the profile's series; KOT shows no order number.
- Example: draft invoice with a Coffee (Bar unit) and a Burger (Grill unit) misses its live KOT (worker restart between invoice save and KOT). Scheduler creates Bar KOT {Coffee} and Grill KOT {Coffee, Burger}: coffee made twice.
- Impact: duplicated production, wrong stock deduction on MTO items, wasted food. Only triggers when the live path failed, but that is exactly when this net is relied on.
- Fix: reuse `resolve_production_units` and `create_kot_doc`-style building; reset the list per unit; read `custom_kot_naming_series` and `custom_ury_order_number`.

### KOT-3 (Medium, capability gap/risk) - Only managers can acknowledge a cancelled KOT, so a cancelled ticket stays on the KDS
- Evidence: `ury_kot_display.py:69-76` restricts `confirm_cancel_kot` to `URY Manager/URY Admin/System Manager`; Mosaic calls it from the chef's screen (`mosaic/src/components/kot.vue:446`) and only logs failures (`:451`).
- Expected: the cooking station can dismiss a cancel ticket (or the cancel is auto-acknowledged when nothing started).
- Actual: a chef without manager role gets a PermissionError swallowed in the console; the cancel ticket and original remain until the 3-hour window ends (`KOT_DISPLAY_WINDOW_HOURS`, `:193`). Cooks may keep making a cancelled item.
- Fix: allow Chef roles (branch-scoped) to verify, keep manager role for after-start cancellations; surface the error in the UI.

### KOT-4 (Medium, code-based risk) - Order numbers are gap-prone, can leak the raw invoice counter, and race on the first order of a shift
- Evidence: `api/ury_kot_order_number.py:39-51`: number = `int(name[-5:])` of the new invoice minus counter at opening. The counter is the shared POS Invoice naming series, so other profiles/branches, aggregator invoices and non-KOT invoices consume numbers; result is gaps (1, 4, 9...). If the difference is <= 0 (series reset, new year, odd naming) the code stores the full counter instead (`:51`) and drops the `AGR - ` prefix. `[-5:]` breaks past 99999 or with a different naming series. First order of a shift (`:52-85`) uses `get_last_doc` (latest by creation) - two simultaneous first invoices both write `"1"` and both set the opening baseline.
- Expected: dense sequential per profile per business day, unique per branch+day.
- Example: profile A and B share the series; A's tickets read 3, 7, 12 while B's read 4, 5, 6, 8; at midnight rollover on year change the cashier sees "00001"-sized or large raw numbers.
- Related: the POS Profile flag `custom_reset_order_number_daily` only switches the KDS label between `order_no` and `invoice[-4:]` (`mosaic kot.vue:111`, `ury_kot_display.py:282`); numbering resets per POS Opening Entry (shift), not per business day. Two shifts per day restart at 1 and collide on a branch KDS. `kot_list` takes this flag and `custom_kot_warning_time` from an arbitrary first POS Profile of the branch (`ury_kot_display.py:279-290`, `get_value` with no ordering), so profiles with differing settings give nondeterministic KDS behaviour.
- Fix: counter doc (per profile + business date) incremented under `SELECT ... FOR UPDATE`, rather than derived from invoice names.

### KOT-5 (Medium, confirmed defect) - A failed KOT print is invisible to the floor
- Evidence: `doctype/ury_kot/ury_kot.py:59-66` swallows every print error with a logger warning; `printing/kot_print_jobs.py` (`print_on_printer`, `:215-232`) logs to Error Log only; `retry_print_job` (`printing/api.py:12`) has no frontend caller (no match in `mosaic/src` or `pos/src`); `reprint_kot` returns `"Success"` if any one printer worked (`ury_kot_reprint.py:122`).
- Expected: failed KOT print shows on POS/KDS and is one-tap retryable; the kitchen is told the ticket exists even when paper failed.
- Actual: printer jam or CUPS down means the ticket is only in the Error Log; the KDS shows it only if the unit uses a screen. For paper-only kitchens the order is lost until a customer complains. The 1-minute scheduler does not detect it (KOT exists).
- Fix: expose failed print jobs per invoice in `get_order_kot_status`, add a retry button calling a permission-checked retry.

### KOT-6 (High, confirmed defect, security) - `retry_print_job` has no authorization or branch check
- Evidence: `printing/api.py:12-80`: only `@frappe.whitelist()`; no `has_permission`, no role, no branch check; accepts `target_printer` (any Network Printer Settings) and reads the stored PDF path of any job id.
- Expected: caller must be able to read the job's invoice/KOT and the target printer must belong to the caller's branch.
- Actual: any logged-in user can resubmit any branch's bill/KOT to any printer, including re-printing another branch's bill, and spam printers.
- Fix: `frappe.has_permission(reference_doctype, "read", name)`, `getBranch()` match, printer allow-list.

### KOT-7 (Medium, capability gap) - KDS has no "preparing" step and a mid-way failure leaves a half-served KOT
- Evidence: `mosaic/src/components/kot.vue:477-503` sequentially calls `mark_item_ready` + `serve_item_execution` per item; `start_item_execution` is never called from any frontend (grep). On any item failure it alerts, sets `kot.showDiv = true` and hides the card locally (`:505-512`), although earlier items are already SERVED and `serve_kot` was never reached, so `order_status` stays "Ready For Prepare".
- Expected: prep/ready/served as distinct, visible steps; serve is all-or-nothing.
- Actual: the guest-facing status goes straight to ready/served; the card disappears from the screen, reappears on next refetch with some items already served. `serve_kot` (`ury_kot_display.py:9-32`) has no idempotency, overwrites `production_time` on a second call, and does no branch check (only doc permission).
- Fix: a server-side `serve_kot_all` that locks the KOT and transitions all items in one transaction; add a Start button.

### KOT-8 (Medium, capability gap) - Reprint is an invoice-level re-synthesis, not a KOT re-fire
- Evidence: `ury_kot_reprint.py:96-123` rebuilds tickets from all current invoice lines with `qty > 0` (:97), per unit.
- Expected: reprint one KOT (what was sent, when) or only unserved items; cancellations reprinted as cancellations.
- Actual: reprinting after serving the starters prints starters again with no marker, so a station may re-cook them; cancelled items are omitted (fine) but cancel-KOT slips cannot be reprinted. Does not create a KDS ticket, so a screen-only kitchen gets nothing from "reprint".
- Fix: reprint by KOT name (`type="Duplicate"` marker), optionally only items not SERVED.

### KOT-9 (Medium, code-based risk) - An unrouted item produces only a toast; KOT creation then silently skips it
- Evidence: `ury_kot_generate.py` `process_items_for_kot` (`:276`, msgprint at `:326`); `resolve_production_units` returns `[]` when neither Item Group nor configuration matches (`ury_kot_routing.py:41-69`).
- Expected: block the order line (or flag the invoice) so the kitchen never misses a billed item.
- Actual: an invoice line is saved and billed but no KOT exists; the message is a `msgprint` that is dismissed on POS. If no item of the order routes, `process_items_for_kot` returns `[]`, no waiter slip is queued, and the scheduler net (KOT-2) creates nothing either (Item Group not on any unit).
- Example: new menu item in a new Item Group not yet added to any unit; sold all day, never cooked.
- Fix: config validation at Item/Menu save and a hard `frappe.throw` option (POS Profile flag) at sync time; also list "orders with unrouted lines" on a manager report.

### KOT-10 (Medium, code-based risk) - Realtime events are published before commit and serve/ready publish none
- Evidence: `doctype/ury_kot/ury_kot.py:176` `frappe.publish_realtime(...)` in `on_submit` without `after_commit=True`; `kot_error_` channel same (`ury_kot_validation.py:186`). `serve_kot` (`ury_kot_display.py:30-32`) and `change_table_in_kot` use plain `db.set_value`; the former publishes nothing, the latter publishes an empty payload (`ury_order.py:3040`).
- Expected: KDS events only for committed KOTs; a second screen for the same unit (expo/pass) learns of "served" instantly.
- Actual: if `sync_order` fails after KOT submit (the code rolls the whole request back, `ury_order.py:2366-2372`), the KDS has already received and `unshift`ed a KOT that does not exist; a served KOT stays on other screens until a manual refresh. Also the handler in `kot.vue:~805-815`, `unshift` at `:815` both refetches and then `unshift`s the same KOT when `last_kot_time` differs, giving a duplicate card until the next fetch.
- Fix: `after_commit=True`, publish a `kot_served` event, dedupe by `name`.

### KOT-11 (Medium, confirmed defect) - KDS drops long-running KOTs after 3 hours
- Evidence: `ury_kot_display.py:193,214-219`: filter `creation >= now - 3h` for both active and served lists and for `production_unit_counts`.
- Expected: an unserved KOT stays visible until served/cancelled (banquet, held course, scheduled order).
- Actual: a KOT older than 3 h that is still "Ready For Prepare" disappears from KDS and counts; nothing alerts. Also for a Served view, the "served" history is 3 h only.
- Fix: window only for Served; active list unbounded by age (or alert at threshold).

### KOT-12 (Medium, code-based risk) - KOT-level cancellation services trust a caller-supplied actor and skip branch scope
- Evidence: `api/ury_kot_cancellation_service.py:282,334,408,576`: `actor = actor or frappe.session.user` (caller can supply any user, written into the audit log); none of these functions calls `_require_kot_branch_scope` (rg: no occurrence in the file), while `ury_kot_item_execution_service._require_execution_actor` does. `cancel_before_start` (:267) has no role check beyond doctype create permission (Chef/Production Manager/System Manager, `ury_kot_execution.json`).
- Impact: a Chef in branch A can cancel/record cancellation on KOTs of branch B and forge the actor in the audit trail. Mitigated by the fact that no frontend wires these functions (J10), but they are whitelisted.
- Fix: derive actor from session only; call `_require_kot_branch_scope`.

### KOT-13 (Low, confirmed defect) - Hygiene and data-leak items in KDS endpoints
- `ury_kot_display.py:371,375,392`: three debug `print()` calls in `served_kot_list` (stdout noise, leaks invoice ids into logs).
- `ury_kot_display.py:110-112`: `get_site_name` is `allow_guest=True` and returns `frappe.local.site` (information disclosure of the site name, low).
- `ury_kot_notification.py:69`: items query uses `parenttype: "KOT"` (should be `URY KOT`) and the message body (:72-80) never uses items or order number; "Order Type" shows `kot_type`; `order_id = invoice_id[-5:]` ignores `order_no`. Dedup is by subject within 5 min across the same invoice so two different KOTs of one invoice produce one alert.
- `kot_list` loads each KOT with `frappe.get_doc` and `frappe.get_doc("URY Production Unit")` in a loop (N+1) and only every 3-h window; `production_unit_counts` fine.
- Admin-role users (`URY Admin`) see all branches in `kot_list` (`:268-272`), intended but unverified against branch isolation requirement.

### KOT-14 (Low, code-based risk) - Concurrent saves on the same invoice
- `sync_order` takes no row lock; `past_item` comes from the DB read in-request (`ury_order.py:2280`). Two simultaneous requests (double tap, two captains) both compute the same delta; the second `invoice.save()` should fail with TimestampMismatch (Frappe's `check_if_latest`), which then rolls back both the order and KOT, so duplicates are unlikely but the loser surfaces as an error (`ury_order.py:2359` wraps it in a generic "Error while updating order"). Retries after a timeout are safe since the diff is server-based. Unverified at runtime.

### KOT-15 (Low, code-based risk) - Line-key context includes price/comment, so edits are cancel + re-fire
- `ury_order_reservation_service.py:59-66,95-105`: context fields include `comment`, `course`, `rate`, `price_list_rate`. When no explicit `reservation_line_key` is sent, editing a comment or a price change makes a different key: the old line is cancelled (cancel KOT to the kitchen) and a fresh New Order is fired. For comment-only edits this prints a cancel slip plus a new ticket for food possibly already in prep. Mitigated when POS clients send stable keys (`_normalize_current_line_keys`, `ury_order.py:2290`).

## 3. Verified OK (no finding)
- Items on several units produce one KOT per unit (`resolve_production_units`, `ury_kot_routing.py:58-69`); production ownership is single (`production_owner_unit`).
- Order-type-wise KDS filter is applied in both realtime (`ury_kot.py:163-167`) and list (`ury_kot_display.py:304-320`); printing is not filtered by it (intended, unverified).
- Duplicate creation between live path and scheduler is protected by unique `validation_dedup_key` (`ury_kot.json:260-266`, `ury_kot_validation.py:137-155`) but only for the first KOT per invoice+unit.
- `kot_execute` checks write permission on the invoice (`ury_kot_generate.py` start) and reads the previous state server-side.
- Print queue is flushed after commit and discarded on rollback (`kot_print_jobs.py` `_pending`).
- Item-execution endpoints check role and branch (`ury_kot_item_execution_service.py:54-62`); `serve_item_execution` refuses cancelled KOTs.

## 4. Not verified (needs a bench)
Runtime behaviour of `sync_order` under concurrent requests, real CUPS failure paths, Frappe socketio delivery, whether the POS Invoice naming series is shared between profiles at sites (code suggests it is).
# 04 Cashier journey and finance (POS open to GL)

Scope: URY `version-16` @ a3467bf8, source-only. ERPNext reference: `/home/ubuntu/frappe/benches/erp-fin/apps/erpnext` (version-16). Nothing was run or modified. Paths below are relative to `/home/ubuntu/ury/ury/` unless they start with `pos/`.

## Journey table

| Journey | Actor / trigger | State transitions | Source of truth | Status | Dependency |
|---|---|---|---|---|---|
| POS open | Cashier, opening screen (`ury_pos/api.py:1300 create_pos_opening_entry`) | POS Opening Entry draft to submitted, status Open | POS Opening Entry | complete (single cashier) / partial (multi cashier, FIN-06) | ERPNext enforces one Open entry per profile (`pos_opening_entry.check_open_pos_exists`) |
| Order to bill | Waiter/captain, then cashier | POS Invoice draft; print sets invoice_printed | POS Invoice | complete | URY |
| Pay (single/mixed/change) | Cashier, `PaymentDialog.tsx` then `make_invoice` (`ury/doctype/ury_order/ury_order.py:2827`) then submit | draft with payments, then docstatus 1 (status Paid) | POS Invoice (no GL, no stock) | partial, see FIN-02/04/05/07 | ERPNext validate_change_amount/full payment |
| Merged bill pay | Cashier, `make_invoice` merge branch + `sync_merged_invoice` | primary and secondary submitted in one request | two POS Invoices | partial, see FIN-04 | URY |
| Cancel before shift close | Cashier/manager, `cancel_order` (`ury_order.py:2686`) | draft submitted then cancelled, or Paid then cancelled | POS Invoice | partial, see FIN-12 | ERPNext before_cancel blocks once consolidated |
| Refund / return / cash in-out | none in `pos/src` or `ury_pos` | n/a | n/a | missing (FIN-11) | would be ERPNext Desk |
| Shift close | Cashier, `POSClosingDialog.tsx` then POS Closing Entry | create draft, submit, v16 queues merge | POS Closing Entry | partial, see FIN-03/06/09 | ERPNext v16 queued consolidation |
| Consolidation to SI/GL | POS Closing Entry on_submit, then POS Invoice Merge Log (URY override `class_overrides/pos_invoice_merge_log.py`) | one SI (is_consolidated) per merge, credit notes per return | consolidated SI + GL + SLE | defective on this branch, see FIN-01 | ERPNext |
| Round-off JE | SI on_submit `hooks/ury_sales_invoice.py:82` | JE linked to SI field `cash_discount_journal_entry` | JE | defective, see FIN-02/03 | URY only |
| Cancel consolidated | Manager | cancel POS Closing Entry, cascades | merge log | defective, see FIN-01 | ERPNext |

## Worked numbers used below

- Restaurant bill: items 90.00, 10% tax exclusive = 9.00, grand_total 99.00. Rounding to nearest 1 gives rounded_total 99; with 99.20 grand total it would be 99.

## Findings

### FIN-01 Consolidated SI is saved as an ordinary invoice (missing `flags.is_consolidated`)
- Severity: High. Type: confirmed defect. Roles: cashier, accountant, manager.
- Evidence: `ury/class_overrides/pos_invoice_merge_log.py:86` (SI) and `:111` (credit note) set only the field `is_consolidated = 1`. ERPNext `sales_invoice.py:339-340` resets it to 0 in validate unless `self.flags.is_consolidated` is set. Native merge log sets the flag (`pos_invoice_merge_log.py` `process_merging_into_sales_invoice`). Fix exists only on unmerged `origin/fix/consolidated-flag` (commit 88430d7d).
- Expected: consolidated SI keeps is_consolidated=1. Actual: it is 0.
- Consequences (all verified in ERPNext source):
  - `ury_sales_invoice.py:fulfil_reservations_on_consolidation` returns at its first guard, so URY stock reservations are never closed out (capacity drifts down).
  - Loyalty accrual and redemption run again on the SI (`sales_invoice.py:617-626, 750-752`) although POS Invoice already did them.
  - Coupon use is counted again (`counts_coupon_use`, line 2671).
  - `validate_pos` re-checks enabled mode of payment and mandatory POS fields (lines 1378, 1391), so a payment mode disabled after a sale can fail the whole closing.
  - `check_if_consolidated_invoice` (line 652, called at 702) no longer blocks a direct cancel of the SI. A manager can cancel the consolidated SI without cancelling the POS Closing Entry. POS Invoices still point at the cancelled SI (`consolidated_invoice` set), so they cannot be re-consolidated. Example: shift sales 1,000 vanish from GL and stock while POS Invoices still show Consolidated.
- Fix: merge `fix/consolidated-flag` (set `sales_invoice.flags.is_consolidated = True` and the same on credit notes). But see FIN-03, which becomes live once the flag is set.

### FIN-02 Round-off JE books change given to customers as a cash discount
- Severity: High. Type: confirmed defect (code reading, not run). Roles: accountant, owner.
- Evidence: `ury/hooks/ury_sales_invoice.py:90` `diff = rounded_total - paid_amount`. Reports use the correct formula `rounded_total - paid_amount + change_amount` (`report_api/sales.py:50, 118, 227`). ERPNext outstanding is `total - paid + change_amount` (`taxes_and_totals.py calculate_outstanding_amount`), and the consolidated SI keeps summed `change_amount` (`keep_change_amount`, `calculate_change_amount`). Frontend sends tendered amounts (`PaymentDialog.tsx:105-106`, change shown at `:311`), so `paid_amount` includes the overpayment.
- Example: bill rounded_total 480, cashier enters 500 cash, change 20. SI outstanding = 480 - 500 + 20 = 0. URY diff = 480 - 500 = -20, which is within the 10% ceiling (48), so the else branch posts Dr Debtors 20 (party Guest, referencing the SI) / Cr cash_discount_account 20. Result: phantom income of 20 and a reopened receivable of 20 on the SI. At session level it is the sum of all change: 600 of change on 10,000 sales posts a 600 JE; above 1,000 (10%) it silently skips, so the error is intermittent.
- Fix: `diff = outstanding_amount` (or `rounded_total - paid_amount + change_amount`), and post only for the rounding/discount component.

### FIN-03 Round-off JE will double-post with ERPNext auto write-off once FIN-01 is fixed; also skipped for credit notes
- Severity: High (latent) / Medium. Type: code-based risk.
- Evidence: `taxes_and_totals.py` (lines ~1296-1303): for consolidated SIs ERPNext sets `write_off_outstanding_amount_automatically` when `abs(outstanding) <= POS Profile.write_off_limit`; ERPNext POS Profile `write_off_limit` defaults to 1 and is mandatory. URY JE at `ury_sales_invoice.py:82-170` ignores write_off_amount.
- Example (after flag fix): three bills 10.40 each rounded to 10, paid 30. Consolidated grand 31.20, rounded 31, outstanding 1. ERPNext writes off 1 to the write-off account. URY then posts another Dr cash_discount 1 / Cr Debtors 1: debtors -1, expense counted twice.
- Credit notes: `ury_sales_invoice.py:98` `abs(diff) > flt(doc.grand_total) * 0.1` uses a negative grand_total for returns, so the condition is always true and the JE is never posted for consolidated credit notes. Return rounding differences stay as unexplained customer balance.
- Failure mode: all failures (missing `cash_discount_account`, JE error) are swallowed (`frappe.log_error` only, lines 117-120, 166-170); the SI keeps an open outstanding with no alert.
- Fix: make the JE depend on the SI's remaining `outstanding_amount` after native write-off, use abs of grand_total for the ceiling, surface failures.

### FIN-04 Merged-bill payment sync duplicates mixed payments and failures are silent
- Severity: High. Type: code-based risk (depends on merged bills + payment-without-printing two-step flow). Roles: cashier.
- Evidence: `ury/hooks/ury_pos_invoice.py:618-630`: for every row in the primary's `payments` it appends a row with `amount = target.rounded_total` and sets `paid_amount = rounded_total`. The `ignore_payment_sync` flag is only set in-memory inside `make_invoice` (`ury_order.py:2893`); in the two-step flow (`PaymentDialog.tsx:164-185`, `submit_invoice: 0` then `submit_order_invoice`, `ury_order.py:2941`) the final submit loads a fresh doc, the flag is gone, and the sync overwrites the correct per-mode split.
- Example: primary 100 and secondary 60 paid with cash 100 + card 60. After sync the secondary gets cash 60 AND card 60 (two rows of target.rounded_total), `set_pos_paid_amount` recomputes paid 120 against total 60, change_amount 60. Closing expected for card is overstated by 60.
- Same hook swallows failures (`ury_pos_invoice.py:659-664` comment "Don't re-raise"): if the secondary `submit()` fails, the primary is Paid and the secondary stays draft with payments, the cashier sees success, closing does not count its payments (only submitted invoices), cash drawer shows +60 overage and no GL for that bill.
- Also `make_invoice` merged branch: `doc_req = invoice.rounded_total` (`ury_order.py:2866`) is 0 when rounding is disabled (`disable_rounded_total`), so no payment rows are created for either bill.
- Fix: persist the payment split on both drafts and submit the target in the same transaction with raise on failure; use `rounded_total or grand_total`.

### FIN-05 Client rounding differs from server rounding
- Severity: Medium. Type: confirmed defect (code). Roles: cashier.
- Evidence: `pos/src/components/PaymentDialog.tsx:99` `finalTotal = appliedDiscount > 0 ? Math.ceil(x) : Math.round(x)`; `disable_rounded_total` is fetched (`pos/src/lib/pos-profile-api.ts:21`) but never used in components. Server uses Global Defaults rounding and currency fraction.
- Examples: (a) `disable_rounded_total=1`, grand_total 99.20: UI asks 99, server submit fails "Partial Payment in POS Transactions are not allowed" (ERPNext `validate_full_payment`, `allow_partial_payment` default 0). (b) 10% discount, discounted 94.20: UI asks 95 (ceil), server rounded_total 94, so 1 is booked as change although no cash was handed back; closing subtracts it from expected cash, so the drawer is over by 1 per such bill (and FIN-02 then posts it to cash discount). (c) 3-decimal currencies are rounded to whole units.
- Fix: use server `rounded_total` returned by `calculate_taxes_and_totals` as the amount to collect.

### FIN-06 Multi-cashier mode cannot work on v16 and Sub POS Closing never consolidates
- Severity: High (if feature is used). Type: code-based risk (runtime not executed). Roles: cashier, sub-cashier, manager.
- Evidence: ERPNext `pos_opening_entry.check_open_pos_exists` allows one Open entry per POS Profile; `ury_pos/api.py:729` returns one profile per branch (`frappe.db.exists("POS Profile", {"branch": ...})`); URY `class_overrides/pos_opening_check.py:13` and ERPNext `validate_pos_opening_entry` throw on multiple open entries. `doctype/sub_pos_closing/sub_pos_closing.py:70` `on_submit` only marks the opening Closed; no merge log is ever created. `hooks/ury_pos_closing_entry.py:147` collects only `owner == doc.user` and `pos_profile == doc.pos_profile`, and ERPNext `validate_pos_invoices` requires owner == closing user.
- Impact: sub-cashier invoices (different owner/profile) are never consolidated: no SI, no GL, no stock, no payment ledger for them. They only appear in Sub POS Closing.
- Fix: define and test the supported topology; have the main closing (or sub closing) consolidate sub invoices.

### FIN-07 Main cashier's counted cash is overwritten in multi-cashier closing
- Severity: High (multi-cashier). Type: confirmed defect. Roles: cashier, manager.
- Evidence: `hooks/ury_pos_closing_entry.py:213-216` sets `closing_amount = sub_closing + custom_closing_amount` and `difference = total - expected`. The React closing sends only `closing_amount` (`POSClosingDialog.tsx:493-498`); `custom_closing_amount` appears nowhere in `pos/`. So the main cashier's own count is replaced by the sub closing amount (or 0).
- Same function: query (`:202-209`) does not filter by profile, branch or user and takes `sub_pos_closing[0]` (any one sub closing in range, arbitrary order), then throws "No Sub POS Closing entries found" (`:219`) when none exists, blocking main closing on days with no sub cashier.
- Example: expected cash 5,000, main counted 3,000 + sub closing counted 2,000. Stored closing 2,000, difference -3,000 (should be 0).
- Fix: filter by profile/opening entry, sum all submitted sub closings, use `closing_amount` from client when `custom_closing_amount` empty.

### FIN-08 Posting date for consolidated SI follows closing date, not sale date
- Severity: Medium. Type: code-based risk. Roles: accountant.
- Evidence: `class_overrides/pos_invoice_merge_log.py:84,113` `closing_date or getdate(self.posting_date)`; native keeps the invoice's own posting date. `closing_date` only exists when POS Profile `custom_enable_opening_date` is on. Draft POS Invoices re-stamp posting date/time on every save (`transaction_base.validate_posting_time`).
- Example: shift opens 18:00 day D, sales until 02:00 D+1, closed 02:30 D+1. Flag off: all sales (including 23:00 D) post on D+1 in GL and stock; day-D P&L is understated, D+1 overstated. Flag on: everything on D at the fixed `custom_sales_closing_time`, which is also wrong for sales that actually happened after midnight if daily reporting is by calendar date. Also bills opened D 23:50 and paid D+1 00:10 carry D+1 as POS posting date.
- Fix: document the rule (business day = opening date), apply the flag by default for 24x7 shifts, and show it on closing.

### FIN-09 Closing allows open drafts and has no cash-variance control
- Severity: Medium. Type: capability gap. Roles: cashier, manager.
- Evidence: `ury/hooks/ury_pos_closing_entry.py` has no draft check for the main closing (only `sub_pos_closing.py:validate` checks drafts, by branch and cashier). `POSClosingDialog.tsx:441-455` explicitly allows blank/zero closing amounts (only a warning). Server accepts any `difference`; no JE, threshold, reason or manager approval for shortage/overage (ERPNext posts nothing for difference).
- Example: cashier closes with cash expected 12,400 and enters nothing: closing records -12,400 with no block; a printed-and-paid bill still in draft (print flow) is excluded from expected.
- Fix: gate on open/printed drafts, require reason or approval beyond a tolerance, optionally post variance to a configured account.

### FIN-10 Discounts: cap only if a Staff Discount Policy matches; policy check misses some cases
- Severity: Medium. Type: capability gap. Roles: cashier, owner.
- Evidence: `ury_order.py:2776-2820` allows any URY Cashier up to `MAX_DISCOUNT_PERCENTAGE = 100` when `custom_enable_discount` is on; no reason, no approval. `hooks/ury_pos_invoice.py:239` `apply_staff_discount_policy` returns silently if no policy matches (`if not policy: return`), and only caps `doc.discount_amount`; `_period_window` (`:178`) and `get_applicable_policy` use today, not the invoice date; item-level discounts are not counted; period-to-date is read without lock (two concurrent bills can both pass). `get_applicable_policy` is whitelisted with no permission check.
- Example: discount 100% on 99.00 bill: grand_total 0, no payment required, no approval.
- Fix: configurable max percent per role, mandatory reason, manager approval above threshold.

### FIN-11 No refund, return or cash in/out in the cashier app
- Severity: Medium. Type: capability gap. Roles: cashier, manager.
- Evidence: no `is_return`, `return_against`, credit note or cash movement code in `pos/src`, `ury_pos`, `ury/doctype/ury_order`. Only `cancel_order` (`ury_order.py:2686`). After closing, ERPNext blocks cancel of a consolidated POS Invoice (`before_cancel`), so a refund requires Desk and a credit note; consolidated credit-note rounding is not posted (FIN-03). Cash paid in/out of the drawer cannot be recorded, so expected cash in closing never reflects them.

### FIN-12 Cancelling a paid POS Invoice has no financial control; submit_order_invoice and make_invoice trust client inputs
- Severity: Medium. Type: code-based risk. Roles: cashier, manager.
- Evidence: `cancel_order` (`ury_order.py:2686-2770`) checks permission and branch, then cancels a Paid invoice with a free-text reason; only a delayed-cancel alert exists. `make_invoice` sets `invoice.pos_profile = pos_profile` from the request (`:2835`) without checking it matches the invoice branch or that the user is applicable; the invoice is then settled against that profile's open shift (cash lands in another cashier's drawer). `submit_order_invoice` (`:2941`) has no ownership/branch check and no payment check (it relies on ERPNext partial-payment validation, which a profile with `allow_partial_payment` bypasses, producing an unpaid consolidated receivable).
- Fix: derive profile from the invoice, enforce branch/owner in `submit_order_invoice`, require manager role or reason code for cancelling Paid bills.

### FIN-13 Duplicate make_invoice on a submitted bill returns a 500 instead of a clean refusal
- Severity: Low. Type: confirmed defect (fix pending). Evidence: `ury_order.py:2832` `get_order_invoice` only finds drafts; for a submitted bill it returns a new empty invoice and the totals fail with TypeError (see commit 2a52c717 on `origin/fix/make-invoice-submitted-guard`, unmerged). No duplicate posting results (no second invoice is saved), and `submit_order_invoice` is idempotent for docstatus 1. Concurrent double click on a draft: both requests load docstatus 0; the second `save` hits the timestamp check in practice, but there is no row lock (`for_update`), so this is protected only by Frappe's modified check. Status: unverified under real concurrency.

## Verified-OK observations
- POS Invoice submit posts no GL or stock (ERPNext); GL and stock happen only at consolidation, so closing with a failed consolidation leaves the day unposted (v16 queues the merge; check POS Closing Entry status Failed/Queued).
- `getInvoiceForCashier` and `get_pos_invoices` (sub closing) scope non-supervisors to their own user and branch (`ury_pos/api.py:401`, `sub_pos_closing.py:get_pos_invoices`).
- `validate_pos_close` blocks opening when a prior session was left open (`ury_pos/api.py:1176`).
- Cancel of the round-off JE follows SI cancel via `on_cancel` hook (`ury_sales_invoice.py:173`); the hook runs before Frappe's linked-document check, so ordering is fine.
- Service charge/tip: not implemented (no code), taxes only via branch tax template. Capability gap, not a defect.

## Not verified
- Runtime behaviour (no bench run, no migrations). Findings FIN-02, 04, 05, 06 rest on reading URY and ERPNext source; recommend a unit/integration test per worked example before fixing.
# 05 Procurement & Stores audit (URY version-16 @ a3467bf8)

Method: source-only read. Paths relative to /home/ubuntu/ury/ury/ury/. Not run: tests, migrations.

## Journey matrix
| Journey | Actor / trigger | Source of truth | Status | URY-native vs ERPNext |
|---|---|---|---|---|
| Demand -> Purchase MR | Manager; Sales Plan -> Production Plan submit hook (hooks.py:368) | ERPNext MR | partial | URY-native MR generator (api/ury_production_plan_material_request.py). Demand is plan-driven only. No par level / reorder level / min-stock logic in URY (rg on reorder/par: none). Stock UOM only (:487-488 `uom = stock_uom`) |
| MR -> draft PO | Buyer; auto after MR, or manual endpoint | ERPNext PO | complete for what it does | URY-native, drafts only, grouped by default supplier (api/ury_supplier_purchase_order.py:15, 384-401). Idempotent via draft-qty netting (:243-247) |
| PO approval | none | - | missing | Only workflow fixture is "URY Sales Plan" (fixtures/workflow.json). PO/MR/Stock Correction have no URY approval or value threshold; ERPNext role perms only |
| Receiving (Purchase Receipt) | Store user | ERPNext PR | ERPNext/manual | No URY hook or doctype for PR. Workspace links only (workspace/ury_purchasing). No batch/expiry capture, no packet-vs-base receiving UI |
| Incoming QC accept/reject | - | - | missing in URY | Quality Checklist/Dependent Checklist are POS-opening/closing checklists, not goods-in. No Quality Inspection integration (rg: none). Relies on ERPNext config (inspection_required_before_purchase) |
| Supplier return / debit note | - | - | missing in URY | Pure ERPNext PR/PI return. No URY surface |
| Store -> department transfer | Chef/manager; Production Plan | ERPNext Stock Entry (Material Transfer) | complete, single step | api/ury_production_transfer.py:374-563: lock Bin, revalidate, map MR -> submitted Stock Entry. No in-transit, no receipt confirmation, no discrepancy capture |
| Issue authorization / Transfer / Receipt / Return tracking | Production Manager | URY Stock Movement (shadow only) | partial, disconnected | api/ury_stock_service.py:6-10 states it never creates Stock Entry. Not linked to the real transfer above. Only caller is frontend departmentStock.ts:292 (list). See PROC-04 |
| Central kitchen -> branch / inter-branch transfer | - | - | missing | Single Store warehouse per company (get_store_warehouse(company)); no branch-to-branch, in-transit, or receipt-confirm flow in URY |
| Stock count -> correction | Branch manager, POS closing | Stock Reconciliation (gate) + Stock Correction -> Material Receipt/Issue Stock Entries | partial, defects | doctype/stock_correction, utils/stock_count_gate.py, hooks/ury_pos_closing_entry.py |
| Disposables consumption | Cashier; POS Invoice | zero-rate POS Invoice Item, deducted at consolidated SI | complete (simple) | hooks/ury_pos_invoice.py:72-173; no wastage/return reversal checked |
| Reservations and release | POS order, scheduler | URY Stock Reservation vs Bin | complete, advisory | api/ury_reservation_service.py; expire sweep 24h (:1775-1835); never writes Bin (:1556-1559) |

## Worked example (receipt -> transfer -> consumption -> correction)
1. PR receives 20 kg rice into Store (ERPNext Bin Store=20, SLE +20). No URY record.
2. Plan needs 8 kg; transfer executor creates Material Transfer SE: Store 12, Dept 8 (Bin+SLE). URY Stock Movement: nothing, unless someone manually calls transfer_to_department (shadow) - then URY says "Transferred 8" with Bin unchanged by it. If the shadow call is made for 8 and also real SE for 8, URY ledger and Bin agree only by coincidence (no link key).
3. Dept consumes 7.5 via Manufacture/POS: Bin Dept 0.5. Reservation rows stay Reserved until consolidated SI at POS close (hooks.py:281-285), so allocatable = Bin - Reserved is conservative during the shift.
4. Count shows 0.2 kg. Stock Correction qty 0.2, system 0.5, diff 0.3. Code creates Material Issue with qty 0.3 but `basic_amount = rate * int(0.3) = 0` (PROC-03). Bin/SLE move by 0.3 correctly (qty is not truncated); amount is wrong and may be recalculated by ERPNext.
Conclusion: Bin/SLE is the only consistent ledger. URY Stock Movement and URY Stock Reservation are parallel advisory records with no reconciliation job (reconcile_projection is a pure compare, api/ury_inventory_projection.py docstring).

## Findings

### PROC-01 High, confirmed defect: unconditional retry in Stock Correction failure path
- File: doctype/stock_correction/stock_correction.py:245 `if "lock" or "Lock" in str(e):` is always true (non-empty string literal).
- Expected: retry only on lock/deadlock errors. Actual: ANY exception (negative stock, missing account, validation) re-invokes create_stock_entries. <10 items: synchronous recursion until RecursionError after having committed status=Failed (:240-242); >=10 items: re-enqueues a long job forever (:246-249), each failing again.
- Example: item with no valuation and Stock Settings negative stock off -> Material Issue throws -> job loops indefinitely, queue 'long' saturates, status flips Failed/Queued.
- Also `item` may be unbound in the except message (:241) if failure precedes loop.
- Roles: Branch manager / URY Manager; impact: stuck corrections, worker starvation at month-end counts. Fix: match specific error (`"Lock wait" in str(e)` / frappe.QueryDeadlockError), cap retries, set status Failed and stop.

### PROC-02 High, confirmed defect: cancel of Stock Correction swallows failures
- File: stock_correction.py:97-107 (cancel_stock_entry) catches all exceptions and only logs; `stock_entry_doc` is unbound when a row has no stock_entry (:101-104). Cancel at :86-96 has already cancelled the correction document (`_cancel()` at :95).
- Expected: correction stays submitted if its Stock Entries cannot be cancelled. Actual: correction shows Cancelled while Material Issue/Receipt entries stay submitted; Bin keeps the adjustment, document says reversed.
- Example: SE cancel fails because later SLEs would make stock negative -> correction Cancelled, stock still reduced, no UI error.
- Related: cancel_selected_stock_entries (:583-644) is whitelisted, checks no Stock Correction permission, deletes the child row before cancelling (:610-611), commits per entry. A mid-list failure leaves earlier rows removed and cancelled while later remain. Fix: cancel SEs first inside one transaction, raise on failure, permission check on doc_name.

### PROC-03 Medium, confirmed defect: fractional quantity truncated in correction valuation
- File: stock_correction.py:211 `basic_amount = float(basic_rate) * int(qty_difference)`; also :196, :207-209 basic_rate is a "%.2f" string and always truthy, so the `item_rate` fallback (BOM cost / last purchase rate) for receipts never applies (zero valuation rate becomes "0.00").
- Expected 0.3 kg x 120 = 36. Actual 0 x 120 = 0 (set_basic_rate_manually=1 at :217). kg/L/g items (typical for kitchens) lose value posting or hit ERPNext zero-valuation errors. Also rate at 2dp loses precision for per-gram items. Fix: use flt(qty_difference), numeric rate, apply fallback when rate <= 0.
- Also print() debug statements in the posting path (:125, :130).

### PROC-04 High, capability gap: URY Stock Movement / Issue Authorization are shadow ledgers with no stock effect
- Files: api/ury_stock_service.py:6-10, 58-186; api/ury_issue_authorization.py. Transfer/Receipt/Return create only URY Stock Movement; real transfer uses Stock Entry (api/ury_production_transfer.py:550-563) with no reference to the authorization or movement.
- Consequences: "receipt confirmation" for a transfer is a record that does not gate or change stock; there is no in-transit warehouse, no discrepancy (short/over) capture, no tie to Bin. Two sources of truth; users reading departmentStock.ts see URY totals that can diverge from Bin silently.
- Also unverified: no caller found that records the real Stock Entry against an authorization.

### PROC-05 Medium, code-based risk: concurrency and input handling in stock service endpoints
- api/ury_stock_service.py:73-80 reads transferred/returned sums (:286-288 `_sum_qty`) with no row lock before inserting; two concurrent transfers can each pass `qty > remaining` and over-transfer. Same in receive_at_department :118-124, return :165.
- :74 / :120 / :166 `qty > remaining` with qty arriving as str from a whitelisted HTTP call: `_require_positive_qty` (:194-196) does `qty <= 0` first -> TypeError on strings (same pattern ury_issue_authorization.py:55-57). Not a security hole, but the endpoints only work when the client sends JSON numbers.
- :66 `actor = actor or frappe.session.user` and 105/158: any caller can pass another user's name as `actor`, which is written to `actor` and the audit_log (:291-310). Audit trail is forgeable. Same in create_issue_authorization (ury_issue_authorization.py:46). Fix: always use frappe.session.user.

### PROC-06 High, code-based risk: Stock Correction posted at a backdated fixed time can double-count movements
- File: hooks/ury_pos_closing_entry.py:303-325 `process_stock_correction`: posting time = POS period_start date + custom_wastage_time (or sales closing time, or now()) + 10 minutes; corrections are then saved/submitted with that timestamp.
- stock_correction.py:159-179 compares the counted qty to system qty AT the posting time and issues/receives only the difference.
- Expected: counted qty equals physical stock at count time. Actual: if count is done later than the posting time (or any sale/transfer happens between posting time and the actual count), the correction is computed against a stale ledger point and later movements still apply on top.
- Example: wastage_time 22:00, real count 23:30 = 40 kg; system at 22:10 = 50 kg -> Material Issue 10 backdated to 22:10; ledger movement of 10 kg sold 22:10-23:30 also applied -> system ends 30 kg while shelf has 40 kg.
- Also: failures (:333-340) mark Failed after the closing entry is already submitted (hooks.py:324 on_submit, enqueue at :289 not after_commit); no retry or alert, closing remains posted without stock correction.

### PROC-07 Medium, confirmed defect: Stock Count Gate is weak
- utils/stock_count_gate.py:67-70 closing gate accepts ANY Stock Reconciliation for the branch in draft or submitted, ever (no date/warehouse filter). One draft SR from months ago satisfies it.
- :37-44 opening gate: any submitted SR for the branch after the last opening's `modified` passes, including a one-item SR. Gate is also off unless the Alert Rule is enabled (:23).
- utils/stock_reconciliation_guards.py:11-14 one draft SR per branch; when branch is empty the filter matches branch NULL drafts, blocking unrelated SRs.
- Fix: scope by period window, warehouse and minimum coverage.

### PROC-08 Medium, code-based risk: wrong POS Opening anchor in reserved-quantity calc
- File: api/ury_stock_check.py:41-45 and :10-14: `frappe.db.get_value("POS Opening Entry", {branch, docstatus 1}, "creation")` has no order_by; frappe's default is ascending creation, so the anchor is the FIRST submitted opening for the branch, not the current one (stock_count_gate.py:31 correctly passes `order_by="creation desc"`).
- Effect: reserved qty counts every unconsolidated POS invoice since the branch's first opening (stale/orphaned invoices reduce available stock forever). Confidence: based on frappe get_value default ordering (database.py:685 area); verify on bench.

### PROC-09 Medium, capability gap: no purchase UOM / packet handling, no par levels
- api/ury_production_plan_material_request.py:347, 399, 487-488 emit MR rows in stock UOM only; ury_supplier_purchase_order.py:243-249 and 395-401 carry that qty into the PO. Suppliers selling in packets/cases get fractional-packet quantities (e.g. 2.3 packets as 2300 g).
- Branch origin/feat/purchase-packet-uom (3 unmerged commits: 704e2478 round Purchase MR to whole packets, a7d9737f, dc65c0b7) addresses MR rounding; not in version-16. Branch origin/feat/stock-correction-type adds correction_type (Raw/Processed) - not merged; stock_correction.json has no such field here.
- Demand is only plan-driven; no reorder level / par stock / safety stock replenishment for branches (no URY logic).

### PROC-10 Medium, capability gap: no approval, value cap or branch isolation on corrections and POs
- stock_correction.json perms: Stock Manager and URY Manager can create+submit (URY Manager also cancel/amend). No workflow, no reason-required (`reason` Select \nCounting Mistake\nOthers, can be blank), no value threshold, valuation rate editable per line (edit_valuation_rate used at stock_correction.py:126-127) while issue cost is still from SLE.
- No branch scoping: validate checks warehouse exists only (:323); a user can post corrections to any warehouse regardless of Stock Correction.branch (user permissions on Branch only filter reads). Production transfer permission uses Production Plan read + Stock Entry create only (api/ury_production_transfer.py:401-402) and moves from the company-wide Store warehouse.
- Draft correction pickup at closing (hooks/ury_pos_closing_entry.py:42-45) selects by branch and period_end only, not by warehouse.

### PROC-11 Low, capability gap: goods-in controls absent
- No URY logic for Purchase Receipt batch/expiry capture, over-receipt tolerance, three-way match, incoming QC, supplier debit note, or rejected-qty warehouse. Everything depends on ERPNext defaults and manual config. Exposes shelf-life/traceability gaps for chains.
- Low because ERPNext supports them natively; flagged as ops/config readiness item.

### PROC-12 Low, code-based risk: reservation lifecycle depends on a single close-out hook
- Reservations remain active until consolidated Sales Invoice (hooks.py:281-285) or 24h TTL expiry (api/ury_reservation_service.py:1805-1835). Orders cancelled via other paths or closings that fail leave capacity locked up to 24h; stale detection is only by `creation` older than TTL (:1790). Advisory only; Bin never mutated (:1556-1559).
- api/ury_inventory_projection.py:89-111 uses status list ACTIVE_STATUSES; docstring in its own text mentions both "Reserved/Fulfilled" and "not Fulfilled" (module top vs function), i.e. documentation drift.

## Verified-not-found / unverified
- Branch/Bin consistency checks: no scheduled reconciliation between URY Stock Movement, URY Stock Reservation and Bin.
- No unit tests executed.
# 06 Production, costing, COGS (read-only audit, branch version-16)

Paths relative to /home/ubuntu/ury/ury/ury. Source-only; no tests run, nothing modified.

## Architecture as verified
- POS Invoice submit writes NO stock ledger (hooks/ury_pos_invoice.py:693-695 only syncs merge + releases tables; hooks.py:266-269 adds `maybe_wire_fulfilment_on_submit`, a verify-only gate, api/ury_feature_flags.py:129-161).
- Sale-side stock/COGS is posted once at POS Closing, by the consolidated Sales Invoice (update_stock=1). Documented at hooks/ury_sales_invoice.py:198-256.
- Production side (Tier 2 only, per-branch `URY Branch Stock Policy`, api/ury_stock_policy.py): at KOT READY a `URY Fulfilment Posting Intent` is frozen, enqueued (api/ury_fulfilment_posting_service.py:1067), and posts a Manufacture Stock Entry (RM out of dept warehouse, FG in), see :1411-1439, :1477-1503, :1655-1724. Gate order reservation -> production posting -> closing reconciliation. Default (no policy row / any error) = Tier 1 all off (ury_stock_policy.py header).
- Pre-produced: Work Order + Manufacture SE via `start_batch` (api/ury_batch_manufacture_service.py:336); EXTERNAL_RECEIPT = Material Receipt (:423). Bulk Production = separate hand-built Manufacture SE.

## Worked example: dish D = 2 ingredients (A 0.2 kg, B 0.1 kg per dish), sell 3, MTO, Tier 2
1. KOT ready -> intent frozen, SE Manufacture: issue A 0.6, B 0.3 from dept warehouse at ERPNext moving-average; receive D x3 at fg_warehouse. FG rate = consumed value / 3 (ERPNext derives; no basic_rate set, `_stock_entry_items` :1163-1229). SLE: A -0.6, B -0.3, D +3. GL: Dr Stock-in-hand(D) / Cr Stock-in-hand(A,B) net zero.
2. POS Closing -> consolidated SI issues D x3 from the POS-profile warehouse at D's moving average = same value: Dr COGS / Cr Stock(D). COGS = true consumed RM cost. Reconciles with SLE (profitability reader uses `Stock Entry.total_outgoing_value`, api/ury_profitability_posted_cost.py:52-60).
3. Tier 1 (default): none of step 1 happens; sale issues D from stock that was never produced, so negative stock/closing failure or zero ingredient consumption unless items are Product Bundles. Dual-path risk, see PROD-07.
4. Void before READY: reservation released (doctype/ury_order/ury_order.py:2725), nothing posted. Void/cancel after READY: Manufacture SE stays, FG sits in dept warehouse against no sale (api/ury_kot_cancellation_service.py:375-440, explicit TODO G-08). Disposition "waste" creates a Draft `URY Wastage` only (:595+); needs manual submit. "return_to_stock" only flips a flag (:620-630).
5. Customer return after closing: consolidated credit note returns D x3 at original cost; RM never reversed by design (hooks/ury_sales_invoice.py:235-245). Inventory carries returned cooked dish at cost; no expiry/disposal flow.

## Journey table (status)
| Journey | Actor/trigger | Source of truth | Status | Native vs URY |
|---|---|---|---|---|
| Recipe/BOM + yield back-calc | Chef edits BOM | BOM (hooks/ury_bom.py:7-47) | complete | URY hook on native BOM |
| RM issue to dept | Issue Authorization | URY Issue Auth + SE | partial (unverified depth) | URY |
| MTO production posting | KOT READY / bill print | Posting Intent -> SE | complete in Tier 2; absent in Tier 1 | URY |
| Pre-produced batch | Chef start_batch | WO + Manufacture SE | partial | URY over native WO |
| Actual yield/variance | Yield Check | URY Yield Check | partial: informational only, never posts or adjusts cost | URY |
| Waste | URY Wastage submit | Material Issue SE | partial | URY |
| QC/rejection | n/a | no QC inspection in production path (no Quality Inspection refs) | missing | n/a |
| Batch/expiry/traceability | n/a | no batch_no/serial handling in production services | missing | n/a |
| COGS posting | POS Closing | native consolidated SI SLE/GL | complete (native) | native |
| Substitutions | n/a | none found in production services | missing | n/a |

## Findings

### PROD-01 [High][confirmed defect] Bulk Production cancel only flips docstatus, SLE/GL not reversed
- Roles: Production Manager, Stock Manager, Finance.
- Evidence: doctype/bulk_production/bulk_production.py:115-127 (`frappe.db.set_value("Stock Entry", name, "docstatus", 2)`).
- Expected: `Stock Entry.cancel()` reverses SLEs and GL. Actual: raw DB write; Stock Ledger Entries and GL Entries remain live, so stock/valuation and GL keep the production while the SE shows Cancelled; exceptions are swallowed into an error log, Bulk Production status unchanged.
- Example: Bulk run of 10 kg gravy, cancel it: 10 kg stays in Bin, RM stays consumed, doc says cancelled.
- Impact: permanent inventory/GL drift, audit trail lies. Fix: load each SE and `.cancel()` (ignore_links as needed), surface failures, set status.

### PROD-02 [High][confirmed defect] Bulk Production ignores BOM row UOM (uses qty not stock_qty)
- Evidence: bulk_production.py:160-169 reads `qty` only and sets no uom; compiler uses `stock_qty` correctly (api/ury_bom_compiler.py:563-567, api/ury_bom_tree.py:140-146).
- Expected: stock_qty. Actual: a BOM line of 500 g where item stock UOM is kg is issued as 500 kg-equivalent (SE row defaults to stock UOM).
- Impact: wrong consumption and cost by the conversion factor; negative stock or huge COGS. Fix: use `stock_qty` (and stock_uom).

### PROD-03 [Medium][code-based risk] Bulk Production FG value is BOM standard cost, not consumed value
- Evidence: bulk_production.py:130-195 (`set_basic_rate_manually`, FG `basic_rate`=BOM total_cost/qty, `basic_amount`=user-editable `tt_cost`; RM at get_incoming_rate or last purchase rate).
- Impact: incoming != outgoing value; the delta lands on the item expense/stock adjustment account (ERPNext behavior, not run here). Stale BOM total_cost misvalues FG; zero-rate rows forced `allow_zero_valuation_rate`. Fix: let ERPNext derive FG rate from consumed RM or require BOM cost refresh.

### PROD-04 [Medium][confirmed defect] Manufacture-requires-Work-Order enforcement is dead code
- Evidence: api/ury_manufacture_enforcement.py:92-93 unconditional `return` ("User specifically requested to disable...") before all checks; hooks.py:360-361 still wires it; docstring/test expectations claim enforcement.
- Impact: hand-built Manufacture SE for PRE_PRODUCED/IN_HOUSE items is allowed; no WO traceability; docs misleading. Fix: delete hook+docs or restore enforcement behind a setting.

### PROD-05 [Medium][code-based risk] Batch start/receive not idempotent without a caller key; receipt has no cost
- Evidence: ury_batch_manufacture_service.py:336, 423 (`idempotency_key=None`); `_find_existing_stock_entry(None)` returns None (:186-190). A retry creates a new submitted Work Order plus SE (:207-232, :395-410). `receive_batch` items have only item/qty/t_warehouse (:381-397): Material Receipt with no `basic_rate`.
- Impact: duplicate production on double-click/retry; EXTERNAL_RECEIPT stock enters at item valuation/zero or errors, so COGS for externally sourced pre-produced items is wrong/zero. Fix: require key (derive server-side) and a received rate (PO/Purchase Receipt link).

### PROD-06 [Medium][confirmed defect] Wastage approval gaps
- Evidence: api/ury_wastage.py:151 checks only `items[0]` against held qty; approver only needs a role (:36, :146-149), no approver != capturer check (System Manager is in both sets, :36-40). doctype/ury_wastage/ury_wastage.json permissions give Production Manager create + submit, and `on_submit` auto-sets Authorized (ury_wastage.py:41-52) and posts the Material Issue, so a capturer can bypass the approve API entirely, and held-qty re-validation.
- Also: module docstring (api/ury_wastage.py:1-5) says it never creates a Stock Entry but doctype does; `_resolve_bom_valuation_rate` referenced at :194 does not exist (stale). Valuation shown = BOM/last-purchase estimate (ury_wastage.py `get_item_valuation_rate`), posted value = SLE moving average; difference only visible by comparing.
- Impact: unapproved write-offs to Stock Adjustment; multi-line wastage under-validated. Fix: remove submit from capture roles or enforce workflow state; validate all lines; enforce maker-checker.

### PROD-07 [High][code-based risk] Tier 1 default leaves MTO ingredients unconsumed (dual path)
- Evidence: all production posting is gated by `realtime_production_posting_enabled` (api/ury_feature_flags.py:88-126, ury_fulfilment_posting_service.py:1770, ury_kot_item_execution_service.py:227); default policy is all off (ury_stock_policy.py header rule 1). Sale-side only issues the dish item itself at closing.
- Impact: with Tier 1 and a dish configured MTO with a BOM, RM are never consumed (food cost never hits COGS) unless the dish is a Product Bundle; or closing fails/negative stock for FG never produced. Conversely enabling Tier 2 mid-day, or Product Bundle + BOM both present, risks double consumption (`_stock_entry_items` blocks only self-issue, :1175-1190). Fix: surface per-branch tier/health in setup validation and block MTO config on Tier 1 without bundles; shadow report exists (api/ury_stock_authority_shadow_report.py) but is not an enforcement.
- Unverified: whether POS Profile selling warehouse equals the FG warehouse resolved at freeze time (`fg_warehouse`); mismatch means sale issues from a warehouse where FG was never received.

### PROD-08 [Medium][code-based risk] Stuck/dead-letter posting intent can block closing; recovery scan truncation
- Evidence: after 5 attempts FAILED intents become non-retryable dead letters (ury_fulfilment_posting_service.py:1633-1652, DEFAULT_MAX_ATTEMPTS=5 at :83); till submit downgrades missing posting to advisory when closing reconciliation is on (ury_feature_flags.py:164-190 docstring) and the consolidated SI then issues FG that was never produced. `recover_pending_posting_intents` fetches `limit=100` rows with no order/filter pushed to SQL (:1727-1745) then skips non-eligible rows in Python, so >=100 recent non-eligible rows (dead letters, fresh leases, future retries) can starve older PENDING intents. No dead-letter alert scheduled (hooks.py:375-410 has none).
- Also: SE already submitted but later step (reservation `_fulfil_reservation_once`) raises, intent retries 5x then dead-letters although stock posted; FulfilmentRecord never created so posted-cost reporting skips it (api/ury_profitability_posted_cost.py:27-41).
- Fix: filter in SQL (`status in`, `retryable`, `next_retry_at <=`) with order by creation asc; alert on dead letters; make reservation fulfil non-fatal after SE posted.

### PROD-09 [Medium][confirmed defect] Cost variance feature never produces a variance
- Evidence: api/ury_cost_variance_attribution.py:203-213: `posted_cost=None`, `variance_vs_theoretical=None`, reason FULFILMENT_POSTING_REQUIRED hard-coded; `compute_posted_cost` (:119-175) exists but `compute_variance` never calls it. Module docstring (:15-41) still claims posted_to_erpnext is always False (stale). `counted_cost` uses theoretical unit cost x counted qty (:224-226), so variance_vs_counted is just quantity difference x theoretical.
- Theoretical cost uses `Item.valuation_rate` (item-level, not warehouse; :266-274).
- Impact: Snapshot/Daily P&L variance columns empty; users think variance is zero. Fix: wire posted cost via fulfilment record, per-warehouse valuation.

### PROD-10 [Medium][code-based risk] Food-cost alert / BOM cost resolver uses price list, wrong UOM, depth cap
- Evidence: services/bom_cost_resolver.py:100 multiplies by `bom_item.qty` (row UOM) not `stock_qty`; leaf cost = first `Item Price.price_list_rate` (:111-126) with no UOM/valid-date selection; `max_depth=2` (:40) so third-level sub-assemblies fall to Item Price (often unset -> cost 0, marked incomplete); services/food_cost_alerts.py:96-98 compares per-unit cost to threshold ignoring invoice qty, modifiers, and uses buying price list, not SLE valuation.
- Impact: alerts do not reconcile with posted COGS; false positives/negatives.

### PROD-11 [Low][capability gap] Cooked-then-cancelled and returned dishes: no automatic write-off
- Evidence: api/ury_kot_cancellation_service.py:375-440 and hooks/ury_sales_invoice.py:235-245 (deliberate). `return_to_stock` only flips disposition (:620-630); "waste" makes a Draft URY Wastage needing manual submit. Impact: FG held indefinitely in dept warehouse, no expiry, food-safety risk, consumed RM not expensed. Fix: scheduled report of `disposition_required` rows and auto-draft wastage with approver.

### PROD-12 [Medium][capability gap] No batch/expiry/serial traceability or QC in production-to-sale
- Evidence: no `batch_no`/`use_serial_batch_fields`/Quality Inspection handling in api/ury_fulfilment_posting_service.py, ury_batch_manufacture_service.py, ury_preproduced_fulfilment_service.py, bulk_production.py (grep found batch refs only in yield check/reservation/wastage/stock_correction files). Impact: no lot recall from receipt to sale, no FEFO consumption, no reject/rework path. Fix: enable batch on FG/RM items and set on SE rows/consolidation.

### PROD-13 [Low][capability gap] Actual yield/variance never affects stock or cost
- Evidence: hooks/ury_bom.py:7-47 pads BOM qty from standard yield at BOM save; `record_yield_check` (api/ury_yield_variance.py:29-85) only stores a check. MTO posts consume the frozen standard BOM qty, so actual shrink never appears as variance in GL. Stale yield percent on Item does not re-flow to existing BOMs until resaved (only `custom_bom_revision` hash changes on resave).

### PROD-14 [Low][code-based risk] Stale/contradictory documentation can mislead operators
- api/ury_fulfilment_posting_service.py header and api/ury_preproduced_fulfilment_service.py:1-60 say "never creates a Stock Entry"; wastage module docstring and cost attribution docstring contradict code (see PROD-06, 09). Fix: refresh docstrings.

## Not verified
- No bench run, no live SLE comparison; GL accounts for variance in PROD-03 are from ERPNext behavior knowledge. Consolidation warehouse match (PROD-07), Issue Authorization/RM issue flow, Production Plan files, sales plan staleness were not deep-read.
# 07 Manager and workforce controls (read-only audit, branch version-16)

Method: source read plus an AST scan of all 322 @frappe.whitelist functions (script in <probe-dir>/scan.py) for mutating calls with no permission/branch token. Nothing executed. All paths are under /home/ubuntu/ury/ury/.

## Findings

MGR-01 High, confirmed defect (code-verified). Dashboard endpoints have no role or branch check: any logged-in desk user reads any branch's or company's sales.
- ury/api/ury_dashboard.py:327 get_dashboard_stats, :424, :448, :551, :624, :734, :795, :907 take `branch`/`company` from the caller and run frappe.db.sql (which skips permissions) with no check.
- The only guard in the file is _has_dashboard_cross_branch_access at :9 and the history check at :21-36, used only by get_comparable_weekday_history (:40).
- Expected: a Captain or Cashier sees only their own branch (getBranch()), and a chain view needs a manager role. Actual: a URY Captain calls the endpoint with branch=<other> or with no branch and gets chain-wide totals. The cache key (:328, :449) is per branch, not per user, so the data is shared.
- Fix: call a shared guard that requires URY Manager/Admin/System Manager or branch == getBranch().

MGR-02 High, confirmed defect. Merge and unmerge tables and print retry have no permission or branch check.
- ury/doctype/ury_order/ury_order.py:54-55 merge_tables_batch and :496-497 unmerge_tables mutate URY Table via set_value. They check the room only, not the branch or has_permission.
- ury/printing/api.py:12 retry_print_job has none either.
- ury/api/table_reservation.py:638-639 sync_branch_table_occupancy takes any branch, or None for all branches, and resets occupied flags.
- Impact: a user in branch A can free or merge branch B tables, which can break live orders. Fix: add getBranch() and has_permission checks.

MGR-03 High, capability gap. Discounts have no cap, no approval and no reason.
- ury/doctype/ury_order/ury_order.py:2773-2776 allows URY Cashier to apply up to MAX_DISCOUNT_PERCENTAGE = 100. A duplicate role set at :2849 checks roles but never a per-role cap.
- There is no manager PIN, no override record and no reason field. staff_discount_policy has track_changes unset.
- Example: a cashier settles a table at 100% off and the sale is booked with a discount percentage and nothing else. This is the main leakage path.
- Fix: per-role caps in a policy doctype, manager approval above the cap, and a mandatory reason.
- The unmerged branch origin/feature/approval-control-system-v16 (107 files, +14.5k lines, with ury_period_lock, ury_master_data_change and ury_purchase_approval_level) shows the approval work is incomplete on version-16.

MGR-04 Medium, confirmed defect. cancel_order does side effects before it checks whether the invoice is already cancelled.
- ury/doctype/ury_order/ury_order.py:2717 cancel_kot and :2725 release_order_reservations run, and only then does :2755-2757 throw "already cancelled".
- The throw rolls back the request, so the risk is limited to non-transactional effects such as notifications, realtime events and print jobs from cancel_kot. A repeat call is therefore noisy rather than corrupting. Tagged code-based risk.
- Also :2770 sets cancel_reason by db_set after cancel(), and the reason is not enforced as mandatory (the `reason` argument is not validated). A cancel with an empty reason is possible and leaves no who/why trail beyond the standard cancel log.
- Cancellation needs only the standard POS Invoice cancel permission (:2691), with no manager approval. The Cancel Delay alert (:2729-2745) is best effort and swallows errors.

MGR-05 Medium, confirmed defect. The Quality Review permission query fails open.
- ury/ury/hooks/checklist.py (permission_checklists) returns a condition only for an Employee row with permit_to_view == 0.
- A user with no Employee record, or permit_to_view = 1, gets no condition, so they see every Quality Review across all branches. The query also ignores branch.
- Fix: default to branch plus owner, and fail closed when there is no Employee.

MGR-06 Medium, capability gap. Audit trail gaps on controls.
- track_changes is unset on staff_discount_policy, ury_wastage, ury_pos_checklist_log, ury_daily_p_and_l, ury_feature_flags and alert_rule. It is set on several operational doctypes such as ury_table and ury_menu.
- Policy edits (discount policy, alert rules, feature flags) have no version history. ury_wastage gives URY Manager read-only access, so approval of wastage is by Production Manager, Stock Manager or URY Admin.
- ury_pos_checklist_log lets URY Cashier and URY Captain create and write. I did not verify whether they can edit past entries.

MGR-07 Medium, code-based risk. getBranch() returns the first Branch row for the user (ury_pos/api.py:93-107, uses branch_array[0]).
- A user assigned to several branches (an area manager) is silently pinned to an arbitrary one, and all getBranch()-guarded endpoints (e.g. cancel_order :2698) then reject the others. Branch isolation therefore depends on one-branch-per-user data discipline.
- Chain roles must use System Manager to cross branches (ury_dashboard.py:10). There is no "Area Manager" scope.

MGR-08 Low, code-based risk. Guest endpoints.
- ury/api/ury_kot_display.py:110 get_site_name has allow_guest=True and returns frappe.local.site. This is low-value info disclosure.
- ury/api/self_ordering.py has 11 guest endpoints (:335 and following). get_ordering_context and assign_device_table rely on a QR token/device credential, and assign_device_table has a shared per-profile staff PIN compared with hmac.compare_digest. I found no rate limit on PIN guesses in the code I read (unverified beyond that).
- chairman_link.py:196 exchange is guest-allowed by design (token, rate limit, role check at :93).

MGR-09 Low, code-based risk. Scheduler job failure handling is uneven.
- ury/chairman_jobs.py:35-55 purge_chairman_audio deletes File rows in a loop with no per-row try/except, so one failure aborts the rest until the next day. chairman_jobs.py:98 build_snapshots is a stub (returns None) and is not scheduled.
- hooks.py:384 food_cost_alerts runs every 5 minutes on a modified >= now-5m window, so a delayed or skipped tick drops invoices from alerting. It does log its errors.
- reservation_scheduler and kot validation have per-item try/except (good). ury_dashboard.py:529 _business_day_bounds uses the URY Report Settings "hours" cutoff (good) but falls back to calendar midnight with no report settings. A branch with late-night trading and no settings splits one business day across two. The check_in/close flows themselves use the shift start (validate_daily_checklists).

MGR-10 Low, capability gap. Chain-level reporting is permission-light.
- Chairman tools are gated by guarded() (role check plus conversation context, ury/api/chairman_tools.py:273-294), which looks sound. I did not find a per-branch exec scope.
- ury/ury/analytics_access.py grants Insights access by role (URY Manager gets all branches' dashboards by DocShare). It notes Branch/Company User Permissions still restrict reads. This depends on User Permissions being set.

## Journeys (status)
- Open shift: POS Opening Entry validated against role-ordered opening checklists (ury/hooks/pos_opening.py:update_daily_checklists). Complete, URY-native. Gate is role-level and passes on FAIL results by design.
- Close shift: validate_daily_checklists (ury/hooks/ury_pos_closing_entry.py:236) requires Order Taker, Cashier and Manager closing checklists since shift start, plus a sub-cashier guard (:223). Complete.
- Discount: partial (MGR-03). Void/cancel: partial, no approval (MGR-04). Refund: not examined, unverified. Stock issue: create_issue_authorization has branch and permission checks (ury/api/ury_issue_authorization.py:55, :137), complete. Wastage: role-based doctype permissions only, no approval step, partial (MGR-06).
- Cross-branch chain view: partial (MGR-01, MGR-07).

## Worst unguarded mutators found by the scan
merge_tables_batch, unmerge_tables, sync_branch_table_occupancy, retry_print_job. Other hits (get_* dashboard, chairman_tools get_cancellations, chairman_call call_turns) are reads or are guarded by wrappers/_guard. create_work_orders_for_kot (ury/api/ury_mto_work_order_service.py:197) takes only a KOT name and creates Work Orders with no branch check (not deeply verified).

# Appendix M — Missing journeys evidence
# Appendix M — Evidence for journeys marked "missing" (lead search, version-16)
"Missing" is a verified capability gap, not an unexamined area. Method: case-insensitive `rg` across non-test URY Python and all five frontends (`pos/`, `frontend/`, `mosaic/`, `serve/`, `self-order/`).

| Journey | Search | Result | Where it must happen today |
|---|---|---|---|
| Refund / return at POS | `is_return\|refund\|credit_note` | The only frontend hit is `frontend/.../CommissionSettingsPage.tsx` (a label). Backend hits are consolidation and reporting only (`class_overrides/pos_invoice_merge_log.py`, `hooks/ury_sales_invoice.py`, commission report). No cashier return flow exists. | ERPNext Desk POS Invoice return; manager-only, outside the shift UI |
| Cash in / out, petty cash | `cash_in\|cash_out\|Cash Movement\|petty` | One backend hit, no UI | Journal Entry in Desk; the drawer won't reconcile at close |
| Delivery lifecycle | `driver\|dispatch\|delivery_status\|rider` (whole word) | Frontend hits are only React `Dispatch` types and an AI-tool comment | None; delivery is just an `order_type` value |
| Central kitchen → branch, in-transit | `in_transit\|inter.?branch\|target_branch` | Two incidental backend hits; `URY Stock Movement` is shadow-only (`api/ury_stock_service.py:6-10`) | ERPNext Stock Entry (Material Transfer) by hand, with no receipt confirmation |
| Incoming QC accept/reject | `Quality Inspection` | 0 hits | ERPNext Quality Inspection on the Purchase Receipt (configuration) |
| Supplier return / debit note | `debit_note\|Purchase Return` | 0 hits | ERPNext Purchase Receipt/Invoice return |
| Purchase receiving | `Purchase Receipt` | 1 backend hit (reference only) | ERPNext Purchase Receipt |
| Recipe substitutions | `substitut` | Only in availability/i18n text; no BOM substitution logic | Manual BOM edit |
| Batch/expiry traceability, receipt → sale | `batch_no\|expiry` | Reservation, wastage and stock-correction code only reads fields; production and POS never assign batches | ERPNext batch settings; no URY FEFO or trace report |

# Appendix D — Deep gap analysis (senior review)
# 13 Deep gap analysis (read-only, branch version-16, 2026-12-23)

Scope: areas not covered by URY_CHAIN_AUDIT_2026-12-23.md or 12_missing_journeys.md, each checked by grepping the report first and then reading the code. Wave-2 probe topics were left out (void, reprint, concurrent edit, mixed/merged payment, shift close to GL, production cancel, BOM UOM, stock correction, wastage, manufacture without a Work Order).
Already covered, so not repeated here: KOT-10 (realtime events sent before commit), MGR-06 (track_changes), ORD-014 (no service worker), service charge and tips (a capability gap at report L622), MENU-09 (guest endpoints), TEST-01 (business-day cutoff).

## New findings

### DEEP-01 (High, confirmed defect) Report APIs have no branch scoping, so any manager can read every branch's sales, P&L and commission
- Roles/journey: branch manager or franchisee opens the reports or dashboard app.
- Evidence: `ury/ury/report_api/utils.py:4-18` `require_manager()` checks roles only, and generic `Manager` is enough. All 27 whitelisted endpoints in `report_api/{sales,financial,commission,customers,employees,items,operations,day_close}.py` take `branch` from the client. None of them calls `user_has_branch_access` (`utils.py:45`), whose docstring says managers "may report across branches".
- Expected: a manager sees only the branches assigned to them through the Branch `user` table, or a Chain/Owner role sees all of them.
- Actual: `get_daily_pnl(date, branch="Branch-B")` (`financial.py:54`) returns Branch B's P&L to Branch A's manager. Commission endpoints show other branches' staff payouts.
- Impact: franchise and competing-manager data leak (revenue, payroll, COGS). In a chain this is a rollout blocker for franchise models.
- Fix: add `require_branch_access(branch)` in utils: allow a role such as URY Owner/Admin or System Manager, or else require `user_has_branch_access`. Call it in every endpoint, and for multi-branch endpoints intersect with the allowed list.

### DEEP-02 (Medium, confirmed defect) Day-close checklist counts every open Work Order on the site, not just the branch's
- Evidence: `ury/ury/report_api/day_close.py:48-54` `frappe.db.count("Work Order", {docstatus:1, status not in [...]})` has no branch, company or date filter.
- Example: Branch A has 0 open WOs and Branch B has 3. Branch A's close-day checklist shows `unposted_production=3, blocking`.
- Impact: false blockers at every branch once one kitchen leaves a WO open. Managers learn to ignore the checklist.
- Fix: filter by the branch's company and its warehouses (`fg_warehouse`/`wip_warehouse` in branch warehouses) and by `planned_start_date` on or before the service date.

### DEEP-03 (High, code-based risk) Realtime events are site-wide broadcasts, kept apart only by the channel name
- Evidence: `doctype/ury_kot/ury_kot.py:176` (`kot_update_{branch}_{production}` with the full KOT JSON: items, table, customer and user), `api/ury_kot_validation.py:186`, `api/ury_print.py:228` (`print_{branch}`), `hooks/ury_pos_invoice.py:478` (`reload_ro`), `:644` (`pos_invoice_updated` with paid_amount), `api/table_occupancy.py:29`, `printing/notifications.py:45,259`. None of them passes `room=`, `user=` or `doctype/docname`, so Frappe sends each one to every connected socket on the site.
- Expected: events go to a branch room, or to doc rooms that are checked against permissions.
- Actual: any logged-in user (a cashier at Branch A, a supplier portal user, a chairman brief session) can subscribe to `kot_update_BranchB_*` and receive live orders. `print_{branch}` is a command channel: any client listening for it auto-prints, and the server only checks `write` permission on the doc.
- Impact: cross-branch and cross-tenant data exposure. Clients that never filter by branch reload on every other branch's activity (`reload_ro`, `pos_invoice_updated`), which multiplies load across N branches.
- Fix: publish with `doctype=..., docname=...` or a custom room joined after a branch check. Add `after_commit=True`. Drop customer and user data from the payloads.

### DEEP-04 (Medium, confirmed defect) "Yesterday" reports use server or DB local dates and ignore the business-day cutoff
- Evidence: `report/sales_insights_yesterday/sales_insights_yesterday.py:14` and `report/employee_stats_details_yesterday/employee_stats_details_yesterday.py:14` use `datetime.today()`, and their SQL uses `CURDATE()`. `report_api/utils.py:81-126` builds its business-day conditions on `curdate()`.
- Example: the server runs UTC and System Settings is Asia/Kolkata. At 02:00 IST on 24 Dec, `CURDATE()` is 23 Dec, so "yesterday" means 22 Dec. Midnight-to-05:00 sales of the 23rd business day are also missing.
- Impact: the morning chairman or WhatsApp briefs and staff stats are off by a day for part of the day.
- Fix: use `frappe.utils.today()`/`nowdate()` (system timezone) passed as a parameter, never `CURDATE()`. Route through `get_business_day_condition` with an explicit date.

### DEEP-05 (Medium, code-based risk) Unfiltered `"Client Script"` fixture, plus fixtures that overwrite customer config on every migrate
- Evidence: `ury/hooks.py:811` lists `"Client Script"` with no filter. `ury/fixtures/client_script.json` now holds 3 scripts. Role (`URY %`, `hooks.py:807-810`), Role Profile and Module Profile "URY Cashier" (`:825-826`) and the "URY Sales Plan" Workflow are synced on each `bench migrate`.
- Actual: (a) running `bench export-fixtures` on any customer or dev site bundles every Client Script on that site into the app, which is a leak and causes cross-customer contamination. (b) A chain that edits the URY Cashier role profile or module profile, or the Sales Plan workflow, loses those edits on the next deploy.
- Fix: filter Client Script by name. Move role, module profile and workflow seeding to an `after_install` or patch that only creates missing records.

### DEEP-06 (Low, code-based risk) f-string SQL in patches and a report
- Evidence: `patches/v3_0/repair_waiter_user_values.py:16,23`, `backfill_pos_invoice_item_entered_by.py:15`, `backfill_invoice_employee_attribution.py:59`, `report/monthly_purchase_trend_and_cost_impact/...py:88`. The interpolated parts are constant fragments and values are passed as `%s`, so no injection path was found. Keep them on a lint allow-list so a future edit does not add user input.

## Journey-matrix additions
| Flow | Status |
|---|---|
| Branch manager reads another branch's report or P&L | Fails: leaks (DEEP-01) |
| Multi-branch close-day checklist accuracy | Fails: false blockers (DEEP-02) |
| KDS or cashier of Branch A isolated from Branch B events | Not isolated (DEEP-03) |
| Morning "yesterday" brief between 00:00 and 05:30 local | Wrong day (DEEP-04) |
| Upgrade or migrate keeps customer role, workflow and client-script edits | Overwritten (DEEP-05) |
| Service charge, tips, coupons, customer credit or on-account, multi-currency | Missing (capability gap; no code) |
| Aggregator commission settlement reconciliation | Missing: only `custom_aggregator_id` is stored, with no payout matching |
| Menu price change while drafts are open | Partial: MENU-02 covers Item Price rewrite; whether open drafts get re-rated on the next save is unverified |
| Item marked unavailable (86'd) synced to open carts and self-order | Unverified (relates to MENU-03/05) |
| Tax-inclusive item tax template plus line-vs-total rounding | Unverified |

## Further runtime probes (ranked)
1. **Report branch scope**: create user M with URY Manager on Branch A only, log in as M and call `ury.ury.report_api.financial.get_daily_pnl?branch=B&date=...` and `report_api.sales.*?branch=B`. Expect a PermissionError; on current code it returns the data.
2. **Realtime leak**: open two browser sessions (a cashier at A, any desk user at B). In B's console run `frappe.realtime.on('kot_update_A_<unit>', console.log)`, then fire a KOT at A. A received payload proves the leak. Repeat for `print_A`.
3. **Day-close false blocker**: submit a WO for Branch B's company or warehouse and leave it open, then call `get_close_day_checklist(branch=A, service_date=today)` and check `unposted_production`.
4. **TZ brief**: set the system TZ to Asia/Kolkata with the DB in UTC, then at 01:00 IST run Sales Insights Yesterday and compare it with the sum of POS Invoices for the business date.
5. **Tax-inclusive rounding**: use an item at 105 with an 18% inclusive template, qty 3, a 10% discount and an add-on. Compare the server grand_total and rounded_total with the React cashier display and the printed bill.
6. **Price change on open draft**: open an order at 100, change the menu price to 120, add another item to the same order and save. Check whether the first line is re-rated (it should not be).
7. **Fixture overwrite**: edit the URY Cashier Role Profile, run `bench migrate` on a disposable bench and check whether the edit survives.

# Appendix R — runtime probes
# 08 Runtime probes (disposable bench uryaudit, site uryaudit.localhost, Frappe/ERPNext v16)

Test file (untracked, only file added): <probe-dir>/ury-wt/ury/ury/tests/test_audit_runtime_probe.py
Command: `cd ~/frappe/benches/uryaudit && bench --site uryaudit.localhost run-tests --module ury.ury.tests.test_audit_runtime_probe`
Raw log: <probe-dir>/probe_run5.log
Final run-tests summary: `Ran 7 tests in 6.705s` / `FAILED (failures=5)` (5 failures = 5 defects demonstrated; 2 probes passed).

Fixtures: _Test Company, Branch "_Audit Probe Branch" (invoice prefix AUDP-, active menu), URY Room, URY Menu (A=100, B=50, C=30, auto Price List/Item Prices), Item Group + Production Unit routing it, 5 URY Tables, POS Profile (KOT series KOT-URY-, discounts enabled, transfer role URY Manager, billing role URY Cashier, cash_discount_account set), submitted POS Opening Entry. Staff user = URY Manager + URY Cashier + System Manager (in Branch users); cashier-only user = URY Cashier.

## P1 dine-in sync_order: PASS
sync_order A x2 on T1 -> POS Invoice AUDP-00022 draft, grand 200, rounded 200, table T1; one URY KOT (New Order, unit _Audit Probe Unit, A x2); T1 occupied=1.

## P2 amend after fire: PASS
sync_order again A x1 on same invoice -> invoice qty 1, grand 100; KOTs: New Order (A 2) + CNCL KOT "Partially cancelled" (quantity 2, cancelled_qty 1). Correct partial cancel for 1 A.

## P3 retry duplicate takeaway: DEFECT-REPRODUCED (ORD-002)
Two identical sync_order calls (table=None, invoice=None, Take Away) -> two distinct invoices (AUDP-00015, AUDP-00016), each with its own KOT; no error. Assert count==1 failed (2 != 1). No idempotency key / client request id.

## P4 table_transfer with unrelated table: DEFECT-REPRODUCED (ORD-003)
Invoice on T4, unrelated order on T3. table_transfer(table=T3, newTable=T5, invoice=inv) accepted, no error. After: invoice moved T4 -> T5; T3 occupied flag cleared to 0 although T3 still holds its own open order; T4 stays occupied=1 (stale), T5 occupied=1. The `table` arg is never checked against invoice.restaurant_table. (Run as a user with transfer rights; it is a missing consistency check, not a permission bypass.)

## P5 split_bill, pay sibling only: DEFECT-REPRODUCED (ORD-004)
Source A+B on T5 (marked printed); split_bill moved B to sibling AUDP-00029; make_invoice paid sibling only (Submitted). Source AUDP-00028 still draft, rounded 100 (unpaid), but T5 occupied=0 (freed). Expected 1. Note: sibling must be invoice_printed=1 before make_invoice (split creates it with 0), otherwise "Printing the invoice is mandatory" - set manually in test.

## P6 payment with change + round_off_journal_entry: DEFECT-REPRODUCED (FIN-02)
Bill A x4 + B + C = 480 on T1; make_invoice Cash 500 -> POS Invoice AUDP-00030: grand 480, rounded 480, paid_amount 500, change_amount 20, Submitted (no account_for_change_amount needed). Real submitted Sales Invoice ACC-SINV-2026-00002 (480) created; hook called with is_pos=1, rounded_total 480, paid_amount 500, change_amount 20, grand 480 and the profile's cash_discount_account: Journal Entry count 99 -> 100, ACC-JV-2026-00001, total_debit 20, remark "Cash discount/round-off adjustment" (Dr Debtors 20, Cr cash-discount account). The hook treats paid_amount (which includes change handed back) minus rounded_total as a cash discount; expected no JE because paid - change == rounded_total. (The Error Log excerpt printed in the log is from earlier fake-doc attempts, not this run.)

## P7 discount by URY Cashier-only: DEFECT-REPRODUCED (MGR-03)
User roles [URY Cashier]; make_invoice additionalDiscount=100, submit_invoice=0 -> accepted: AUDP-00022 draft, additional_discount_percentage 100, discount_amount 200, grand 0. DISCOUNT_ALLOWED_ROLES / make_invoice allowed_roles both include URY Cashier, so no manager gate.

## SKIPPED
None.

# Appendix R2 — runtime probes
# 10 Runtime probes, front-of-house (wave 2)
Bench uryaudit / site uryaudit.localhost (v16). File: ury/ury/tests/test_audit_runtime_probe_foh.py (untracked, reuses wave-1 fixtures).
Final run-tests line: `Ran 7 tests in 10.682s` / `FAILED (failures=2)` (Q2 and Q7 failed = defects; Q1,Q3,Q4,Q5,Q6 passed assertions).

## Q1 item void after fire - PASS
Steps: sync A=2,B=1 on T1 (KOT-URY-00001, grand 250); re-sync A=2 only with invoice/last_invoice set.
Observed: items [(A,2)], grand 200; a cancel KOT is created and B shows cancelled_qty 1. Expected behaviour holds.

## Q2 full order void - DEFECT-REPRODUCED (new; also MGR-04 unverifiable at runtime)
Steps: draft dine-in invoice AUDP-00002 (A=2, never billed), cancel_order(inv, "customer left").
Observed: raises `PartialPaymentValidationError('Partial Payment in POS Transactions are not allowed.')`. Invoice stays docstatus 0, cancel_reason None. cancel_kot and the table release had already run (CNCL-KOT-URY-00002 created, T2 occupied=0). In a real request the exception rolls these back, so an unpaid order cannot be voided at all on v16. The cancel flow submits the draft first (`pos_invoice.submit()` with ury_cancel_order flag), and v16 rejects the unpaid submit.
Empty reason: cancel_order(inv, "") fails the same way, so MGR-04 is not reachable at runtime. Code reading: `reason` is never validated, only used in an f-string and db_set. A paid invoice was not tried.
Finding: new defect "cancel_order fails on unpaid draft in v16", plus MGR-04 (no reason check, by code only).

## Q3 reprint - PASS for "no new KOT" (KOT-8 confirmed by build output)
Steps: reprint_kot(inv) with print_kot, the enabled check and the printer rows mocked (no printers are configured on the bench).
Observed: result "Success". Jobs built: unit ticket with [A 2, B 1] and a full-ticket job with [A 2, B 1], both the whole invoice (every item with qty>0). URY KOT count before/after: 1/1. A reprint prints the entire current invoice and never a single KOT, so item amendments and cancelled quantities are not shown. KOT-8 confirmed.

## Q4 concurrent edit - PASS (ORD-005 not reproduced)
Steps: sync with last_modified_time=stale (accepted, qty 1 to 2), then a second sync with the same stale time and qty 5.
Observed: second returns {'status': 'Failure'}, final qty stays 2. Caveat: the check only runs when both last_invoice and last_modified_time are sent; otherwise the fallback only blocks non-billing users. The probe user holds a billing role.

## Q5 mixed / partial payment - PASS (mixed); partial rejected
Mixed: AUDP-00006 total 300, paid Cash 100 + Card 200. Result Submitted, paid 300, outstanding 0, status Paid.
Partial: Cash 100 only on 300. make_invoice raises `Error while settling order: Partial Payment in POS Transactions are not allowed.` The invoice stays Draft with the 100 cash row saved (paid_amount 100); the table stays occupied. Rejected by ERPNext, not by URY.

## Q6 merged bills - PASS (FIN-04 not reproduced)
merge_bills(A=200 on T4, B=100 on T5) succeeded. Paid Cash 100 + Card 200 via the primary: primary payments Cash 100 + Card 100 = 200 (grand 200), secondary Card 100 = 100 (grand 100). Both docstatus 1, outstanding 0, sums equal totals.

## Q7 closing, consolidation, GL - DEFECT-REPRODUCED (FIN-01, FIN-02/03)
Steps: three paid invoices (100; 480 paid with 500 so change 20; 150), then closing entry via make_closing_entry_from_opening. The merge job was run synchronously by patching the merge-log enqueue_job. POS-CLO-2026-00001 submitted; merge log consolidated into ACC-SINV-2026-00001.
Observed:
- is_consolidated = 0 (FIN-01 confirmed; is_pos=1).
- grand 730 = sum of POS grand totals, so totals match. paid 750, change 20, outstanding 20.
- Round-off hook posted ACC-JV-2026-00001, debit 20: customer change handed back is booked as a cash-discount adjustment (FIN-02/03 confirmed). Its linked field is cash_discount_journal_entry.
- GL (SI voucher only): Cash Dr 730, Debtors Cr 730, Sales Cr 730, Debtors Dr 730. Debit 1460 = Credit 1460, balanced.
- SI outstanding 20 is left even though the JE was posted.

# Appendix R3 — runtime probes
# 11 Runtime probes: back-office ledger flows (bench uryaudit, site uryaudit.localhost, v16)

Test file (untracked): ury/ury/tests/test_audit_runtime_probe_backoffice.py
Command: `bench --site uryaudit.localhost run-tests --module ury.ury.tests.test_audit_runtime_probe_backoffice`
Note: _Test Company has perpetual inventory off, so GL Entry rows are 0 for every voucher (GL reversal cannot be observed on this setup; SLE and Bin are the evidence).

## R1 PROD-01 Bulk Production cancel -> DEFECT-REPRODUCED
Steps: opening 2000 Kg RAW; BOM 2 Kg RAW -> 1 FG; Bulk Production qty 5 submitted; then cancelled.
Observed: after submit Bin RAW 2000 -> 1990, FG 0 -> 5; SE MAT-STE-2026-00011 created, SLE -10 / +5. After BP cancel: BP docstatus 2, SE docstatus 2 (set by raw `db.set_value`), but both SLE rows still is_cancelled=0, Bin stays RAW 1990 / FG 5, GL 0 rows. Stock not reversed; SE shows cancelled while the ledger still holds the movement.
Finding: PROD-01 confirmed (`BulkProduction.cancel_stock_entry` flips docstatus without calling `Stock Entry.cancel()`).

## R2 PROD-02 UOM conversion -> DEFECT-REPRODUCED
Steps: item stock UOM Kg (Gram cf 0.001); BOM row 500 Gram (stock_qty 0.5); Bulk Production qty 1.
Observed: SE row qty 500, uom Kg, transfer_qty 500; Bin 2000 -> 1500. Consumed 500 Kg vs expected 0.5 Kg (1000x over-consumption).
Finding: PROD-02 confirmed (uses BOM Item.qty, ignores uom/stock_qty).

## R3 PROC-03 / PROC-01 fractional Stock Correction -> PASS
Steps: stock 20 Kg, correct to 19.25 Kg (-0.75).
Observed: Material Issue qty 0.75, basic_rate 100, basic_amount 75.0 (= 0.75*100), SLE -0.75 / value -75, Bin 20 -> 19.25. The code computes `int(qty_difference)` (=0) but ERPNext recalculates the amount, so the valued entry is correct here. Latent risk only.

## R3b retry recursion -> DEFECT-REPRODUCED
Steps: patched `get_stock_balance_for` in the module to raise a non-lock ValidationError each call; capped at 6 calls by a BaseException so the run cannot hang.
Observed: `create_stock_entries` was re-invoked recursively up to the cap (6 calls, would continue) after a single non-lock failure. `if "lock" or "Lock" in str(e)` is always true. (Also seen in the first attempt: `UnboundLocalError: item` in the except handler when failure happens before the loop.)
Finding: PROC-01 retry recursion confirmed.

## R4 PROC-02 Stock Correction cancel
Normal cancel -> PASS: SC docstatus 2, SE docstatus 2, SLE both is_cancelled=1, Bin 19.25 -> 20.
Cancel where SE cancel would fail -> DEFECT-REPRODUCED (different shape than expected): correction +5 receipt, then Material Issue of all 15, then SC cancel. The negative-stock block did not fire. SC and SE both docstatus 2, but the ledger has net -5 (SLE sum -5) while Bin.actual_qty reads 0.0 (Bin/ledger drift, and the receipt was reversed below zero with allow_negative_stock=0). I could not build the "SE cancel raises, SC still cancelled" case because the cancel went through; the swallow-exception path (`cancel_stock_entry` only logs errors) remains unexercised.
Finding: PROC-02 not reproduced as a swallowed failure; new observation: cancel bypasses negative stock check, Bin out of sync.

## R5 TEST-02 wastage capture/approve on real DB -> DEFECT-REPRODUCED
Steps: Issue Authorization (status Authorized, authorized_qty 10) inserted directly; `capture_wastage(...)` as Administrator.
Observed: `OperationalError (1054, "Unknown column 'wasted_qty' in 'SELECT'")` from `held_quantity`/`_sum_authorized`. Capture and approve both blocked.
Finding: TEST-02 / 2a confirmed.

## R6 PROD-04 Manufacture without Work Order -> DEFECT-REPRODUCED
Steps: URY Item Production Configuration PRE_PRODUCED / IN_HOUSE for item; Manufacture Stock Entry (no work_order, no bypass flag) inserted and submitted.
Observed: submitted successfully (MAT-STE-2026-00014, docstatus 1). `validate_manufacture_requires_work_order` has an unconditional early `return` ("disable block on manual creation"), so the enforcement is dead code.
Finding: PROD-04 confirmed.

## Final run-tests summary line
`Ran 7 tests in 3.271s` / `FAILED (failures=5)` (R1, R2, R3b, R5, R6 fail by design; R3 and R4 pass).

# Appendix R4 — runtime probes
# 14 Runtime probes, wave 3 (deep)

Bench `uryaudit` / site uryaudit.localhost. File: ury/ury/tests/test_audit_runtime_probe_deep.py (reuses wave-1 fixtures).
Final line: `Ran 5 tests in 7.821s` / `FAILED (failures=4)` (4 defects reproduced, 1 PASS).

## D1 DEEP-01 cross-branch report_api read - DEFECT-REPRODUCED
Steps: user MGR_A with only role "URY Manager", Branch.user row on Branch A only (`_Audit Probe Branch`). Seeded a 200.00 submitted POS Invoice re-homed to Branch B (`_Audit Probe Branch B`). As MGR_A called endpoints with branch=B.
Observed (no PermissionError, branch B data returned):
- sales.get_today_sales: total_invoices 1, item_total 200.0, grand_total 200.0
- sales.get_daywise_sales: rows with 200.0, summary populated
- sales.get_daywise_invoices: invoice AUDP-00019 detail (200.0)
- financial.get_daily_pnl: `{"exists": false}` (no P&L doc seeded; call was not rejected, so only require_manager() gates it, no branch check)
Cause: report_api uses require_manager() (role only); no user_has_branch_access check. Finding: DEEP-01 confirmed.

## D2 DEEP-02 unposted_production company-wide - DEFECT-REPRODUCED
Steps: inserted submitted Work Order (status Not Started, no branch relation) via db_insert; called day_close.get_close_day_checklist(Branch A, today).
Observed: unposted_production count 1, blocking True, with scope_note "company-wide -- Work Order has no branch field". Expected 0. Branch A close is blocked by another branch's/company's WO. DEEP-02 confirmed (disclosed by scope_note but still blocking).

## D3 Q2 follow-up cancel_order on unpaid draft - DEFECT-REPRODUCED (config workaround exists)
Matrix (dine-in draft, fired KOT):
| printed | POS Profile allow_partial_payment | result |
|---|---|---|
| 0 | 0 | PartialPaymentValidationError, docstatus stays 0, table freed (occupied 0) |
| 0 | 1 | OK, docstatus 2 |
| 1 | 0 | PartialPaymentValidationError, docstatus 0 |
| 1 | 1 | OK, docstatus 2 |
Printing does not matter; only allow_partial_payment. With default config cancel_order cannot cancel an unpaid draft (submit-then-cancel path hits validate_full_payment). Side effect of failure in the same call before the throw: release_merge_cluster_tables and cancel_kot already ran in-request (in a real request the throw rolls back, in this test harness the table showed occupied 0). Workaround: allow_partial_payment=1 on the profile, which also permits real partial-payment submits in billing (trade-off). Finding ID: Q2 (follow-up).

## D4 mid-shift price change - DEFECT-REPRODUCED
Steps: draft with _AUDIT-A x1 @100 fired (KOT New Order). Changed Item Price in the menu's Price List to 120. sync_order adding _AUDIT-B.
Observed rows: A qty1 rate 120 (price_list_rate 120), B 50; grand 170. The fired item was silently re-rated 100 -> 120; no KOT/price-change record. Cause: price_items_for_invoice rebuilds all rows from current Item Price on every sync (invoice.items = []). Expected: existing lines keep the price at which they were ordered. (URY Menu save path not separately probed.) Finding ID: D4 (new, suggest PRC-01).

## D5 tax-inclusive 5% + 10% discount - PASS (no paisa mismatch)
Setup: template 5% On Net Total, included_in_print_rate=1 on Branch default tax template; item 105 x3.
Observed before discount: net_total 300.0, total_taxes 15.0, grand 315.0.
After make_invoice additionalDiscount=10 (apply_discount_on = Grand Total): discount_amount 31.5, net_total 270.0, total_taxes 13.5, grand_total 283.5, rounded_total 284.0, rounding_adjustment 0.5.
Hand calc: 315 x 10% = 31.5 -> 283.5. ERPNext applies the percentage on Grand Total (incl. tax) and scales net/tax proportionally (270 / 13.5, sum 283.5). Rounds .5 up to 284. All match, no mismatch. (Net-total basis would give 270 + 13.5 same net; here equal.)

# Appendix R5 — runtime probes
# 15 Runtime ERPNext-path journeys (wave 4a)

Probe: `ury/ury/tests/test_audit_runtime_probe_erp_paths.py` (bench uryaudit, site uryaudit.localhost, disposable). Log: <probe-dir>/e_run5.log.
Final run-tests line: `Ran 8 tests in 15.157s` / `OK` (tests print observations; they pass when the path runs, they do not enforce correctness).

## E1 Refund - status: PARTIAL (works in ERPNext, return never reaches GL via consolidation; post-close refund blocked)
- Actor/trigger: back-office user, ERPNext `make_return_doc("POS Invoice", inv)`; no URY UI.
- Steps: sync_order (T1, A x2 + B x1 = 250) -> make_invoice cash 250 (Paid, KOT-URY New Order, T1 occupied 0) -> return doc inserted+submitted (ACC-PSINV-..., is_return=1, grand -250, status Return, restaurant_table/order_type copied).
- URY hooks: no error on insert/submit. Original becomes `Credit Note Issued`. NO cancel/reversal KOT (KOTs unchanged: only the original New Order KOT), table stays free (0), no URY Stock Reservation rows referenced. Return carries table + Dine In but no KOT.
- Closing (POS Closing Entry, mock-sync merge): invoices listed = original 250 + return -250; two Merge Logs created (sale and return separately). Sale log -> consolidated SI (grand 250, `is_consolidated` 0, GL Cash Dr 250 / Debtors / Sales Cr 250). Return log: docstatus 1 but `consolidated_invoice` and `consolidated_credit_note` both empty; return POS Invoice status `Return`, `consolidated_invoice` ''. No consolidated credit-note SI exists.
- GL net: SI posts +250 cash/sales; refund of 250 is never posted (net revenue/cash overstated by 250 vs. real net 0). Source of truth diverges (POS Invoice shows refund, GL does not).
- E1b after close (return against consolidated SI): make_return_doc builds the return (-100, is_pos, update_stock) but insert fails `StockOverReturnError: Row # 1: Cannot return more than 0.0 for Item _AUDIT-A` (the POS return already consumed returnable qty). So a refund after shift close is blocked in this setup (double-refund guard), meaning the only route is the not-consolidated POS return above.
- Note: observed ERPNext-version behavior; closing recon not asserted.

## E2 Cash movement - status: BROKEN (not reflected)
- Steps: paid cash 100, JE (Cash Entry) Dr Loyalty(expense) 40 / Cr `Cash - _TC` 40, submitted.
- POS Closing recon (mode, opening, expected, closing): before JE `('Cash', 0, 100, 0)`; after JE `('Cash', 0, 100, 0)`. Expected cash ignores the cash-out; cashier would count 60 and show a 40 variance. URY has no hook on Journal Entry for shift cash.

## E3 Delivery - status: PARTIAL
- sync_order order_type="Delivery", no table: POS Invoice created Draft, one KOT (New Order), no error. Pay: Paid (docstatus 1), KOT unchanged.
- Fields: order_type Delivery, customer, mobile_number None, customer_address None, shipping_address_name None, restaurant_table None. Delivery-like fields on POS Invoice: only `update_billed_amount_in_delivery_note`. No driver/rider/dispatch/status fields; no state beyond submit/Paid. set_warehouse/profile warehouse used for stock.

## E4 Central kitchen -> branch - status: COMPLETE-VIA-ERPNEXT, URY unaware
- Stock Entry Material Transfer CK -> branch: SLE -8/+8, Bins updated both sides, GL empty (same-company, valuation-neutral).
- `add_to_transit` exists in v16: leg1 CK -> Goods In Transit, leg2 (make_stock_in_entry) transit -> branch; Bins correct.
- URY Stock Movement delta 0, URY Stock Reservation delta 0 for both. URY availability reads Bin so branch availability follows, but no URY audit/movement record and no in-transit visibility.

## E5 Incoming QC - status: COMPLETE-VIA-ERPNEXT
- PR with inspection_required item: submit without QI -> blocked `QualityInspectionRequiredError`. With submitted Accepted QI: PR submitted, qty 7 to accepted warehouse, 3 to rejected warehouse (SLE +7/+3), Bin accepted 7 (cumulative 10 across runs), Bin rejected 3; GL Stock In Hand Dr 70 / SBNB Cr 70 (accepted+rejected at valuation is posted only for accepted 7 x10; rejected is non-valued per ERPNext). No URY hook involvement, no URY reservations. (Rejected warehouse must differ from accepted: same warehouse raises validation.)

## E6 Supplier return - status: COMPLETE-VIA-ERPNEXT
- PR 5 @12; return of 1: Bin 5 -> 4, SLE -1, GL SBNB Dr 12 / Stock In Hand Cr 12. No URY involvement.

## E7 Substitution/BOM edit - status: PARTIAL (relies on new BOM; cache edge)
- Cache enabled in test via `ury_recipe_cache_in_test`. BOM1 vector [ING x2] cached. Raw DB edit of submitted BOM item (bypassing doc events, as Replace BOM does without log) leaves the cached vector stale (still ING) - the documented limitation; the supported route (Replace BOM log) clears all via on_bom_update_log_change.
- Supported route: new BOM2 with ING-B submitted -> vector [ING-B], usable; deactivating BOM1 (on_update_after_submit) -> vector unusable (cache cleared). But `Item.default_bom` / is_default is not switched: URY keeps reading the BOM the item points to, so a new BOM is not picked up until an operator switches default_bom. No substitution logic.

## E8 Batch/expiry - status: PARTIAL (works, URY not batch-aware)
- Batched item (expiry 30 d) received: batch _AUDB-xxxx, expiry set, Bin 10. POS sale of 1 via URY sync_order/make_invoice: POS Invoice item got batch_no auto-assigned (ERPNext `serial_and_batch_bundle` auto-pick, FIFO/FEFO per ERPNext settings), use_serial_batch_fields 0. Closing consolidated SI SLE -1; batch qty decremented 10 -> 9. URY does not itself assign batches (ERPNext did), no error. Production/work-order consumption path not exercised separately.

## Caveats
- Warehouses are discovered by first-found; probe uses the POS Profile warehouse and dedicated CK/QC-reject warehouses. Cumulative Bin values grow across re-runs (disposable site).

# Appendix R6 — runtime probes
# 16 Runtime probes wave 4b: concurrency, guest self-order, realtime, print failure

Bench `uryaudit` only (site uryaudit.localhost, web 8470, socketio 9470). Read-only audit; fixtures were committed via scripts in `<probe-dir>/cprobe/` (setup.py, c1*.py, c2.py, c3.py, c4.py, lib.py). Real HTTP sessions (login + CSRF), Python threads released by a barrier. Users: audit_staff / audit_cashier_only (Branch A, URY Cashier+Captain), audit_b1 (Branch B). Test data was purged afterwards; dead-printer row removed.

Environment caveats: a concurrent test run resets Branch A user rows and POS Profile (so terminals A1/A2 = existing fixture users). The bench has no `cups` Python module and no `URY Print Job` table (doctype not migrated), and the `print` queue name is rejected by `frappe.enqueue` here.

## C1 Concurrent terminals

| Probe | Observed | Result | Finding |
|---|---|---|---|
| C1a two terminals, first order on same EMPTY table at once (sync_order, 2 sessions) | Both 200. Two draft invoices AUDP-00008 and AUDP-00009 on `_Audit T1`, two New Order KOTs (order_no 4, 5), different waiters. No table lock or unique open-invoice-per-table check. | DEFECT-REPRODUCED | ORD-RACE-01 (duplicate open invoice per table) |
| C1e same terminal double-tap identical payload, new table order | Two invoices AUDP-00036/37 on `_Audit T5`, 2 KOTs (kitchen cooks twice). | DEFECT-REPRODUCED | ORD-RACE-01 |
| C1b both terminals add to SAME existing invoice at once | One 200; the other 417 TimestampMismatchError ("modified after you have opened it"). Final: single invoice, items from the winner only (A1, C2 = 160), KOTs: New Order + Order Modified. No duplicate, but loser gets an opaque error and must reload. | PASS (optimistic lock, UX note) | none |
| C1c double-tap make_invoice, same session, same invoice (JSON body) | One 200 Submitted, one 417 TimestampMismatch. Final: 1 submitted invoice, paid 200, one Cash payment row. | PASS | none |
| C1c2 pay from two different cashier sessions | Same: one Submitted, one TimestampMismatch. Single payment. | PASS | none |
| C1c3 make_invoice with a wrong table/invoice combination | 500 `TypeError: int * NoneType` in set_paid_amount (new empty doc path) instead of a clean validation error. | DEFECT-REPRODUCED (minor) | PAY-ERR-01 (unhandled 500) |
| C1d four simultaneous takeaway orders from 2 sessions | order numbers 9,10,11,12 unique; 4 KOTs with matching order_no. | PASS | none |

## C2 Guest self-order over HTTP (no cookie)

QR token minted by staff via `generate_qr_token`; profile `_Audit Self Order Profile`.

| Call | Observed | Result |
|---|---|---|
| guest `generate_qr_token` | 403 not whitelisted | PASS |
| `get_ordering_context(token)` | 200, session token, branch, company, table, capabilities | PASS |
| `get_customer_menu` | 200, items with server rates (A 100, B 50, C 30) | PASS |
| `get_customer_product _AUDIT-A` | 200, lists add-on `_AUDIT-C` at 30.0; off-menu item 404 | PASS |
| guest `get_item_availability` (POST and GET) | 403 "not whitelisted" (allow_guest=False) | DEFECT-REPRODUCED, MENU-03 (guest UI cannot call availability) |
| bad session token | 403 | PASS |
| `add_customer_items` with client `rate=1`, `price_list_rate=1`, `discount_percentage=100` | Ignored. Invoice row rate 100.0, discount 0, total 200. | PASS (prices server-side) |
| same call with `addons:[_AUDIT-C]` / `add_ons` | 200, add-on silently dropped: invoice and KOT hold only `_AUDIT-A x2`; total excludes add-on although `get_customer_product` advertised it | DEFECT-REPRODUCED, MENU-04 |
| duplicate submit (identical payload sent twice sequentially) | No idempotency: separate rows `B x1`, `B x1`; two "Order Modified" KOTs (kitchen makes 2) | DEFECT-REPRODUCED, SELF-IDEM-01 |
| concurrent double tap on a pickup session | One 200, one TimestampMismatch on URY Ordering Session; one invoice, one line | PASS (incidental) |
| negative qty / off-menu item | 417 clean errors | PASS |
| qty 0.001 | 200; line stored with qty 0.0, amount 0 (zero line, free item row in order) | DEFECT-REPRODUCED (minor), SELF-QTY-01 (no minimum quantity) |

## C3 Realtime leakage (DEEP-03)

python-socketio client (polling transport; env already had python-socketio 5.17) connected to `/uryaudit.localhost` with Branch-B user audit_b1's `sid` cookie. Branch A user then ran sync_order (new, modify), takeaway, and make_invoice.

Received by B1 (7 events): `kot_update__Audit Probe Branch__Audit Probe Unit` (x3), `ury_table_occupancy_updated` (x3), `reload_ro`. KOT payload carries the full document: branch, customer_name, customer_group, invoice, order_no, kot_items (item, qty, comments), restaurant_table, owner/user, pos_profile, production, time. Table events carry branch/room/occupied. Cause: `publish_realtime` called with no `user`/`room`, so it goes to the site-wide room; channel names embed branch but are not access-checked.

Result: DEFECT-REPRODUCED. Finding DEEP-03.

## C4 Print failure (KOT-5 / KOT-6)

Dead `Network Printer Settings` (127.0.0.1:6319) attached to the production unit KOT printer rows; KOT fired by sync_order.

| Probe | Observed | Result | Finding |
|---|---|---|---|
| KOT print to dead printer | sync_order 200, KOT submitted. `frappe.enqueue(queue=print...)` raised "Queue should be one of ..." so `_enqueue_or_run` logged an Error Log and printed inline (in the request). Inline path: `import cups` fails, `submit_and_monitor_print_job` returns `{"status":"Failure"}` which `print_kot_on_printer` ignores. No URY Print Job row (table absent on this bench, and the failure precedes `register_print_job`), no failure alert reached the user, only a logger line. | DEFECT-REPRODUCED for silent failure; URY Print Job status/error NOT observable | KOT-5 |
| `retry_print_job` as unrelated Branch B user on a forged Branch A job file | 200; the call proceeds past lookup and file resolution to `print_file` on the chosen printer (only stopped by missing cups: "Failed to import cups library"). No branch/ownership/role check in `printing/api.py`; `target_printer` accepts any printer. Guest gets 403; nonexistent id gives 404. | DEFECT-REPRODUCED (authz absent) | KOT-6 |
| B1 REST list of URY Print Job | 200 `{"data":[]}` (table empty/absent, so inconclusive) | SKIPPED (no table) | none |

Not tested: real CUPS failure states (needs pycups + migrated URY Print Job table; both missing on this bench).

# Appendix R7 — runtime probes
# 17 Runtime probes: fixture overwrite on migrate (M1) and timezone (M2)
Bench uryaudit / site uryaudit.localhost only. Scripts: <probe-dir>/mprobe/{m1_pre,m1_snap,m2}.py. Bench started with fbench (redis queue needed), stopped afterwards.

## M1 DEEP-05 fixture overwrite on migrate: DEFECT-REPRODUCED
Fixtures in ury/hooks.py ~L805-830: Role (or_filters like "URY %" + Self Ordering Manager), "Client Script" (L811, unfiltered), Workflow "URY Sales Plan", Role Profile "URY Cashier", Module Profile "URY Cashier".
Customizations committed, then `bench migrate` (rc=0):
| Customization | After migrate |
|---|---|
| Role URY Cashier desk_access 1->0, two_factor_auth 0->1 | REVERTED (1 / 0) |
| Role Profile URY Cashier + role "Accounts User" | REVERTED (removed) |
| Module Profile URY Cashier + extra blocked module | REVERTED (extra row removed) |
| Workflow URY Sales Plan transition 1 allowed URY Manager->System Manager | REVERTED (URY Manager) |
| Site-local Client Script "ZZ Local Script" | KEPT (migrate only upserts fixture rows, does not delete) |
So every customer edit to fixture-managed records is silently lost on each migrate.
Export (not run, per instructions): the entry `"Client Script"` at hooks.py L811 is a bare doctype with no filter, so `export-fixtures` WOULD capture the site-local Client Script (and any customer script) into fixtures/client_script.json, shipping it to every site. Likewise Role filter captures any customer role named "URY ...".
Side finding: saving the fixture Workflow "URY Sales Plan" in the normal way fails with LinkValidationError (its Workflow States and most Workflow Action Masters are not fixtures; only "Return to Draft" is, L824). Had to set flags.ignore_links. A customer editing this workflow in desk hits the same error. Also a first save attempt with the queue down left stale document locks (env artefact, not a finding).

## M2 DEEP-04 timezone: DEFECT-REPRODUCED
Setup: System Settings time_zone=Asia/Kolkata; OS and MariaDB are UTC (@@system_time_zone UTC). freezegun not installed; clock faked via `SET SESSION timestamp` (controls CURDATE() in the SQL) plus patching module `datetime.today()` to the UTC instant. Seeded POS Invoice rows (Paid, docstatus 1, no URY Report Settings so hours=0) dated 2026-12-21 (100), 12-22 (200), 12-23 (300), posting_time 10:00. frappe nowdate() correctly says IST date 2026-12-23.
Both reports use `datetime.today()` and `CURDATE()` (server tz, UTC), never the Frappe system timezone. Day returned by sales_insights_yesterday (employee_stats_details_yesterday uses identical logic and returned the same day):
| IST instant on 2026-12-23 | UTC | Report day (revenue) | IST calendar yesterday |
|---|---|---|---|
| 00:30 | 12-22 19:00 | 12-21 (100) | 12-22 |
| 01:00 | 12-22 19:30 | 12-21 (100) | 12-22 |
| 04:00 | 12-22 22:30 | 12-21 (100) | 12-22 |
| 05:29 | 12-22 23:59 | 12-21 (100) | 12-22 |
| 05:31 | 12-23 00:01 | 12-22 (200) | 12-22 |
| 06:00 / 12:00 | | 12-22 (200) | 12-22 |
Result: the report's day rolls over at 05:30 IST (00:00 UTC), not at midnight IST nor at the 5am business-day cutoff. From 00:00 to 05:30 IST it is one day behind calendar. At 01:00 IST, a 5am-cutoff business day view (current business day 12-22, so "yesterday" 12-21) matches by coincidence only; between 05:00 and 05:30 IST it is wrong (business day already 12-23, yesterday should be 12-22, report still shows 12-21). The cutoff is not read from tz or any 5am constant; only URY Report Settings.hours shifts the window, anchored to the same UTC-derived date. Any site whose server tz differs from its business tz is affected; Python (OS tz) and SQL (DB tz) can also disagree.
Finding ID: DEEP-04 (reproduced), DEEP-05 (reproduced).

# Appendix R8 — runtime probes
# 19 Runtime probe X1: shift close under concurrency, full cycle to GL

Bench `uryaudit` only (site uryaudit.localhost, web 127.0.0.1:8480). Scripts and logs: `<probe-dir>/cprobe2/` (x1_setup.py, x1_run.py, x1_close2.py, x1_close3.py, x1_post.py, x1_rec.py, reset.py). Real HTTP sessions (login + CSRF) for audit_a1 (cashier, opened the shift) and audit_a2 (captain); python only for fixtures and read-back. Site had been emptied, so `run-tests` for test_audit_runtime_probe was run once to re-bootstrap `_Test Company`, then `setup.py` (Branch, profile, users) and `x1_setup.py`.

## Fixtures (committed)
Branch `_Audit Probe Branch`; POS Profile `_Audit Probe POS Profile` with Cash + Card (Card MoP mapped to `HDFC - _TC`); Customer `_Audit Probe Customer`; items _AUDIT-A=100, B=50, C=30; tables T1..T5; opening entry POS-OPE-2026-00003 by A1 (Cash 1000, Card 0), started 09:23:24. POS Settings invoice_type = POS Invoice. URY Cashier given POS Closing/Opening Entry and POS Invoice perms (no delete). KOT reprint enabled on the profile; no URY Printer Settings rows exist.

## Closing call the React app makes (read from `pos/src`)
`POSClosingDialog.tsx` + `lib/pos-closing-api.ts`: (1) GET `erpnext...pos_closing_entry.get_invoices(start,end,profile,user)` to render expected amounts; (2) `db.createDoc('POS Closing Entry', {profile, opening entry, user, period_start/end, payment_reconciliation, totals})` (no `pos_invoices`; the URY `validate` hook `populate_pos_transactions` fills them, by `owner == user`); (3) `db.updateDoc(name,{docstatus:1})`. I replayed exactly this over HTTP (POST /api/resource, PUT docstatus=1). Reuse of the same draft on retry is by design in the dialog (`pendingCloseDoc`, cleared only when the dialog is dismissed).

## Steps and observations
1. Pre-close invoices (all via sync_order / make_invoice over HTTP, JSON bodies like the React client, `table:null` for takeaway):

| Label | Invoice | Created by | Paid by | Grand | Payment | Result |
|---|---|---|---|---|---|---|
| I1 takeaway exact cash | AUDP-00024 | A1 | A1 | 200 | Cash 200 | Submitted |
| I2 dine-in T1 with change | AUDP-00025 | A2 | A1 | 200 | Cash 250 (change 50) | Submitted, status Paid |
| I3 dine-in T2 Cash+Card | AUDP-00026 | A2 | A1 | 230 | Cash 100 + Card 130 | Submitted |
| I4 void attempt (takeaway B) | AUDP-00027 | A1 | n/a | 50 | `cancel_order` | 417 PartialPaymentValidationError, stays Draft (DEEP-VOID) |
| I5 dine-in T3: fire A x2 + B, void B, add C, reprint | AUDP-00028 | A2 | A1 | 230 | Card 230 | Submitted; KOTs KOT-URY-00028 (New Order A2,B1), CNCL-KOT-URY-00003 (Partially cancelled B 1 of 1), KOT-URY-00029 (Order Modified C1); `reprint_kot` returned "Failure: No KOT reprint printers configured" (no printer rows, no new KOT) |
| I6 takeaway, 12.5% discount | AUDP-00029 | A1 | A1 | 87.5 (rounded 88, adj +0.5) | Cash 88 | Submitted |
| I7 takeaway | AUDP-00030 | A1 | A1 | 150 | Cash 150 | Submitted |
| I8..I11 takeaway C | AUDP-00031..34 | A1 | A1 | 30 each | Card 30 | Submitted |
| open dine-in draft T4 (never paid) | AUDP-00035 | A2 | n/a | 100 | none | Draft |

Pre-close: 10 submitted, 1 draft void-failed, 1 open draft.

2. Close with concurrency. get_invoices at dialog time for A1: 7 invoices, grand 557.5, payments Cash 438 / Card 120. POST created POS-CLO-2026-00001 (draft) with 7 `pos_invoices` rows; expected Cash 1438, Card 120. During the draft-to-submit gap two threads paid new takeaway invoices (A2 "captain": AUDP-00036/38/40, A1: AUDP-00037/39/41, all 200 Submitted). PUT docstatus=1 then returned 417 "Invoices AUDP-00037 of this POS session are not in this POS Closing Entry. Create the POS Closing Entry again" (ERPNext v16 `validate_session_invoices_are_included`). Close blocked, nothing orphaned by the close itself.
3. Retry of the same stale draft (what the React dialog does) failed again; a third attempt after one more sale (AUDP-00042) named AUDP-00042 as missing. A1 could not delete the stale draft (403, my fixture perms; Administrator removed drafts). On a busy floor the close can keep losing the race until the draft is discarded and recreated.
4. Recreated in a quiet window: get_invoices returned 12 invoices (grand 707.5; Cash 588, Card 120). First submit attempt (12 rows >= 10 triggers the enqueue path) failed with "Scheduler is inactive. Cannot enqueue job." because this bench's scheduler was off; enabled with `bench --site uryaudit.localhost enable-scheduler`, re-created POS-CLO-2026-00001 and submitted: 200, status Submitted within 2 s (worker ran the merge job).
5. After close: `sync_order` by A1 -> 417 "POS is closed. Please open a POS entry before taking orders."; `make_invoice` on the open draft AUDP-00035 -> 417 "No open POS Opening Entry found". Both PASS (nothing can be paid into a closed shift).

## Reconciliation (worked numbers)
Submitted POS invoices in the shift: 18 (20 rows total incl. 2 drafts). Included in the closing: 12 (all owned by A1) = grand 707.5. NOT in the closing and never consolidated: 6 (grand 750.0): AUDP-00025 (200), 00026 (230), 00028 (230) created by captain A2 and paid by cashier A1; AUDP-00036/38/40 (30 each) created and paid by A2.

| Check | Expected | Observed | Verdict |
|---|---|---|---|
| Consolidated SI total vs sum of included POS invoices | 707.5 | ACC-SINV-2026-00002 grand 707.5, rounded 708.0, rounding adj 0.5, 12 items, qty 15 | PASS |
| Merge logs | 1 (one customer) | 1 (gklv4r850e, submitted, linked to POS-CLO-2026-00001) | PASS |
| Payments per mode vs closing expected | Cash 1000+588, Card 120 | SI payments Cash 588 / Card 120 (total 708); closing recon Cash 1588 / Card 120, difference 0 | PASS |
| GL debit = credit for the SI | equal | Dr 1416.00 = Cr 1416.00 (Sales 707.5 Cr; Round Off 0.5 Cr; Cash 588 Dr; HDFC 120 Dr; Debtors 708 Dr / 708 Cr) ; Debtors nets to 0 | PASS |
| Round-off posting | one | In the SI GL (0.5 Cr to Round Off); no separate JE (the only JE ACC-JV-2026-00001 is the old 20.00 write-off from earlier tests). FIN-03 double-post cannot trigger while `is_consolidated`=0 | NOTE |
| `is_consolidated` on consolidated SI | 1 | 0 on ACC-SINV-2026-00002 (and 0 on every SI) | DEFECT-REPRODUCED (FIN-01) |
| POS invoice link-back | `consolidated_invoice` set, status Consolidated | set on the 12 included, status "Consolidated" | PASS |
| Invoices paid while closing | included or clearly blocked | blocked by v16 guard (step 2); none silently dropped by this race | PASS (see CLOSE-02 for retry UX) |
| Cash drawer vs closing | closing expected = cash taken by cashier | Cash actually taken by A1 for orphans: 200 net (250 - 50 change) + 100 = 300; Card 130 + 230 = 360; A2's own sales Cash 90. Closing expected Cash 1588 / Card 120 omits them: physical cash exceeds expected by 300 (390 with A2), card by 360 | DEFECT-REPRODUCED (CLOSE-01) |
| Orphan revenue in GL | all sales in GL | GL Sales credit 707.5 for the shift; 750.0 of paid invoices (6) have no GL, no stock deduction, stay `Paid` forever | DEFECT-REPRODUCED (CLOSE-01) |
| Open drafts at close | warned or blocked | AUDP-00035 (T4) and AUDP-00027 stay Draft; T4 remains `occupied=1`; the draft can no longer be paid (no open opening entry) | FIN-09 reproduced |

## Findings
- CLOSE-01 (Blocker, DEFECT-REPRODUCED): the closing and the URY `populate_pos_transactions` hook select POS Invoices by `owner == closing user`. In the normal URY flow the captain creates the dine-in order (owner = captain) and the cashier takes payment, and `make_invoice` leaves `owner` unchanged (`ury_order.py:2903` commented out). Those invoices are excluded from the closing, from consolidation and from the GL, and cannot be picked up by any later close (captains never hold an opening entry). Observed: all 3 dine-in invoices (AUDP-00025/26/28, 660.0) plus 90.0 of captain takeaways = 750.0 missing; expected cash/card in the closing is short of what the drawer and card terminal hold. Fix direction: attribute by `POS Invoice.cashier`/paying user (or set owner to the payer in `make_invoice`) and align the validation with ERPNext's owner check.
- CLOSE-02 (Medium, DEFECT-REPRODUCED, UX/availability): `POS Closing Entry` fixes its invoice list at draft time, v16 `before_submit` then rejects any invoice paid in the gap. The React dialog retries the same draft (`pendingCloseDoc`), which can never succeed; recovery needs the draft deleted (cashier role had no delete here) and a re-create, and under continuous sales the race repeats. Suggest refreshing `pos_invoices` on retry/submit or discarding the draft on that error.
- CLOSE-03 (Low, ENV/NOTE): closing with >= 10 invoices needs an active scheduler; with it off the submit throws "Scheduler is inactive" (draft stays). Operational prerequisite, not a code defect.
- Re-confirmed existing findings: FIN-01 (`is_consolidated` = 0), DEEP-VOID (void of unpaid draft: PartialPaymentValidationError), FIN-09 (open drafts survive the close; T4 stuck occupied), PAY-ERR-01 variant (takeaway invoice created with form-encoded table "" then paid with JSON `table:null` -> 500 TypeError `int * NoneType` in `set_paid_amount`; with consistent null/null it paid fine).
- PASS: post-close ordering and payment are rejected; single consolidated SI equals the sum of included POS invoices; GL balanced; per-mode payments agree with closing expected.

## State left on the bench
Closing POS-CLO-2026-00001 submitted (opening POS-OPE-2026-00003 Closed); invoices AUDP-00024..43 retained for inspection; scheduler enabled on uryaudit.localhost (disposable). No other bench or `/home/ubuntu/ury` touched.

# Appendix R9 — runtime probes
# 20 Runtime probe K1: printed-KOT void / re-fire under concurrent terminals

Bench `uryaudit`, site `uryaudit.localhost`, web 127.0.0.1:8480 (Host header), URY worktree `ury-wt` (HEAD a3467bf8). Real HTTP sessions (requests), threads released by a barrier.
Scripts: `<probe-dir>/cprobe3/{lib,setup,x1_setup,k1,k3,k5}.py`. Site was empty: bootstrapped with `run-tests --module ury.ury.tests.test_audit_runtime_probe` (5 of 7 probe tests failed there, which is expected for a probe module; fixtures were created), then committed via `setup.py` + `x1_setup.py`.

Actors: A = audit_a1 (session 1), B = audit_a2 (session 2), same branch/room/POS profile. Both hold URY Captain + URY Cashier, so both are "billing users" (no pure captain was built). Profile: `remove_items=1`, `custom_enable_kot_reprint=1`; fixture grants URY Cashier `cancel` on POS Invoice (x1_setup). Items _AUDIT-A/B/C (100/150/30). KOT print path: no printer rows are configured, so no print job is attempted; `sync_order` still succeeds and creates KOTs; `reprint_kot` returns `Failure: No KOT reprint printers configured` (and logs an error).

## Step 1+2 Fire, print bill, concurrent edit (T1)
1. A creates AUDP-00010 with A x2, B x1 -> KOT-URY-00009 New Order (A2,B1); table occupied=1.
2. Bill print via `ury_print.qz_print_update`: `invoice_printed=1`, **table occupied -> 0**, `modified` unchanged (update_modified=False), so the clients' tokens stay valid.
3. Race, same `last_modified_time` token: A sends [A1] (reduce A, drop B); B sends [A2,B1,C1] (add C).
   - Run 1: A -> 417 ValidationError ("has been modified after you have opened it"), B -> 200. Final A2,B1,C1; KOT-00010 Order Modified (C1). Winner B.
   - Runs 2-5 (4 repeats): A -> 200, B -> 417. Final lines [A1]; KOT-00044 New Order (A2,B1) + CNCL Partially cancelled (A cancelled 1 of 2, B 1 of 1). Winner A.
   - Exactly one winner every time (5/5); the loser's edit is discarded whole (no merge) and gets an error. No silently lost update on this path.
4. Sequential variants (T5): B adds C with fresh token -> 200. A reduces with the now-stale token -> HTTP 200 `{"status":"Failure"}` plus a msgprint (client must read the body); lines unchanged. **A sends the same edit with no `last_modified_time` -> applied**: lines [A1], CNCL Partially cancelled (A 1/2, B 1/1, **C 1/1**). A's stale payload voided C, which A never saw, and sent the kitchen a cancel for an item B had just fired.

## Step 3 Reprint vs concurrent void (T2 and in-process capture)
HTTP: `reprint_kot` -> `Failure: No KOT reprint printers configured` while B's void (A2,B1,C1 -> A2,C1) returned 200; final invoice A2,C1; KOT-00011 New Order still lists B1, plus CNCL Partially cancelled (B 1/1).
Content capture (k3.py): `print_kot` and `_full_ticket_rows` stubbed in-process, void sent over HTTP, reprint started at offsets 0.0-1.5 s:
| reprint start (s after void sent) | lines printed | final invoice |
|---|---|---|
| 0.0, 0.1, 0.2, 0.3, 0.4 | A2,B1,C1 (stale, B printed) | A2,C1 |
| 0.5, 0.7, 1.5 | A2,C1 | A2,C1 |
Reprint reads the invoice once at request start and prints every line with qty>0 (the whole invoice, not a KOT delta), with no lock and no cancelled-line marker. It reflects the committed state at read time (void request takes about 0.45 s), so it is snapshot-consistent but the kitchen can get a ticket containing a line that is being voided, with no cancel notice. (A first run looked stale at every offset; that was my own open read snapshot, fixed by a rollback before the reprint.)

## Step 4 cancel_order (A) vs make_invoice (B) (T3-T5, seeded and unseeded)
- Unpaid draft, cancel alone: `PartialPaymentValidationError` 417, stays Draft (known DEEP-VOID, still reproduced).
- True concurrency (unseeded x4, seeded `payments.amount=grand_total` x4, staggers -0.05..+0.1 s): cancel -> **500 QueryDeadlockError** every time; make_invoice -> 200; final docstatus 1 Paid, payment 250, original KOT intact (docstatus 1), no CNCL KOT, table free. Rolled back cleanly; no orphan state.
- Cancel first (seeded; cancel lands >=0.1 s before pay): cancel 200, then make_invoice -> **500 TypeError (float * NoneType)** or 417 TimestampMismatch. Final docstatus 2, KOT docstatus 2 + CNCL Cancelled KOT, table free; no extra payment.
- **Pay first, then cancel (sequential, and stagger 0.20 s where both returned 200): `cancel_order` -> 200 on an already Submitted/Paid invoice.** Final docstatus 2, `cancel_reason` set, Sales Invoice Payment row (250) still on the cancelled doc, a CNCL "Cancelled" KOT raised for items already prepared/served. Paid-and-cancelled is reachable; there is no state gate, no manager gate and no refund/return step (code: ORD-009).
- No GL rows exist for POS Invoices before consolidation, so there was no ledger reversal to compare.

## Step 5 KDS (`ury_kot_display.kot_list` as A)
- AUDP-00010 (step 2): KOT-00009 (A2,B1) and KOT-00010 Order Modified (C1) both shown, QUEUED: matches truth.
- AUDP-00011 (step 3) before manager confirm: original KOT-00011 (A2,B1,C1) shown with a separate CNCL KOT (B 1/1). The original still shows B as a normal line, so the cancellation lives only on the other ticket.
- After manager `confirm_cancel_kot` on the CNCL KOT: **both the CNCL KOT and the original KOT-00011 disappear**; the KDS shows nothing for AUDP-00011 although A2 and C1 are live and unserved (QUEUED). Hidden lines = KOT-1 reproduced at runtime. (Administrator got a "not associated with any branch" msgprint, yet the verify applied; count 19 -> 17.)

## Findings
| ID | Result | Sev | Summary |
|---|---|---|---|
| KCON-01 | PASS | n/a | Concurrent edits on one invoice: Frappe timestamp check admits one writer (5/5), the loser gets 417; no silent lost update. Loser's whole edit is dropped. |
| KCON-02 | DEFECT-REPRODUCED | Medium | `sync_order` makes `last_modified_time` optional; omitting it skips the stale check for billing users and printed invoices, so a stale payload silently voids lines added by another terminal (C cancelled with a CNCL KOT). Whether the shipped client always sends it was not checked (frontend not in this repo). Stale-token path returns HTTP 200 `{"status":"Failure"}`, so clients must read the body. |
| KCON-03 | DEFECT-REPRODUCED | High | `cancel_order` accepts a Submitted/Paid invoice: ends docstatus 2 with the payment row kept, CNCL KOT raised for prepared food, no refund/return, no state or role gate (ORD-009 at runtime). Reachable both sequentially and by a pay-then-cancel race. Depends on the user holding POS Invoice cancel permission (granted to URY Cashier in the fixture). |
| KCON-04 | DEFECT-REPRODUCED | Low | cancel vs pay: no corrupt state (pay wins and the cancel rolls back, or cancel wins and later pay fails), but cancel returns a raw 500 QueryDeadlockError (8/8 concurrent) and pay on a cancelled invoice returns a raw 500 TypeError instead of a clear message. No retry or friendly error. |
| KCON-05 | DEFECT-REPRODUCED | Low | `reprint_kot` prints the full invoice snapshot (all qty>0 lines, served ones too) without a lock or cancelled-line notice; a reprint begun inside a void's ~0.45 s window printed the voided line (5/5 offsets). Without printers it returns a Failure string and logs an error. |
| KCON-06 | DEFECT-REPRODUCED | Low | After bill print the table is released (occupied=0); items B added afterwards fired a KOT but the table stayed free with a live draft. |
| KOT-1 | RUNTIME-REPRODUCED (upgrade) | High | Verified partial-cancel hides the whole original KOT; live unserved lines (A2,C1) vanish from KDS. |
| DEEP-VOID | RE-CONFIRMED | Blocker | Unpaid draft cannot be voided (PartialPayment) when not masked by the race deadlock. |

Cleanup: nothing outside bench `uryaudit`; the leftover drafts/KOTs stay in the disposable site (reset with `cprobe2/reset.py`).

# Appendix T — Test-suite triage and mitigations
## 09 Failing-test triage (version-16, reran on uryaudit bench)

Class: a = real regression, b = stale test, c = env. Bench ERPNext is v16.61 (POS Closing Entry child table is `pos_invoices`, no `pos_transactions`).

| module | test | class | evidence | impact |
|---|---|---|---|---|
| ury_pos.test_validate_pos_close | test_before_5am_uses_prior_business_day_cutoff | **a** | `ury/ury_pos/api.py:1183-1198`. Before 05:00 `previous_day = start_of_day` (today), filter is `["<=", today]`. Test and commit 2b2288c9 expect `< yesterday`. c96d10ff (Sep 10, "Apply PR #347 backend fixes") changed `==` to `<=` and kept the old before-5am branch. | Between 00:00 and 05:00 any open session dated today or yesterday is "overdue". `validate_pos_close` returns "Failed" (callers: api.py:1428 `daily_close_pending`, POS Auth.js:216, pos-opening-api.ts:144). Late-night trading is flagged as an unclosed day and can be blocked. |
| ury_pos.test_validate_pos_close | test_before_5am_yesterdays_open_session_still_allowed | **a** | same lines. Returns Failed for a yesterday-dated open session in the grace window. | same |
| ury_pos.test_validate_pos_close | test_after_5am_older_unclosed_session_fails, test_after_5am_yesterday_unclosed_still_fails | **b** | After 05:00, `<= (today-1)` is equivalent to `< today`. Only the asserted filter shape differs (c96d10ff). Behaviour is correct. | none. The tests pin an implementation detail. |
| ury.hooks.test_ury_pos_closing_reconciliation | test_stale_intent_blocks..., test_released_reservation_group_blocks..., test_mixed_status_group_blocks..., test_ungrouped_reservation_row_blocks... (and test_clean_session_closes, 0 != 2) | **b** | The tests build `_closing()` with `pos_transactions`. Hook `_session_invoice_names` (`ury_pos_closing_reconciliation.py:193`) reads `pos_invoices` since 5a4a054c (Sep 30, "pos_transactions to pos_invoices for v15/v16"). The session list is therefore empty, nothing is checked, and no ValidationError is raised. | The tests no longer exercise the gate, so the closing-reconciliation gate has no effective unit coverage. The gate code looks correct for v16. The fix is to change the test helper to `pos_invoices`. |
| ury.hooks.test_ury_pos_closing_entry | 2 tests (populate rows) | **b** | `ury_pos_closing_entry.py:137,163` use `pos_invoices` (5a4a054c). Test asserts `doc.pos_transactions` (test lines 50, 88, 103). | none in production. Coverage gap only. |
| ury.api.test_ury_wastage | TestValuationHook x2 (valuation = 0 != 10) | **b** | `compute_wastage_valuation` (`ury_wastage.py:190-207`) now works on the `items` child rows (3bdf8668, Oct 27). Test passes a flat `wasted_qty`/`valuation_rate` doc. | none. Tests are outdated. |
| ury.api.test_ury_wastage | test_capture_succeeds_within_held_qty (ERROR) | **b** | `append_audit` (`:339`) uses `items[0].item_code`. The test's dict rows have no attribute access. | none |
| ury.api.test_ury_wastage | approve test (ERROR, `doc.submit` is None) | **b** | `_resolve_wastage` (`:184`) now calls `doc.submit()` (3bdf8668). The test's doc has no `submit`. | none |
| ury.api.test_ury_wastage | list_scoped_by_branch (FAIL), list_narrowed_by_department_and_date (ERROR) | **b** | `list_wastage` (`:347-420`) now uses `frappe.db.sql` joined to `tabWastage Item`, not `frappe.get_all`. The test mocks `get_all`. | none. Date-only `to_date` handling is now more correct. |
| ury.api.test_ury_wastage | (not failing, but hidden by the mocks) held-qty lookup | **a** | `held_quantity` (`ury_wastage.py:217-222`) calls `frappe.get_all("URY Wastage", fields=["name","wasted_qty"])`. URY Wastage no longer has `wasted_qty` (it moved to child `Wastage Item.qty`). I reproduced it on the bench: `MySQLdb.OperationalError 1054 Unknown column 'wasted_qty'`. `ury_issue_authorization.py:199` (`prior_quantities` -> `_sum_live_if_exists("URY Wastage", ..., "wasted_qty")`) uses the same pattern and also has a `component_item` filter, which is not a field on the parent. | `capture_wastage` (`:87`) and `approve_wastage` (`:156`) call `held_quantity`, so against the real schema both raise a SQL error and no wastage can be captured or approved. `prior_quantities` (`ury_issue_authorization.py:68`) feeds Issue Authorization, so authorization is likely broken wherever the URY Wastage table exists. This fails closed (no wrong stock postings) but blocks the feature. The unit tests mock `get_all`, so they never see it. |
| ury.api.test_ury_fulfilment_posting_service | 18 FAIL (`AssertionError: Item`): TestCreatePostingIntent (8), reservation line scoping (5), qty scaling (5) | **b** | `_freeze_payload` (`ury_fulfilment_posting_service.py:469-473`) added `frappe.db.get_value("Item", item, "is_stock_item")`, `Product Bundle` and config lookups for bundle detection (deed37854, Oct 19; extended by f16689cb, 02df551d). The test `get_value` mocks `raise AssertionError(doctype)` for any doctype other than the one they expect. | none. All create-intent coverage is dark until the mocks are updated. |
| ury_pos.test_e2e_p0_p1_flow | test_opening_checklist_to_kot_visibility_flow (ERROR in setUp) | **b** (not env) | `hooks/pos_opening.py:23-31` (591d42b9, Oct 6) throws "Pending: <goal>" on POS Opening submit unless a Quality Review with status Passed/Failed exists for the branch and date (`api.py:1578 _goal_submitted`). `setUp` (`test_e2e_p0_p1_flow.py:56,228`) configures an Opening dependent checklist for URY Cashier but submits the opening first and creates no review. Not fixture or app absence. | none. The gate is working as designed. The e2e flow is unrunnable until setUp submits the Quality Review first (7552e667 updated only partway). |

### Conclusion: new audit findings

- **TEST-01 (High, a). `validate_pos_close` before-5am cutoff is off.** `api.py:1183-1198`. In the 00:00-05:00 window the filter is `<= today`, where the intended stale cutoff is `< yesterday`. It flags the current night session as an overdue close and can block opening or ordering in late-night hours. Fix: compute `business_date` as in 2b2288c9 and filter `["<", business_date]`.
- **TEST-02 (High, a). Wastage entitlement lookups still read the removed `URY Wastage.wasted_qty` column.** `ury_wastage.py:217-222` (and `_sum_authorized`, `:231`) and `ury_issue_authorization.py:199-216`. On the live schema, capture, approve and Issue Authorization quantity aggregation raise SQL 1054. Fix: sum `Wastage Item.qty` through the child join (as `_sum_live_if_exists` already does for the component filter) and drop the parent-level `component_item` filter. Add a non-mocked integration test.
- **TEST-03 (Medium, b). Test suites for the closing gates are stale after the `pos_transactions` to `pos_invoices` rename (5a4a054c).** `test_ury_pos_closing_reconciliation` (5 tests) and `test_ury_pos_closing_entry` (2). They go green-by-inertia or fail without testing the stuck-intent, released-reservation or mixed-status block. Update `_closing()` and the assertions to `pos_invoices`. Also note that 5a4a054c's message says "v15/v16" but the hooks now read only `pos_invoices`, so a v15 bench would silently skip the gate.
- **TEST-04 (Medium, b). Fulfilment posting-intent tests (18) and wastage unit tests (6) mock APIs that production code no longer uses.** The mocks hide TEST-02. Replace with integration tests on the bench.
- **TEST-05 (Low, b). `test_e2e_p0_p1_flow` fixture ordering.** setUp must submit the Quality Review before the POS Opening Entry, or drop the dependent checklist from the profile until the checklist step.
- No environment-class (c) failures found. The 3 tests that PASS in `test_validate_pos_close` and the gate on/off tests in reconciliation are unaffected.

### Mitigation per test (describe only, nothing applied)

| module | test(s) | class | Mitigation (fix) | Interim operational workaround |
|---|---|---|---|---|
| test_validate_pos_close | before_5am_uses_prior_business_day_cutoff; before_5am_yesterdays_open_session_still_allowed | a | In `ury/ury_pos/api.py:1180-1198`, replace the `previous_day` logic with the 2b2288c9 form: `business_date = start_of_day.date() if now > start_of_day else (start_of_day - timedelta(days=1)).date()` and filter `{"posting_date": ["<", business_date], ...}`. Before 05:00 this gives `< yesterday`. The two tests then pass unchanged. | Until fixed, if staff are blocked between 00:00 and 05:00 set `custom_daily_pos_close = 0` on the POS Profile, or keep sessions closed before midnight. Re-enable after the fix. |
| test_validate_pos_close | after_5am_older_unclosed_session_fails; after_5am_yesterday_unclosed_still_fails | b | If the code is fixed as above, they pass as written. If the `<=` form is kept, assert the behaviour (a `<= date(2026,9,7)` filter), not the literal `["<", Sep 8]`. | none needed |
| test_ury_pos_closing_reconciliation | stale_intent, released_reservation, mixed_status, ungrouped_reservation (block tests) and clean_session_closes | b | In `_closing()` (test line ~46) change the key `pos_transactions` to `pos_invoices`. No other change is needed, because the hook reads `pos_invoices` (`ury_pos_closing_reconciliation.py:193`). Also add one test that builds the closing with only `pos_invoices` populated by `populate_pos_transactions`, so the hook order is covered. | none needed. Gate itself works on v16. |
| test_ury_pos_closing_entry | 2 populate tests | b | Rename the fixture key and assertions (test lines 50, 88, 89, 99-103) from `pos_transactions` to `pos_invoices`. | none |
| test_ury_wastage | TestValuationHook x2 | b | Build the doc with `items=[frappe._dict(qty=4, rate=None)]`. Assert `compute_wastage_valuation(doc, 2.5)` returns 10 and `items[0].amount == 10`. Add the "rate already on the row" case with `items[0].rate = 5`, `qty = 2`. | none |
| test_ury_wastage | capture_succeeds_within_held_qty (ERROR) | b | In `_new_doc_recorder`, convert `items` rows to `frappe._dict` so `items[0].item_code` works (`ury_wastage.py:339`). | none |
| test_ury_wastage | approve test (ERROR) | b | Give the mocked doc a `submit = MagicMock()` and assert `submit.assert_called_once()`. Assert `flags.ignore_permissions`. | none |
| test_ury_wastage | list_scoped_by_branch; list_narrowed_by_department_and_date | b | Patch `frappe.db.sql` (not `get_all`) and assert the generated `WHERE` text and `values` (`from_date`, `to_date` with `23:59:59.999999` appended for date-only). | none |
| ury_wastage.py / ury_issue_authorization.py | (no failing test; found by repro) | a | `ury_wastage.py:217-222`: replace the `_sum_authorized(..., "wasted_qty")` call with a SQL sum over `tabWastage Item.qty` joined to `tabURY Wastage`, with `status = 'Authorized'`, the same `issue_authorization` and `name != exclude_wastage`. Do the same in `ury_issue_authorization.py:199-216`: route `URY Wastage` through the child-table query that `ury_wastage._sum_live_if_exists` already contains (`:247-262`), and do not apply the `component_item` filter to the parent. Add an integration test with a real URY Wastage row. | No safe workaround for wastage capture or approval. Record wastage by a manual Stock Entry (Material Issue) and reconcile later. For Issue Authorization, check whether authorizations are still being created, since a failure there blocks issuing. |
| test_ury_fulfilment_posting_service | 18 tests (`AssertionError: Item`) | b | Extend each `frappe.db.get_value` test double to answer `("Item", code, "is_stock_item")` (return 1), `frappe.db.exists("Product Bundle", ...)` (None) and the `URY Item Production Configuration` lookup (None), as `_freeze_payload` (`ury_fulfilment_posting_service.py:469-473`) now requires. Put these in one shared helper used by `_intent_lock_sql`/`get_value` fixtures at test lines ~201 and ~342 so new lookups do not break all 18 again. Add one bundle test where `is_stock_item == 0`, to cover the new branch. | none |
| test_e2e_p0_p1_flow | test_opening_checklist_to_kot_visibility_flow (setUp, `Pending: _Test E2E P0P1 Opening Goal`) | b | In `setUp`, insert and submit a Quality Review for `CHECKLIST_GOAL` (status Passed or Failed, `branch=self.branch.name`, `date=today`, all objectives given a result) before `_make_pos_opening_entry()` (test lines 56, 228). Or create the Opening Entry with the profile's `dependent_checklist` empty and add the row afterwards for the gating assertions. The cleanup at test line 238 already deletes Quality Reviews. | none. Gate is intended: POS Opening must be refused when the checklist is pending. |

No test in this set is environment-class (c), so there is no setup fix to list. The bench has all needed apps (frappe, erpnext 16.61, hrms, payments, crm, ury), and each failure reproduces from a code or test change in git history.

# Appendix V — Independent verification verdicts
# Verification of 01_menu_pricing_selforder.md and 02_captain_orders.md (read-only)

| ID | verdict | corrected file:line | corrected severity | note |
|---|---|---|---|---|
| MENU-01 | CONFIRMED | ury/ury/hooks/ury_pos_invoice.py:481-520 (else at 514-519) | High | `if doc.restaurant_table` block is followed by an `if Aggregators ... else` that always resets to custom_active_menu's price list. |
| MENU-02 | CONFIRMED | ury/ury/doctype/ury_menu/ury_menu.py:79-96 (clear_item_price 76-80) | High | Raw `delete from tabItem Price where price_list=%s` then re-insert of every menu row, disabled rows included. |
| MENU-03 | CONFIRMED | self-order/src/hooks/useOrderingSession.ts:259-270; api/ury_availability.py:288 | High | Guest cannot call allow_guest=False endpoint; _verify_branch_scope also requires URY User row; company/branch are always set in context. |
| MENU-04 | CONFIRMED-ADJUSTED | self-order/src/hooks/useOrderingSession.ts:272-276; pos/src/components/ProductDialog.tsx:139-158 | High (self-order only) | Self-order half true (add-ons/variants never sent). Staff POS half wrong: ProductDialog adds each add-on as its own cart line, so it is priced from Item Price via normal sync_order. |
| MENU-05 | CONFIRMED | ury/ury/api/self_ordering.py:589-607, 704-712 | Medium | Only menu membership (URY Menu Item disabled=0) is checked; Item.disabled and availability are not, unlike ury_order.py:1418. |
| MENU-06 | CONFIRMED-ADJUSTED | api/self_ordering.py:589-598, 714; utils/branch_settings.py:65-90 | Medium | Allow-list uses room=None/cashier=False (default menu) and course lookup is arbitrary-first-menu: true. But MENU-01 forces the default price list anyway, so the price-list mismatch in the example mostly does not occur. |
| MENU-07 | CONFIRMED | ury/ury_pos/api.py:45-64; ury_order.py:1088-1093 | Medium | Menu rate shown vs Item Price billed; setdefault takes first row, no date/uom filter. |
| MENU-08 | CONFIRMED | api/self_ordering.py:541-775 | Medium | No request id or dedupe on add_customer_items. |
| MENU-09 | CONFIRMED | api/self_ordering.py:68-93, 247-288, 335-982 | Medium | No rate_limit anywhere in the file; 12 allow_guest decorators (not 11); session save per request; Administrator URY User row persisted. Scheduler has no session purge job. |
| MENU-10 | CONFIRMED | doctype/ury_self_ordering_profile/ury_self_ordering_profile.json (fields qr_signing_secret, staff_pin) | Medium | Both Data at permlevel 0; URY Cashier has read. |
| MENU-11 | CONFIRMED | api/self_ordering.py:111-132 | Low | Token = profile\|table + HMAC, no expiry or nonce. |
| MENU-12 | CONFIRMED | api/payment_terminal.py:1-173 | High (capability gap; Medium if pay-at-table is not a promised feature) | get_payment_terminal_provider has no non-test caller; no create_payment_terminal_transaction or callback endpoint. |
| MENU-13 | CONFIRMED | api/payment_terminal.py:152-159 | Low (inert today, as the finding itself says) | Plain @frappe.whitelist(), no role check, swaps module-global provider. |
| MENU-14 | CONFIRMED-ADJUSTED | api/self_ordering.py:861-937 | Info/Low | "Each call creates a new PR" is mostly wrong: ERPNext make_payment_request with order_type "Shopping Cart" cancels old non-advanced PRs, or reduces/throws when one is Initiated/Paid. Residual: no server block on adding items after a PR is pending. Version-dependent (checked demoerp bench). |
| MENU-15 | UNVERIFIABLE-FROM-SOURCE | ury_order.py:1085-1121 | Low | Finding itself is hedged; depends on ERPNext tax-calculation behaviour and a mixed-rate test. price_items_for_invoice does set no item_tax_template (true). |
| ORD-001 | CONFIRMED | ury/ury/api/ury_kot_generate.py:563-581 | High | Whitelisted; only has_permission write on invoice; current/previous items come straight from the client. |
| ORD-002 | CONFIRMED | ury_order.py:1995-2013, 2162-2172; pos/src/captain/pages/CaptainOrder.tsx:255-266 | High | No idempotency key; retry on Dine-In yields "Table occupied" Failure and the generic failure toast. |
| ORD-003 | CONFIRMED | ury_order.py:2500-2565 (free at 2551-2556) | High | No check that `table` == invoice.restaurant_table, docstatus, or caller branch; occupied check not locked. |
| ORD-004 | CONFIRMED | ury/ury/hooks/ury_pos_invoice.py:693-732; ury_order.py:2925-2935 | High | on_submit hook sets occupied=0 unconditionally; later _free_tables_if_no_open_invoices only frees. |
| ORD-005 | CONFIRMED | ury_order.py:2131-2172; hooks/ury_pos_invoice.py:522-573 | Medium | restrict_existing_order is a plain exists() with no lock/unique index; stale check only applies when last_invoice and last_modified_time are both sent. |
| ORD-006 | CONFIRMED | ury_order.py:47-75, 496-526 | High | No has_permission, branch or role check; db.set_value plus commit. |
| ORD-007 | CONFIRMED | ury/ury_pos/api.py:1969-2095 | Medium | Only write perm on both plus same-branch; no ownership or printed-state gate. |
| ORD-008 | CONFIRMED | ury_order.py:2827-2870, 2940-2948 | Medium (risk) | No explicit role_allowed_for_billing/branch check in make_invoice or submit_order_invoice; real exploitability depends on POS Invoice submit perms. |
| ORD-009 | CONFIRMED | ury_order.py:2686-2776 | Medium | Cancel perm and branch only; no reason/ownership gate; submits then cancels drafts. |
| ORD-010 | CONFIRMED | ury/ury/api/ury_kot_generate.py:582-640; hooks/ury_pos_invoice.py:337-388; ury_order.py:2284-2310, 2357 | Medium | validate_invoice keys by item_code and does not honour the manager override (ury_qty_reduction flag is set only in the separate qty-reduction API). |
| ORD-011 | CONFIRMED | n/a (absence) | Medium (capability gap) | No delivery lifecycle or inbound aggregator integration found in ury/ury/api or doctypes. |
| ORD-012 | CONFIRMED | ury_order.py:2257-2258 | Low | custom_aggregator_id and custom_restaurant_room assigned unconditionally (finding cited 2262-2268). |
| ORD-013 | CONFIRMED-ADJUSTED | ury/ury/api/table_reservation.py:638-727 | Low | Whitelisted with no permission check and swallows exceptions: true. The claim that it releases tables whose only invoice is printed-unpaid is false: it checks any docstatus-0 draft (printed or not), so those stay occupied. |
| ORD-014 | CONFIRMED | pos/src (no service worker/queue); CaptainOrder.tsx:255-266 | Low | No offline queue or SW found; failed sync keeps only in-memory cart. |
# Verification of 03_kot_kds.md and 04_cashier_finance.md (branch version-16, ERPNext v16 at erp-fin bench)

Paths relative to /home/ubuntu/ury/ury/ury/ unless stated.

| ID | Verdict | Corrected file:line | Corrected severity | Note |
|---|---|---|---|---|
| KOT-1 | CONFIRMED | api/ury_kot_display.py:164-190, :302 | High | Partial cancel sets original_kot (ury_kot_generate.py:472-494) and the verified cancel hides the whole original; remaining lines never re-fired. |
| KOT-2 | CONFIRMED | api/ury_kot_validation.py:56,62,74,118 | High | production_items shared across units is real; legacy kot_naming_series is still a fixture field (hooks.py:697, business_setup sets both), so series part only bites when it is blank; order_no/hasattr claim holds. |
| KOT-3 | CONFIRMED | api/ury_kot_display.py:69-76; mosaic/src/components/kot.vue:446,457 | Medium | Role gate and console.error-only catch both as described. |
| KOT-4 | CONFIRMED | api/ury_kot_order_number.py:39-51,52-85 | Medium | Code matches; shared-series gaps are unverified at runtime (audit says so). |
| KOT-5 | CONFIRMED | doctype/ury_kot/ury_kot.py:59-66; printing/kot_print_jobs.py:215-232 | Medium | No frontend consumes print_job_status_updated or calls retry_print_job. |
| KOT-6 | CONFIRMED-ADJUSTED | printing/api.py:12-80 | Medium | No authz/branch check confirmed, but impact is reprint/spam to any printer by anyone holding a job id; no data returned. High is overstated. |
| KOT-7 | CONFIRMED | mosaic/src/components/kot.vue:477-512; api/ury_kot_display.py:9-32 | Medium | start_item_execution has no frontend caller; partial-serve failure path as described. Note serve_kot now rejects cancelled KOTs. |
| KOT-8 | CONFIRMED | api/ury_kot_reprint.py:91-123 | Medium | Rebuilds from all invoice lines qty>0; start of range is :91 not :96. |
| KOT-9 | CONFIRMED | api/ury_kot_generate.py:312-328; api/ury_kot_routing.py:41-69 | Medium | Unrouted item only msgprint; scheduler net routes by Item Group only so also skips it. |
| KOT-10 | CONFIRMED | doctype/ury_kot/ury_kot.py:168-176; api/ury_kot_validation.py:~186; mosaic kot.vue:805-815 | Medium | Frappe publish_realtime default after_commit=False (frappe/realtime/__init__.py:38). Duplicate card is likely transient because fetchKOT then replaces the list. |
| KOT-11 | CONFIRMED | api/ury_kot_display.py:193,208-219 | Medium | 3h creation filter applies to active list. |
| KOT-12 | CONFIRMED-ADJUSTED | api/ury_kot_cancellation_service.py:282,334,408,576 | Medium | Actor spoof and missing branch scope confirmed. The "no frontend wires these" mitigation is wrong for resolve_cancellation_disposition (:538), which Mosaic calls, so that function is reachable by UI users. |
| KOT-13 | CONFIRMED | api/ury_kot_display.py:371,375,392,110-112; api/ury_kot_notification.py:69 | Low | All sub-items verified (parenttype "KOT", prints, guest get_site_name). |
| KOT-14 | CONFIRMED | doctype/ury_order/ury_order.py:~2280,2359 | Low | No lock; behaviour relies on Frappe modified check; runtime unverified, as stated. |
| KOT-15 | CONFIRMED | api/ury_order_reservation_service.py:~59-70,95-105 | Low | CONTEXT_FIELDS includes comment/rate/price_list_rate; key falls back to ctx: when no explicit ref. |
| FIN-01 | CONFIRMED | class_overrides/pos_invoice_merge_log.py:86,111; erpnext sales_invoice.py:339-340 | High | Native sets flags.is_consolidated (pos_invoice_merge_log.py:176,204); URY override does not; ERPNext validate resets the field. Fix commit 88430d7d exists only on origin/fix/consolidated-flag. |
| FIN-02 | CONFIRMED | hooks/ury_sales_invoice.py:82-100 (diff at ~:90), hooks.py:280 | High | See worked derivation below. |
| FIN-03 | CONFIRMED | hooks/ury_sales_invoice.py:98; erpnext controllers/taxes_and_totals.py:1291-1303 | High (latent) | POS Profile write_off_limit default 1, reqd 1 (verified in pos_profile.json); auto write-off needs flags.is_consolidated so double-post only after FIN-01 fix; credit-note ceiling check with negative grand_total always true. |
| FIN-04 | CONFIRMED-ADJUSTED | hooks/ury_pos_invoice.py:618-630,659-664; doctype/ury_order/ury_order.py:2866,2893 | High | Mechanism real (flag only in-memory; two-step flow resubmits). But the worked example is wrong: make_invoice allocates cash 100 to primary and card 60 to secondary, so primary payments = [cash 100] and sync gives secondary ONE row cash 60 (wrong mode, card 60 lost), not two rows. Duplication/change 60 happens only if the primary itself was paid with split modes (e.g. cash 50 + card 50 -> secondary gets 60+60). doc_req=rounded_total=0 claim verified. |
| FIN-05 | CONFIRMED | pos/src/components/PaymentDialog.tsx:99; pos/src/lib/pos-profile-api.ts:21 | Medium | disable_rounded_total only typed/defaulted, never used in components; erpnext sales_invoice.py:1435-1449 validate_full_payment throws on short pay. |
| FIN-06 | CONFIRMED | ury_pos/api.py:729; doctype/sub_pos_closing/sub_pos_closing.py:~69; hooks/ury_pos_closing_entry.py:147; erpnext pos_opening_entry.py:81-88 | High (if used) | Code-based; one open entry per profile + one profile per branch lookup; sub closing never creates a merge log. Not runtime-tested. |
| FIN-07 | CONFIRMED | hooks/ury_pos_closing_entry.py:199-219; pos/src/components/POSClosingDialog.tsx:493-498 | High (multi-cashier) | Wired via validate (hooks.py:313). custom_closing_amount absent from pos/ and mosaic/ so React main closing is overwritten; Desk users can still fill it. Unfiltered sub closing query and sub_pos_closing[0] verified. |
| FIN-08 | CONFIRMED | class_overrides/pos_invoice_merge_log.py:84,113 | Medium | Native uses the merged invoice's own date (last invoice in group, erpnext merge log :247-249); URY forces closing date. Native also collapses a shift to one SI, so cross-midnight splitting is inherent, not new. |
| FIN-09 | CONFIRMED | hooks/ury_pos_closing_entry.py (no draft check); pos/src/components/POSClosingDialog.tsx:~439-455 | Medium | No draft/variance gate found anywhere in closing hooks or api. |
| FIN-10 | CONFIRMED-ADJUSTED | doctype/ury_order/ury_order.py:2776-2820; hooks/ury_pos_invoice.py:284-285 (not :239), :178; doctype/staff_discount_policy/staff_discount_policy.py:39-40 | Medium | `if not policy: return` is at :284-285 (:239 is the def). Validation-only cap, get_applicable_policy whitelisted with no permission check, _period_window uses today. |
| FIN-11 | CONFIRMED | doctype/ury_order/ury_order.py:2686 (cancel_order) | Medium | No return/credit-note/cash-movement code in pos/src, ury_pos, ury_order; no cash doctype exists. |
| FIN-12 | CONFIRMED | doctype/ury_order/ury_order.py:2686-2770,2835,2941 | Medium | get_order_invoice does enforce read permission and user-branch match (ury_order.py:883-890), so only the pos_profile-from-request and submit_order_invoice (no checks, calls submit directly) parts stand. |
| FIN-13 | CONFIRMED | doctype/ury_order/ury_order.py:2832; fix commit 2a52c717 on origin/fix/make-invoice-submitted-guard | Low | Fix unmerged; table lookup filters docstatus 0 only. |

## FIN-02 re-derivation

- ERPNext `calculate_paid_amount` (controllers/taxes_and_totals.py:1314-1331) sums `payment.amount`, so `paid_amount` is the TENDERED total and includes change.
- `calculate_outstanding_amount` (:1289) is `total_to_pay - paid_amount + change_amount`. `calculate_change_amount` (:1333-1353) is skipped when `flags.keep_change_amount` and a Cash payment exists.
- The merge log sums payments (erpnext pos_invoice_merge_log.py:304-312), sums `change_amount` (:340) and sets `keep_change_amount = True` (:346), so the consolidated SI carries tendered paid_amount plus summed change.
- Example: rounded_total 480, cash tendered 500, change 20: SI outstanding = 480 - 500 + 20 = 0. URY hook: diff = 480 - 500 = -20, |20| <= 10% of grand_total, so the else branch posts Dr Debtors 20 (referencing the SI) / Cr cash_discount_account 20.
- No offset found: the hook ignores `change_amount` and `write_off_amount`; no other code adjusts `paid_amount` before on_submit (hooks.py:280). Claim holds. Scope: only fires when a cash overpayment exists, `rounded_total` is non-zero, and the pos_profile has `cash_discount_account`.
# Verification of audit 05/06/07 (paths under /home/ubuntu/ury/ury/ury/)

| ID | verdict | corrected file:line | corrected severity | note |
|---|---|---|---|---|
| PROC-01 | CONFIRMED | doctype/stock_correction/stock_correction.py:~245 | High | `"lock" or ...` always truthy; any error retries (sync recursion <10 items, requeue >=10). `item` can be unbound in except. |
| PROC-02 | CONFIRMED | stock_correction.py:~85-107, 583-644 | High | `_cancel()` runs before SE cancel; except only logs; `stock_entry_doc` unbound when row has no SE; cancel_selected_stock_entries has no permission check, deletes child row first. |
| PROC-03 | CONFIRMED | stock_correction.py:~196-217 | Medium | `int(qty_difference)` and "%.2f" string rate (always truthy, fallback never applies) confirmed. |
| PROC-04 | CONFIRMED | api/ury_stock_service.py:1-10; api/ury_production_transfer.py | High (arguably Medium, capability gap) | Module docstring states it never creates a Stock Entry; no link to real transfer. |
| PROC-05 | CONFIRMED | api/ury_stock_service.py:66-80, 194-196; ury_issue_authorization.py:~46-57 | Medium | No row lock; `qty <= 0` TypeError on str; `actor` param forgeable. |
| PROC-06 | CONFIRMED-ADJUSTED | hooks/ury_pos_closing_entry.py:299-340 | Medium | Backdated posting-time logic is real, but it is a deliberate design (wastage_time + 10 min); the harm needs a process mismatch (count later than posting time). Failure path marks Failed with no retry/alert (confirmed). |
| PROC-07 | CONFIRMED | utils/stock_count_gate.py:~25-75; utils/stock_reconciliation_guards.py:11-14 | Medium | Closing gate = any SR (draft or submitted) for branch; opening gate = any submitted SR after last opening. |
| PROC-08 | CONFIRMED | api/ury_stock_check.py:10-14, 41-45 | Medium | No order_by; frappe get_value default order is `creation` ascending (database.py:685) so the first opening is the anchor. Bench check still advisable. |
| PROC-09 | CONFIRMED-ADJUSTED | api/ury_production_plan_material_request.py:347,399,500,520 | Medium | Stock-UOM-only confirmed (unmerged branches exist). Note a read-only AI tool computes reorder rules (ai_tools/ury_ops_tools.py:194) but nothing creates demand from it. |
| PROC-10 | CONFIRMED | doctype/stock_correction/stock_correction.json:~333-351; stock_correction.py:~323; api/ury_production_transfer.py:401-402; hooks/ury_pos_closing_entry.py:42-45 | Medium | Perms, no workflow, warehouse-exists-only validation, draft pickup by branch and period only all confirmed. |
| PROC-11 | CONFIRMED | (absence claim; rg found Quality Inspection only in a test file) | Low | Config readiness item. |
| PROC-12 | CONFIRMED | api/ury_reservation_service.py:1556-1559, ~1790-1835; hooks.py:281-285 | Low | 24h TTL, Bin never mutated confirmed. |
| PROD-01 | CONFIRMED | doctype/bulk_production/bulk_production.py:115-127 (write at :123) | High | Raw `db.set_value docstatus=2`; SLE/GL stay live; exceptions swallowed. |
| PROD-02 | CONFIRMED | bulk_production.py:160-177 | High | Not just a cost estimate: `bom_item_qty = (qty/bom_qty)*bom_item["qty"]` is written to the SE row `qty` (:169-176) with `s_warehouse` and no uom/conversion_factor, so the Manufacture SE actually consumes stock at the BOM row-UOM quantity treated as stock UOM. Real consumption error when row UOM differs from stock UOM (e.g. 500 g vs kg stock). Also affects basic_rate costing. |
| PROD-03 | CONFIRMED | bulk_production.py:~177-195 | Medium | FG basic_rate = get_bom_cost, basic_amount = user tt_cost; RM at incoming/last purchase rate. |
| PROD-04 | CONFIRMED | api/ury_manufacture_enforcement.py:92-93; hooks.py:361 | Medium | Unconditional `return` before checks. |
| PROD-05 | CONFIRMED | api/ury_batch_manufacture_service.py:186-190, 336, 381-397, 423 | Medium | idempotency_key defaults None, `_find_existing_stock_entry` returns None; receipt has no rate. |
| PROD-06 | CONFIRMED | api/ury_wastage.py:36-40, 146-151; doctype/ury_wastage/ury_wastage.py:41-52; ury_wastage.json perms | Medium | `items[0]` only; Production Manager create+submit and on_submit sets Authorized and posts SE (bypasses approve API). Stale `_resolve_bom_valuation_rate` reference not independently resolved (minor). |
| PROD-07 | CONFIRMED | api/ury_stock_policy.py header; api/ury_fulfilment_posting_service.py:1170-1190 | High (code-based risk) | Default Tier 1 and self-issue-only guard confirmed; Product Bundle / warehouse-match parts remain unverified. |
| PROD-08 | CONFIRMED-ADJUSTED | api/ury_fulfilment_posting_service.py:1727-1750 (def at :1727); DEFAULT_MAX_ATTEMPTS :83 | Medium | Status IN filter IS pushed to SQL (report said no filter); the retryable/next_retry_at filters and ordering are not, default order modified desc, limit=100, so starvation claim holds. No dead-letter alert in hooks.py. |
| PROD-09 | CONFIRMED | api/ury_cost_variance_attribution.py:203-213, 224-226 | Medium | posted_cost hard-coded None; reason FULFILMENT_POSTING_REQUIRED. |
| PROD-10 | CONFIRMED | services/bom_cost_resolver.py:40, 100, 111-126; services/food_cost_alerts.py:~93-100 | Medium | `bom_item.qty` not stock_qty, max_depth=2, first Item Price, buying price list, hook every 5 min (hooks.py:383-385). |
| PROD-11 | CONFIRMED | api/ury_kot_cancellation_service.py:~600-630; hooks/ury_sales_invoice.py:~232-245 | Low | return_to_stock only flips flag; waste draft only. |
| PROD-12 | CONFIRMED | (rg: no batch_no/use_serial_batch in the four cited files) | Medium | Absence confirmed in api/ury_fulfilment_posting_service.py, ury_batch_manufacture_service.py, ury_preproduced_fulfilment_service.py, bulk_production.py. |
| PROD-13 | CONFIRMED | hooks/ury_bom.py:7-47 | Low | BOM qty padded at save from yield percent; yield check informational. |
| PROD-14 | CONFIRMED-ADJUSTED | api/ury_preproduced_fulfilment_service.py:~309; api/ury_stock_service.py:6-10 | Low | "never creates a Stock Entry" text confirmed in preproduced service and stock service; not found in ury_fulfilment_posting_service.py header via rg. |
| MGR-01 | CONFIRMED | api/ury_dashboard.py:326-345, 423-436, 447, 550, 623, 733, 794, 906 | High | No role/branch guard in get_dashboard_stats or sibling endpoints; guard only used by get_comparable_weekday_history. Cache key per branch/company, not per user. |
| MGR-02 | CONFIRMED | doctype/ury_order/ury_order.py:54-130, 496-520; printing/api.py:12; api/table_reservation.py:638 | High | No has_permission/getBranch in merge/unmerge/retry_print_job/sync; sync takes branch=None for all and uses ignore_permissions. |
| MGR-03 | CONFIRMED | doctype/ury_order/ury_order.py:2773-2776, 2809, ~2849 | High | MAX_DISCOUNT_PERCENTAGE=100, Cashier allowed, no cap/approval/reason. |
| MGR-04 | CONFIRMED-ADJUSTED | doctype/ury_order/ury_order.py:2685-2770 | Low | Side effects before docstatus==2 check confirmed (cancel_kot :2717, release :2725, throw ~2755), but the throw rolls back the request; branch scoping and has_permission cancel ARE present. Non-mandatory reason confirmed. Report's Medium overstated. |
| MGR-05 | CONFIRMED | hooks/checklist.py:4-25; hooks.py:213-215 | Medium | Returns a condition only for Employee with permit_to_view==0; otherwise none (fail open). |
| MGR-06 | CONFIRMED | doctype/{staff_discount_policy,ury_wastage,ury_pos_checklist_log,ury_daily_p_and_l,ury_feature_flags,alert_rule}/*.json | Medium | track_changes found only in ury_menu.json:113 and ury_table.json:214 in scanned set. Checklist-log edit ability not verified. |
| MGR-07 | CONFIRMED | ury_pos/api.py:93-107 | Medium | `branch_array[0]`, no order. |
| MGR-08 | CONFIRMED | api/ury_kot_display.py:110; api/self_ordering.py:380 | Low | Guest get_site_name confirmed; PIN compare_digest present, no rate limit found in self_ordering.py. chairman_link not read. |
| MGR-09 | CONFIRMED | chairman_jobs.py:35-55, ~98; hooks.py:383-385 | Low | No per-row try/except in purge loop, build_snapshots stub, 5-min food cost window. Remaining sub-claims (business-day fallback) not re-read. |
| MGR-10 | UNVERIFIABLE-FROM-SOURCE | api/chairman_tools.py:273-294; analytics_access.py | Low | Absence/depends-on-User-Permissions claim; not verified. |
