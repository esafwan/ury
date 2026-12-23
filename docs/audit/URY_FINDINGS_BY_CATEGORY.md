# URY version-16: categorised findings

**Draft PR (full report and probe scripts):** https://github.com/esafwan/ury/pull/12  
**Branch audited:** `version-16` @ a3467bf8 · **Date:** 2026-12-23

## What we found, in one paragraph
URY is **not ready for a multi-branch chain rollout**; at most it can run a pilot in a single branch. Front of house works well for one branch: ordering, kitchen routing, the kitchen display and split bills. Four things block a chain rollout. Money leaks or misposts (refunds, captain-created bills, cash change, consolidation). Branches are not isolated from each other (reports, dashboards, live kitchen data). Discounts, voids and paid-bill cancellations have no approvals. Back-office flows are missing or crash (refunds, cash movement, wastage, central kitchen). In total there are **119 findings**; **14 Blocker**, **23 High**, **54 Medium**, **28 Low**. **36** of them were reproduced on a live test bench; none were refuted.

## Table 1: problems by category and severity

| Category | What it means | Blocker | High | Medium | Low | Total |
|---|---|---|---|---|---|---|
| Calculation & financial errors | Wrong amounts in bills, ledger, rounding, payments, stock quantity or valuation. | 4 | 8 | 9 | 1 | **22** |
| Data integrity & state errors | Records left inconsistent: duplicates, wrong states, tables freed wrongly. | 2 | 5 | 10 | 8 | **25** |
| Security, permissions & branch isolation | Missing role/branch checks; one branch can see or change another's data. | 5 | 2 | 7 | 5 | **19** |
| Controls & approvals missing | Discounts, voids, refunds or wastage without approval or audit trail. | 1 | 1 | 8 | 0 | **10** |
| Workflow / flow breaks | A step in a journey fails or blocks the floor or the close. | 2 | 3 | 4 | 0 | **9** |
| UX & operator experience | Silent failures, raw errors or misleading screens for staff. | 0 | 1 | 3 | 4 | **8** |
| Missing features (capability gaps) | Functionality a chain needs that URY does not have. | 0 | 0 | 6 | 4 | **10** |
| Feature disconnects / integration gaps | Features that exist but are not wired to each other or to ERPNext. | 0 | 2 | 2 | 1 | **5** |
| Reliability, jobs & configuration | Background jobs, retries, migrate/fixtures, timezone, test-suite rot. | 0 | 1 | 5 | 5 | **11** |
| **Total** | | **14** | **23** | **54** | **28** | **119** |

Grouped more broadly:

| Group | Categories | Count |
|---|---|---|
| Defects: things going wrong (calculation, data, flow breaks) | Calculation & financial errors; Data integrity & state errors; Workflow / flow breaks | **56** |
| Security and controls | Security, permissions & branch isolation; Controls & approvals missing | **29** |
| UX and floor experience | UX & operator experience | **8** |
| Missing or disconnected features | Missing features (capability gaps); Feature disconnects / integration gaps | **15** |
| Reliability and configuration | Reliability, jobs & configuration | **11** |

Evidence levels: RUNTIME-REPRODUCED = shown on a live bench; CODE-CONFIRMED = verified in source by an independent check; CODE-ADJUSTED = confirmed with corrected severity or lines; NOT-REPRODUCED = did not reproduce at runtime (downgraded); UNVERIFIABLE = cannot be decided from source alone.

## Table 2: categorised list of problems

### Calculation & financial errors (22)

