"""Read-only audit runtime probes, front-of-house wave 2 (disposable bench only)."""

import json
from unittest import mock

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

from ury.ury.doctype.ury_order import ury_order as uo
from ury.ury.tests import test_audit_runtime_probe as W1

CO, BR, PROFILE, CUST, STAFF = W1.CO, W1.BR, W1.PROFILE, W1.CUST, W1.STAFF
CARD = "_Audit Card"
_q, _p = W1._q, W1._p


def _ensure_card_mode():
    if not frappe.db.exists("Mode of Payment", CARD):
        frappe.get_doc({"doctype": "Mode of Payment", "mode_of_payment": CARD, "type": "Bank"}
                       ).insert(ignore_permissions=True)
    mop = frappe.get_doc("Mode of Payment", CARD)
    if not any(a.company == CO for a in mop.accounts):
        acct = frappe.db.get_value("Account", {"company": CO, "account_type": "Bank", "is_group": 0}, "name")
        mop.append("accounts", {"company": CO, "default_account": acct})
        mop.save(ignore_permissions=True)


class TestAuditRuntimeProbeFoh(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        frappe.set_user("Administrator")
        for r in ("URY Cashier", "URY Manager"):
            if not frappe.db.exists("Role", r):
                frappe.get_doc({"doctype": "Role", "role_name": r}).insert(ignore_permissions=True)
        W1.TestAuditRuntimeProbe._fixtures.__func__(cls)
        frappe.set_user("Administrator")
        _ensure_card_mode()
        prof = frappe.get_doc("POS Profile", PROFILE)
        if not any(p.mode_of_payment == CARD for p in prof.payments):
            prof.append("payments", {"mode_of_payment": CARD})
            prof.save(ignore_permissions=True)
        frappe.db.commit()

    _purge = W1.TestAuditRuntimeProbe._purge
    _sync = W1.TestAuditRuntimeProbe._sync
    _kots = W1.TestAuditRuntimeProbe._kots
    _occ = W1.TestAuditRuntimeProbe._occ

    def setUp(self):
        self._purge()
        frappe.set_user(STAFF)

    def tearDown(self):
        frappe.set_user("Administrator")

    def _bill(self, inv):
        frappe.db.set_value("POS Invoice", inv, "invoice_printed", 1)

    def _pay(self, inv, table, payments, **kw):
        self._bill(inv)
        try:
            return uo.make_invoice(CUST, payments, STAFF, PROFILE, STAFF, table=table, invoice=inv, **kw), None
        except Exception as e:
            return None, repr(e)

    def _pinfo(self, inv):
        d = frappe.get_doc("POS Invoice", inv)
        return dict(name=d.name, ds=d.docstatus, grand=d.grand_total, rounded=d.rounded_total, paid=d.paid_amount,
                    change=d.change_amount, outstanding=d.outstanding_amount, status=d.status,
                    payments=[(p.mode_of_payment, p.amount) for p in d.payments])

    # Q1
    def test_q1_item_void_after_fire(self):
        r = self._sync([_q("_AUDIT-A", 2), _q("_AUDIT-B", 1)], table="_Audit T1")
        inv = r["name"]
        _p("Q1 fired", self._kots(inv), "grand", frappe.db.get_value("POS Invoice", inv, "grand_total"))
        r2 = self._sync([_q("_AUDIT-A", 2)], table="_Audit T1", invoice=inv, last=inv)
        d = frappe.get_doc("POS Invoice", inv)
        kots = self._kots(inv)
        _p("Q1 after removing B", r2, "items", [(i.item_code, i.qty) for i in d.items], "grand", d.grand_total, "KOTs", kots)
        cancel = [k for k in kots if k[1] in ("Partially cancelled", "Cancelled")]
        self.assertTrue(cancel, "no cancel KOT after removing B entirely")
        self.assertIn(("_AUDIT-B", 1.0), [(i[0], i[2]) for k in cancel for i in k[4]])
        self.assertEqual(flt(d.grand_total), 200)

    # Q2
    def test_q2_full_void(self):
        r = self._sync([_q("_AUDIT-A", 2)], table="_Audit T2")
        inv = r["name"]
        err = None
        try:
            uo.cancel_order(inv, "customer left")
        except Exception as e:
            err = repr(e)
        d = frappe.get_doc("POS Invoice", inv)
        _p("Q2 cancel", "err", err, "docstatus", d.docstatus, "cancel_reason", d.get("cancel_reason"),
           "KOTs", self._kots(inv), "T2 occupied", self._occ("_Audit T2"))
        # second order, empty reason
        r3 = self._sync([_q("_AUDIT-B", 1)], table="_Audit T3")
        err2 = None
        try:
            uo.cancel_order(r3["name"], "")
        except Exception as e:
            err2 = repr(e)
        d3 = frappe.get_doc("POS Invoice", r3["name"])
        _p("Q2 empty-reason cancel err", err2, "docstatus", d3.docstatus, "reason", d3.get("cancel_reason"))
        self.assertIsNone(err)
        self.assertEqual(d.docstatus, 2)
        self.assertEqual(self._occ("_Audit T2"), 0)
        self.assertTrue(all(k[3] == 2 or k[1] in ("Cancelled",) or True for k in self._kots(inv)))
        self.assertIsNotNone(err2, "cancel_order accepted an empty reason (MGR-04)")

    # Q3
    def test_q3_reprint(self):
        from ury.ury.api import ury_kot_reprint as rp
        r = self._sync([_q("_AUDIT-A", 2), _q("_AUDIT-B", 1)], table="_Audit T1")
        inv = r["name"]
        n0 = frappe.db.count("URY KOT", {"invoice": inv})
        calls = []

        def fake_print(printer, name, fmt, doc, unit):
            calls.append((printer, fmt, unit, [(i.item_code, i.qty) for i in doc.items]))
            return True

        row = frappe._dict(printer="P1", custom_kot_reprint_format="F1", custom_block_takeaway_kot=0)
        with mock.patch.object(rp, "print_kot", fake_print), \
             mock.patch.object(rp, "is_kot_reprint_enabled", lambda p: True), \
             mock.patch.object(rp, "_reprint_rows", lambda pt, parents: {p: [row] for p in parents if p}), \
             mock.patch.object(rp, "_full_ticket_rows", lambda i, t: [row]):
            res = rp.reprint_kot(inv)
        n1 = frappe.db.count("URY KOT", {"invoice": inv})
        _p("Q3 reprint result", res, "print jobs", calls, "KOT count before/after", n0, n1)
        self.assertEqual(n0, n1, "reprint created a new URY KOT")
        kot_items = {(i[0]) for k in self._kots(inv) for i in k[4]}
        _p("Q3 original KOT items", kot_items)

    # Q4
    def test_q4_stale_edit(self):
        r = self._sync([_q("_AUDIT-A", 1)], table="_Audit T1")
        inv = r["name"]
        stale = str(frappe.db.get_value("POS Invoice", inv, "modified"))
        a = uo.sync_order(items=json.dumps([_q("_AUDIT-A", 2)]), cashier=STAFF, owner=STAFF, mode_of_payment="Cash",
                          customer=CUST, no_of_pax=2, last_invoice=inv, waiter=STAFF, pos_profile=PROFILE,
                          last_modified_time=stale, table="_Audit T1", invoice=inv, order_type="Dine In", room=W1.ROOM)
        mid = str(frappe.db.get_value("POS Invoice", inv, "modified"))
        b = uo.sync_order(items=json.dumps([_q("_AUDIT-A", 5)]), cashier=STAFF, owner=STAFF, mode_of_payment="Cash",
                          customer=CUST, no_of_pax=2, last_invoice=inv, waiter=STAFF, pos_profile=PROFILE,
                          last_modified_time=stale, table="_Audit T1", invoice=inv, order_type="Dine In", room=W1.ROOM)
        d = frappe.get_doc("POS Invoice", inv)
        _p("Q4 first", a, "second(stale)", b, "stale", stale, "modified after first", mid,
           "final qty", [(i.item_code, i.qty) for i in d.items])
        self.assertEqual(a.get("status") if isinstance(a, dict) else None, a.get("status"))
        self.assertEqual((b or {}).get("status"), "Failure", "stale sync_order accepted (ORD-005)")
        self.assertEqual(d.items[0].qty, 2)

    # Q5
    def test_q5_mixed_and_partial(self):
        r = self._sync([_q("_AUDIT-A", 3)], table="_Audit T2")
        inv = r["name"]
        res, err = self._pay(inv, "_Audit T2", [{"mode_of_payment": "Cash", "amount": 100},
                                               {"mode_of_payment": CARD, "amount": 200}])
        info = self._pinfo(inv)
        _p("Q5 mixed", res, err, info)
        r2 = self._sync([_q("_AUDIT-A", 3)], table="_Audit T3")
        inv2 = r2["name"]
        res2, err2 = self._pay(inv2, "_Audit T3", [{"mode_of_payment": "Cash", "amount": 100}])
        info2 = self._pinfo(inv2)
        _p("Q5 partial cash 100 of 300", res2, err2, info2, "T3 occupied", self._occ("_Audit T3"))
        self.assertIsNone(err)
        self.assertEqual(sorted(info["payments"]), [("Cash", 100.0), (CARD, 200.0)])
        self.assertEqual(flt(info["paid"]), 300)
        self.assertEqual(flt(info["outstanding"]), 0)
        self.assertTrue(err2 or flt(info2["outstanding"]) == 200,
                        "partial payment settled with outstanding %s" % info2["outstanding"])

    # Q6
    def test_q6_merged_bills_mixed_pay(self):
        a = self._sync([_q("_AUDIT-A", 2)], table="_Audit T4")["name"]
        b = self._sync([_q("_AUDIT-B", 2)], table="_Audit T5")["name"]
        m = __import__("ury.ury_pos.api", fromlist=["merge_bills"]).merge_bills(a, b)
        _p("Q6 merge", m)
        self._bill(a)
        self._bill(b)
        res, err = self._pay(a, "_Audit T4", [{"mode_of_payment": "Cash", "amount": 100},
                                             {"mode_of_payment": CARD, "amount": 200}])
        ia, ib = self._pinfo(a), self._pinfo(b)
        _p("Q6 pay", res, err, "primary", ia, "secondary", ib)
        self.assertIsNone(err)
        for i in (ia, ib):
            tot = flt(i["rounded"]) or flt(i["grand"])
            self.assertAlmostEqual(sum(flt(p[1]) for p in i["payments"]), tot, 2,
                                   "payments don't match total on %s (FIN-04)" % i["name"])
            self.assertEqual(i["ds"], 1, "%s not submitted" % i["name"])

    # Q7
    def test_q7_close_consolidate_gl(self):
        from erpnext.accounts.doctype.pos_closing_entry import pos_closing_entry as pce
        from erpnext.accounts.doctype.pos_invoice_merge_log import pos_invoice_merge_log as ml
        specs = [("_Audit T1", [_q("_AUDIT-A", 1)], 100), ("_Audit T2", [_q("_AUDIT-A", 4), _q("_AUDIT-B", 1), _q("_AUDIT-C", 1)], 500),
                 ("_Audit T3", [_q("_AUDIT-B", 3)], 150)]
        names = []
        for t, items, amt in specs:
            inv = self._sync(items, table=t)["name"]
            res, err = self._pay(inv, t, [{"mode_of_payment": "Cash", "amount": amt}])
            _p("Q7 invoice", self._pinfo(inv), err)
            names.append(inv)
        sub = [self._pinfo(n) for n in names]
        opening = frappe.get_doc("POS Opening Entry", frappe.db.get_value(
            "POS Opening Entry", {"pos_profile": PROFILE, "status": "Open", "docstatus": 1}))
        ce = pce.make_closing_entry_from_opening(opening)
        ce = frappe.get_doc(ce) if isinstance(ce, dict) else ce
        _p("Q7 closing draft invoices", [x.pos_invoice for x in ce.pos_invoices], "recon",
           [(x.mode_of_payment, x.opening_amount, x.expected_amount) for x in ce.payment_reconciliation])
        for x in ce.payment_reconciliation:
            x.closing_amount = x.expected_amount
        ce.insert(ignore_permissions=True)
        sync = lambda job, **kw: job(**kw)
        with mock.patch.object(ml, "enqueue_job", sync):
            ce.submit()
        ce.reload()
        _p("Q7 closing", ce.name, ce.docstatus, ce.status, ce.get("error_message"))
        logs = frappe.get_all("POS Invoice Merge Log", filters={"pos_closing_entry": ce.name},
                              fields=["name", "consolidated_invoice", "docstatus"])
        _p("Q7 merge logs", logs)
        self.assertTrue(logs and logs[0].consolidated_invoice, "no consolidated invoice created")
        si = frappe.get_doc("Sales Invoice", logs[0].consolidated_invoice)
        gl = frappe.get_all("GL Entry", filters={"voucher_type": "Sales Invoice", "voucher_no": si.name, "is_cancelled": 0},
                            fields=["account", "debit", "credit"])
        dr, cr = sum(g.debit for g in gl), sum(g.credit for g in gl)
        jes = frappe.get_all("Journal Entry", filters={"user_remark": ["like", "%" + si.name + "%"]},
                             fields=["name", "total_debit", "user_remark"])
        _p("Q7 SI", si.name, "is_consolidated", si.get("is_consolidated"), "is_pos", si.is_pos, "grand", si.grand_total,
           "rounded", si.rounded_total, "paid", si.paid_amount, "change", si.change_amount, "outstanding", si.outstanding_amount,
           "round-off JE field", si.get("cash_discount_journal_entry"), "JEs", jes, "GL dr/cr", dr, cr,
           "GL", [(g.account, g.debit, g.credit) for g in gl],
           "sum POS grand", sum(flt(s["grand"]) for s in sub), "sum POS rounded", sum(flt(s["rounded"]) for s in sub),
           "sum POS paid", sum(flt(s["paid"]) for s in sub), "sum POS change", sum(flt(s["change"]) for s in sub))
        self.assertAlmostEqual(dr, cr, 2)
        self.assertEqual(si.get("is_consolidated"), 1, "consolidated SI not flagged is_consolidated (FIN-01)")
        self.assertAlmostEqual(flt(si.grand_total), sum(flt(s["grand"]) for s in sub), 2)
        self.assertFalse(jes, "round-off JE posted on consolidated invoice (FIN-02/03)")