| ID | Severity | Problem | What goes wrong | Evidence | Where |
|---|---|---|---|---|---|
| FIN-01 | Blocker | Consolidated SI loses is_consolidated flag | Consolidated sales invoices lose their consolidated flag, so ledger posting and refunds go wrong. | RUNTIME-REPRODUCED | `class_overrides/pos_invoice_merge_log.py:86,111` |
| FIN-02 | Blocker | Round-off JE books change as discount | Change given to customers is booked as a discount in the accounts. | RUNTIME-REPRODUCED | `hooks/ury_sales_invoice.py:82-100 (diff ~:90)` |
| PROD-01 | Blocker | Bulk Production cancel leaves stock/GL live | Cancelling a bulk production run leaves its stock and ledger entries live. | RUNTIME-REPRODUCED | `doctype/bulk_production/bulk_production.py:115-127 (write :123)` |
| RT-REFUND | Blocker | Refund never reaches GL via consolidation | Refunds never reach the general ledger when invoices are consolidated. | RUNTIME-REPRODUCED | `class_overrides/pos_invoice_merge_log.py:86,111` |
| DEEP-PRICE | High | Open bills re-priced on menu price change | Open bills are re-priced when the menu price changes, altering what guests were quoted. | RUNTIME-REPRODUCED | `doctype/ury_order/ury_order.py:~2280-2352` |
| FIN-03 | High | Round-off JE double-posts after FIN-01 fix | After the consolidation fix, the round-off entry would be posted twice. | CODE-CONFIRMED | `hooks/ury_sales_invoice.py:98 (taxes_and_totals.py:1291-1303)` |
| FIN-07 | High | Multi-cashier close overwrites main counted cash | Multi-cashier closing overwrites the main cashier's counted cash figure. | CODE-CONFIRMED | `hooks/ury_pos_closing_entry.py:199-219` |
| MENU-01 | High | Room/order-type price list overwritten on save | Room or order-type price lists are overwritten on save, so wrong prices are billed. | CODE-CONFIRMED | `hooks/ury_pos_invoice.py:481-520 (else 514-519)` |
| MENU-04 | High | Self-order add-ons dropped, not billed | Add-ons chosen in self-order are dropped and never billed. | RUNTIME-REPRODUCED | `self-order/src/hooks/useOrderingSession.ts:272-276` |
| PROD-02 | High | Bulk Production uses BOM qty not stock_qty | Bulk production uses recipe quantity instead of stock quantity, giving wrong consumption. | RUNTIME-REPRODUCED | `doctype/bulk_production/bulk_production.py:160-177` |
| PROD-07 | High | Default policy leaves MTO ingredients unconsumed | Default stock policy leaves made-to-order ingredients unconsumed, overstating stock. | CODE-CONFIRMED | `api/ury_fulfilment_posting_service.py:1170-1190 (api/ury_stock_policy.py)` |
| RT-CASH | High | Cash-out ignored in closing expected cash | Cash paid out of the drawer is ignored in the closing expected cash. | RUNTIME-REPRODUCED | `(no URY flow; ERPNext POS Closing expected cash)` |
| FIN-04 | Medium | Merged-bill payment rewrite can drop card row | Merged-bill payment rewrite may drop a card payment row. | NOT-REPRODUCED | `hooks/ury_pos_invoice.py:618-630,659-664` |
| FIN-05 | Medium | Client rounding differs from server rounding | Cashier app rounds amounts differently from the server. | CODE-CONFIRMED | `pos/src/components/PaymentDialog.tsx:99` |
| FIN-08 | Medium | Consolidated SI date follows closing date | Consolidated invoice takes the closing date, not the sale date. | CODE-CONFIRMED | `class_overrides/pos_invoice_merge_log.py:84,113` |
| MENU-06 | Medium | Self-order menu/price list resolution differs | Self-order resolves the menu and price list differently from staff ordering. | CODE-ADJUSTED | `api/self_ordering.py:589-598,714` |
| MENU-07 | Medium | Menu rate shown differs from billed Item Price | Price shown on the menu can differ from the billed item price. | CODE-CONFIRMED | `ury_pos/api.py:45-64; doctype/ury_order/ury_order.py:1088-1093` |
| PROC-06 | Medium | Backdated correction posting may double-count | Backdated stock corrections may be counted twice. | CODE-ADJUSTED | `hooks/ury_pos_closing_entry.py:299-340` |
| PROC-08 | Medium | Wrong POS Opening anchor in reserved qty | Reserved quantity is anchored to the wrong POS opening. | CODE-CONFIRMED | `api/ury_stock_check.py:10-14,41-45` |
| PROD-03 | Medium | Bulk Production FG value is BOM standard cost | Bulk production finished goods are valued at recipe standard cost, not actual cost. | CODE-CONFIRMED | `doctype/bulk_production/bulk_production.py:~177-195` |
| PROD-10 | Medium | Food-cost resolver uses wrong UOM/price list | Food-cost calculation uses the wrong unit and price list. | CODE-CONFIRMED | `services/bom_cost_resolver.py:40,100,111-126` |
| PROC-03 | Low | Fractional qty truncated in correction valuation | Fractional quantities may be truncated in stock correction valuation. | NOT-REPRODUCED | `doctype/stock_correction/stock_correction.py:~196-217` |

### Data integrity & state errors (25)

| ID | Severity | Problem | What goes wrong | Evidence | Where |
|---|---|---|---|---|---|
| CLOSE-01 | Blocker | Shift close drops captain-created invoices | Invoices created by a captain but paid by a cashier are left out of shift closing and ledger. | RUNTIME-REPRODUCED | `hooks/ury_pos_closing_entry.py (populate_pos_transactions, owner filter)` |
| ORD-003 | Blocker | table_transfer skips table/invoice ownership check | Transferring a table does not check the table or invoice belong together, so tables can be freed wrongly. | RUNTIME-REPRODUCED | `doctype/ury_order/ury_order.py:2500-2565 (free 2551-2556)` |
| KOT-2 | High | Scheduler fallback KOTs mix units' items | Scheduler fallback tickets mix items belonging to different kitchen units. | CODE-CONFIRMED | `api/ury_kot_validation.py:56,62,74,118` |
| ORD-002 | High | No idempotency key; retry duplicates order | Retrying an order submission creates a duplicate order. | RUNTIME-REPRODUCED | `doctype/ury_order/ury_order.py:1995-2013,2162-2172` |
| ORD-004 | High | Submit frees table despite open split sibling | Submitting one split bill frees the table while a sibling bill is still open. | RUNTIME-REPRODUCED | `hooks/ury_pos_invoice.py:693-732` |
| ORD-RACE-01 | High | Concurrent first orders duplicate table invoice | Two simultaneous first orders for a table create duplicate invoices. | RUNTIME-REPRODUCED | `doctype/ury_order/ury_order.py:1995` |
| PROC-02 | High | Stock Correction cancel swallows failures, no perm | Cancelling a stock correction can swallow failures and leave stock and ledger out of step. | NOT-REPRODUCED | `doctype/stock_correction/stock_correction.py:~85-107,583-644` |
| DEEP-02 | Medium | Day-close counts all branches' Work Orders | Day close counts work orders from all branches instead of its own. | RUNTIME-REPRODUCED | `report_api/day_close.py:48-54` |
| KCON-02 | Medium | Stale order edit voids another terminal's lines | Order edits without a version token silently void lines added by another terminal. | RUNTIME-REPRODUCED | `doctype/ury_order/ury_order.py (sync_order last_modified_time)` |
| KOT-10 | Medium | Realtime published before commit | Realtime kitchen events are sent before the database commit, so screens can show uncommitted data. | CODE-CONFIRMED | `doctype/ury_kot/ury_kot.py:168-176` |
| KOT-4 | Medium | Order numbers gap-prone, first-order race | Kitchen order numbers can have gaps and clash on the first order. | CODE-CONFIRMED | `api/ury_kot_order_number.py:39-85` |
| MENU-02 | Medium | Menu save deletes/reinserts all Item Prices | Saving a menu deletes and reinserts all item prices. | CODE-CONFIRMED | `doctype/ury_menu/ury_menu.py:79-96 (76-80)` |
| MENU-05 | Medium | Self-order skips Item.disabled/availability check | Self-order ignores disabled items and availability, allowing orders for unavailable dishes. | CODE-CONFIRMED | `api/self_ordering.py:589-607,704-712` |
| MENU-08 | Medium | No idempotency on add_customer_items | Self-order submission has no idempotency, so retries add items twice. | RUNTIME-REPRODUCED | `api/self_ordering.py:541-775` |
| ORD-005 | Medium | Optimistic concurrency not atomic, skipped sometimes | Concurrent-edit protection is not atomic and sometimes skipped. | NOT-REPRODUCED | `doctype/ury_order/ury_order.py:2131-2172; hooks/ury_pos_invoice.py:522-573` |
| ORD-010 | Medium | Amend after fire ignores kitchen progress | Amending an order after firing ignores kitchen progress. | CODE-CONFIRMED | `api/ury_kot_generate.py:582-640; hooks/ury_pos_invoice.py:337-388` |
| PROD-05 | Medium | Batch start/receive not idempotent, no cost | Batch start and receive can be repeated and carry no cost. | CODE-CONFIRMED | `api/ury_batch_manufacture_service.py:186-190,336,381-397,423` |
| KCON-05 | Low | Reprint can print a line being voided | Reprint can print an item that is being voided, with no cancel notice. | RUNTIME-REPRODUCED | `api/ury_kot_reprint.py:91-123` |
| KCON-06 | Low | Table released after bill print despite later items | Items added after bill print fire a kitchen ticket but the table stays free. | RUNTIME-REPRODUCED | `api/ury_print.py (qz_print_update)` |
| KOT-14 | Low | Concurrent saves rely only on modified check | Concurrent saves rely only on the modified timestamp check. | CODE-CONFIRMED | `doctype/ury_order/ury_order.py:~2280,2359` |
| KOT-15 | Low | Line key includes price/comment, forces re-fire | Line key includes price and comment, so small edits force a re-fire. | CODE-CONFIRMED | `api/ury_order_reservation_service.py:~59-70,95-105` |
| MENU-14 | Low | Payment Request can repeat for draft invoice | A payment request can be repeated for the same draft invoice. | CODE-ADJUSTED | `api/self_ordering.py:861-937` |
| MGR-04 | Low | cancel_order side effects before status check | Cancel order runs side effects before checking status. | CODE-ADJUSTED | `doctype/ury_order/ury_order.py:2685-2770` |
| ORD-012 | Low | sync_order overwrites optional header fields | Syncing an order overwrites optional header fields. | CODE-CONFIRMED | `doctype/ury_order/ury_order.py:2257-2258` |
| SELF-QTY-01 | Low | Self-order accepts qty 0.001 (zero line) | Self-order accepts a tiny quantity, creating a zero-value line. | RUNTIME-REPRODUCED | `api/self_ordering.py (add_customer_items)` |

### Security, permissions & branch isolation (19)

| ID | Severity | Problem | What goes wrong | Evidence | Where |
|---|---|---|---|---|---|
| DEEP-01 | Blocker | Report APIs lack branch scoping | Any branch's reports can be read by users from other branches. | RUNTIME-REPRODUCED | `report_api/utils.py:4-18` |
| DEEP-03 | Blocker | Realtime events leak across branches | Live kitchen and order events are broadcast to every branch, leaking other branches' orders. | RUNTIME-REPRODUCED | `doctype/ury_kot/ury_kot.py:176` |
| MGR-01 | Blocker | Dashboard endpoints lack role/branch check | Dashboard data can be fetched by users without the right role or branch. | CODE-CONFIRMED | `api/ury_dashboard.py:326-345 (+423-436,447,550,623,733,794,906)` |
| MGR-02 | Blocker | Merge/unmerge/retry-print lack authorization | Anyone can merge or unmerge tables or retry prints without authorization. | CODE-CONFIRMED | `doctype/ury_order/ury_order.py:54-130,496-520` |
| ORD-006 | Blocker | Merge/unmerge tables lack authz/branch check | Table merge and unmerge have no permission or branch check. | CODE-CONFIRMED | `doctype/ury_order/ury_order.py:47-75,496-526` |
| MENU-13 | High | Any user can register simulated terminal provider | Any user can register a simulated payment terminal provider. | CODE-CONFIRMED | `api/payment_terminal.py:152-159` |
| ORD-001 | High | kot_execute trusts client-supplied items | Kitchen ticket creation trusts items sent by the client instead of the saved order. | CODE-CONFIRMED | `api/ury_kot_generate.py:563-581` |
| FIN-12 | Medium | Paid-invoice cancel and settle trust client inputs | Paid-invoice cancel and settle trust amounts and inputs sent by the client. | CODE-ADJUSTED | `doctype/ury_order/ury_order.py:2686-2770,2835,2941` |
| KOT-6 | Medium | retry_print_job has no authz/branch check | Print retry has no permission or branch check. | RUNTIME-REPRODUCED | `printing/api.py:12-80` |
| MENU-09 | Medium | Guest endpoints: no rate limit, writes per call | Guest endpoints have no rate limit and write data on every call. | CODE-CONFIRMED | `api/self_ordering.py:68-93,247-288,335-982` |
| MENU-10 | Medium | QR signing secret/staff PIN readable by Cashier | Cashiers can read the QR signing secret and staff PIN. | CODE-CONFIRMED | `doctype/ury_self_ordering_profile/ury_self_ordering_profile.json` |
| MGR-05 | Medium | Quality Review permission query fails open | Quality review permission query fails open, showing records to the wrong users. | CODE-CONFIRMED | `hooks/checklist.py:4-25` |
| ORD-007 | Medium | merge_bills lacks ownership/printed-state gates | Bill merge lacks ownership and printed-state checks. | CODE-CONFIRMED | `ury_pos/api.py:1969-2095` |
| ORD-008 | Medium | Settlement endpoints lack role/branch checks | Settlement endpoints lack role and branch checks. | CODE-CONFIRMED | `doctype/ury_order/ury_order.py:2827-2870,2940-2948` |
| KOT-13 | Low | KDS hygiene and data-leak items | Kitchen screen has small hygiene and data-leak issues. | CODE-CONFIRMED | `api/ury_kot_display.py:371,375,392,110-112` |
| MENU-11 | Low | Table QR token static, no expiry | Table QR tokens are static and never expire. | CODE-CONFIRMED | `api/self_ordering.py:111-132` |
| MGR-08 | Low | Guest site-name leak, no PIN limit | Guest endpoint leaks the site name and has no PIN attempt limit. | CODE-CONFIRMED | `api/ury_kot_display.py:110; api/self_ordering.py:380` |
| MGR-10 | Low | Chain-level reporting permission-light | Chain-level reporting has weak permission checks. | UNVERIFIABLE | `api/chairman_tools.py:273-294` |
| ORD-013 | Low | sync_branch_table_occupancy unauthenticated, global | Table occupancy sync is unauthenticated and global. | CODE-ADJUSTED | `api/table_reservation.py:638-727` |

### Controls & approvals missing (10)

| ID | Severity | Problem | What goes wrong | Evidence | Where |
|---|---|---|---|---|---|
| MGR-03 | Blocker | Discounts uncapped, no approval or reason | Discounts have no cap, no manager approval and no reason recorded. | RUNTIME-REPRODUCED | `doctype/ury_order/ury_order.py:2773-2776` |
| KCON-03 | High | Paid invoices can be cancelled without refund | A paid invoice can be cancelled with no state check, approval or refund. | RUNTIME-REPRODUCED | `doctype/ury_order/ury_order.py:2686-2776` |
| FIN-09 | Medium | Closing allows open drafts, no variance gate | Shift can close with open drafts and no variance check. | CODE-CONFIRMED | `hooks/ury_pos_closing_entry.py (no draft check)` |
| FIN-10 | Medium | Discount cap only when staff policy matches | Discount cap applies only when the staff discount policy matches. | CODE-ADJUSTED | `doctype/ury_order/ury_order.py:2776-2820; hooks/ury_pos_invoice.py:284-285` |
| KOT-12 | Medium | Cancellation services trust caller-supplied actor | Cancellation services trust a caller-supplied actor, weakening the audit trail. | CODE-ADJUSTED | `api/ury_kot_cancellation_service.py:282,334,408,576` |
| MGR-06 | Medium | Audit trail (track_changes) missing on controls | Manager control settings have no change history. | CODE-CONFIRMED | `doctype/staff_discount_policy etc. *.json` |
| ORD-009 | Medium | cancel_order lacks ownership/state gate | Cancelling an order has no ownership or state check. | CODE-CONFIRMED | `doctype/ury_order/ury_order.py:2686-2776` |
| PROC-07 | Medium | Stock count gate accepts any SR | Stock count gate accepts any stock reconciliation, not the required one. | CODE-CONFIRMED | `utils/stock_count_gate.py:~25-75` |
| PROC-10 | Medium | No approval/value cap on corrections and POs | No approval or value cap on stock corrections and purchase orders. | CODE-CONFIRMED | `doctype/stock_correction/stock_correction.json:~333-351` |
| PROD-06 | Medium | Wastage approval gaps and bypass | Wastage approval has gaps and can be bypassed. | CODE-CONFIRMED | `api/ury_wastage.py:36-40,146-151; doctype/ury_wastage/ury_wastage.py:41-52` |

### Workflow / flow breaks (9)

| ID | Severity | Problem | What goes wrong | Evidence | Where |
|---|---|---|---|---|---|
| DEEP-VOID | Blocker | Unpaid order cannot be voided | An unpaid order cannot be voided; the system rejects the cancel with a payment error. | RUNTIME-REPRODUCED | `doctype/ury_order/ury_order.py:2762-2766` |
| TEST-02 | Blocker | Wastage lookups read removed wasted_qty column | Wastage screens read a removed column and fail, blocking wastage capture and approval. | RUNTIME-REPRODUCED | `api/ury_wastage.py:217-222 (+api/ury_issue_authorization.py:199)` |
| FIN-06 | High | Multi-cashier mode: Sub Closing never consolidates | In multi-cashier mode the sub-closing never consolidates, so those sales never reach accounts. | CODE-CONFIRMED | `ury_pos/api.py:729; hooks/ury_pos_closing_entry.py:147` |
| MENU-03 | High | Guest self-order calls auth-only availability | Guest self-order calls an availability endpoint that needs login, so it fails for guests. | RUNTIME-REPRODUCED | `self-order/src/hooks/useOrderingSession.ts:259-270; api/ury_availability.py:288` |
| TEST-01 | High | Before-5am cutoff flags current session overdue | Before the 5am cutoff the current session is wrongly flagged overdue. | RUNTIME-REPRODUCED | `ury_pos/api.py:1183-1198` |
| CLOSE-02 | Medium | Shift close fails repeatedly when sales continue | Shift close fails repeatedly if sales happen between draft and submit. | RUNTIME-REPRODUCED | `hooks/ury_pos_closing_entry.py; pos/src/components/POSClosingDialog.tsx` |
| KOT-3 | Medium | Only managers can acknowledge cancelled KOT | Only managers can acknowledge a cancelled ticket, so the kitchen cannot clear it. | CODE-CONFIRMED | `api/ury_kot_display.py:69-76` |
| MGR-07 | Medium | getBranch returns first Branch row only | Multi-branch users only get their first branch. | CODE-CONFIRMED | `ury_pos/api.py:93-107` |
| PROD-08 | Medium | Stuck posting intents can block closing | Stuck stock-posting intents can block shift closing. | CODE-ADJUSTED | `api/ury_fulfilment_posting_service.py:1727-1750` |

### UX & operator experience (8)

| ID | Severity | Problem | What goes wrong | Evidence | Where |
|---|---|---|---|---|---|
| KOT-1 | High | Partial cancel hides whole original KOT | Cancelling part of an order hides the whole original ticket on the kitchen screen. | CODE-CONFIRMED | `api/ury_kot_display.py:164-190,302` |
| KOT-11 | Medium | KDS drops KOTs older than 3 hours | Kitchen screen silently drops tickets older than three hours. | CODE-CONFIRMED | `api/ury_kot_display.py:193,208-219` |
| KOT-5 | Medium | Failed KOT print invisible to floor | A failed kitchen ticket print is invisible to floor staff. | RUNTIME-REPRODUCED | `doctype/ury_kot/ury_kot.py:59-66; printing/kot_print_jobs.py:215-232` |
| KOT-9 | Medium | Unrouted item only toasts, KOT skips it | Unrouted items only show a toast and are silently skipped on the kitchen ticket. | CODE-CONFIRMED | `api/ury_kot_generate.py:312-328; api/ury_kot_routing.py:41-69` |
| FIN-13 | Low | Duplicate make_invoice on submitted bill returns 500 | Paying an already submitted bill returns a raw server error. | CODE-CONFIRMED | `doctype/ury_order/ury_order.py:2832` |
| KCON-04 | Low | Cancel versus pay race gives raw 500 errors | Cancel and pay at the same time give raw server errors instead of clear messages. | RUNTIME-REPRODUCED | `doctype/ury_order/ury_order.py (cancel_order, set_paid_amount)` |
| PAY-ERR-01 | Low | make_invoice wrong table/invoice gives 500 | Paying with a mismatched table or invoice gives a raw server error. | RUNTIME-REPRODUCED | `doctype/ury_order/ury_order.py (set_paid_amount)` |
| PROD-14 | Low | Stale/contradictory docs may mislead operators | Stale or contradictory documentation may mislead operators. | CODE-ADJUSTED | `api/ury_preproduced_fulfilment_service.py:~309` |

### Missing features (capability gaps) (10)

| ID | Severity | Problem | What goes wrong | Evidence | Where |
|---|---|---|---|---|---|
| FIN-11 | Medium | No refund/cash in-out in cashier app | Cashier app has no refund or cash in/out feature. | CODE-CONFIRMED | `doctype/ury_order/ury_order.py:2686` |
| KOT-7 | Medium | KDS lacks preparing step; partial-serve failure | Kitchen screen has no preparing step and partial serve can fail. | CODE-CONFIRMED | `mosaic/src/components/kot.vue:477-512; api/ury_kot_display.py:9-32` |
| KOT-8 | Medium | Reprint rebuilds whole invoice, not KOT | Reprint rebuilds the whole invoice instead of just the kitchen ticket. | RUNTIME-REPRODUCED | `api/ury_kot_reprint.py:91-123` |
| ORD-011 | Medium | Delivery has no lifecycle | Delivery orders have no lifecycle or tracking. | CODE-CONFIRMED | `(absence) api/, doctype/` |
| PROC-09 | Medium | No purchase UOM/packet handling or par levels | No purchase unit or par-level handling when raising purchase requests. | CODE-ADJUSTED | `api/ury_production_plan_material_request.py:347,399,500,520` |
| PROD-12 | Medium | No batch/expiry traceability in production-to-sale | No batch or expiry traceability from production to sale. | CODE-CONFIRMED | `(absence) api/ury_fulfilment_posting_service.py etc.` |
| MENU-15 | Low | Per-item tax not handled in self-order path | Per-item tax is not handled in the self-order path. | UNVERIFIABLE | `doctype/ury_order/ury_order.py:1085-1121` |
| ORD-014 | Low | No offline/network resilience in captain app | Captain app has no offline or network resilience. | CODE-CONFIRMED | `pos/src/captain/pages/CaptainOrder.tsx:255-266` |
| PROC-11 | Low | Goods-in QC controls absent in URY | No goods-in quality control checks in URY. | CODE-CONFIRMED | `(absence) Quality Inspection not in URY code` |
| PROD-11 | Low | No auto write-off for cancelled cooked dishes | No automatic write-off for cancelled cooked dishes. | CODE-CONFIRMED | `api/ury_kot_cancellation_service.py:~600-630` |

### Feature disconnects / integration gaps (5)

| ID | Severity | Problem | What goes wrong | Evidence | Where |
|---|---|---|---|---|---|
| MENU-12 | High | Payment terminal is a stub, no callback | The payment terminal integration is a stub with no real callback. | CODE-CONFIRMED | `api/payment_terminal.py:1-173` |
| PROC-04 | High | Stock Movement/Issue Authorization shadow ledgers | Stock movement and issue authorization keep separate shadow ledgers not tied to ERPNext stock. | CODE-CONFIRMED | `api/ury_stock_service.py:1-10` |
| PROD-04 | Medium | Manufacture-requires-Work-Order is dead code | The rule requiring a work order before manufacture is dead code. | RUNTIME-REPRODUCED | `api/ury_manufacture_enforcement.py:92-93` |
| PROD-09 | Medium | Cost variance feature never yields a variance | The cost variance feature never produces a variance. | CODE-CONFIRMED | `api/ury_cost_variance_attribution.py:203-213,224-226` |
| PROD-13 | Low | Actual yield never affects stock or cost | Actual yield never affects stock or cost. | CODE-CONFIRMED | `hooks/ury_bom.py:7-47` |

### Reliability, jobs & configuration (11)

| ID | Severity | Problem | What goes wrong | Evidence | Where |
|---|---|---|---|---|---|
| PROC-01 | High | Stock Correction retry condition always true | Stock correction retry condition is always true, so retries misbehave. | RUNTIME-REPRODUCED | `doctype/stock_correction/stock_correction.py:~245` |
| DEEP-04 | Medium | Yesterday reports ignore timezone/business day | Yesterday reports ignore timezone and business day, so figures may be off. | UNVERIFIABLE | `report/sales_insights_yesterday/sales_insights_yesterday.py:14` |
| DEEP-05 | Medium | Client Script fixture unfiltered; migrate overwrites | Client Script fixtures are unfiltered, so migrate can overwrite site customisations. | UNVERIFIABLE | `hooks.py:811 (807-810,825-826)` |
| PROC-05 | Medium | Stock service concurrency/input handling gaps | Stock service has concurrency and input handling gaps. | CODE-CONFIRMED | `api/ury_stock_service.py:66-80,194-196` |
| TEST-03 | Medium | Closing-gate tests stale after pos_invoices rename | Closing-gate tests are stale after a field rename. | CODE-CONFIRMED | `hooks/ury_pos_closing_reconciliation.py:193` |
| TEST-04 | Medium | Posting/wastage unit tests mock outdated APIs | Posting and wastage tests mock outdated interfaces. | CODE-CONFIRMED | `api/ury_fulfilment_posting_service.py:469-473` |
| CLOSE-03 | Low | Closing needs active scheduler for 10+ invoices | Closing with ten or more invoices needs the scheduler running, else it fails. | RUNTIME-REPRODUCED | `hooks/ury_pos_closing_entry.py` |
| DEEP-06 | Low | f-string SQL in patches and a report | Some patches and a report build SQL with string formatting. | UNVERIFIABLE | `patches/v3_0/repair_waiter_user_values.py:16,23` |
| MGR-09 | Low | Scheduler job failure handling uneven | Scheduled report job failures are handled unevenly. | CODE-CONFIRMED | `chairman_jobs.py:35-55,~98` |
| PROC-12 | Low | Reservation lifecycle depends on single hook | Reservation lifecycle depends on a single hook. | CODE-CONFIRMED | `api/ury_reservation_service.py:1556-1559,~1790-1835` |
| TEST-05 | Low | e2e P0/P1 test setUp fixture ordering | End-to-end test fixtures are set up in the wrong order. | CODE-CONFIRMED | `ury_pos/test_e2e_p0_p1_flow.py:56,228` |
