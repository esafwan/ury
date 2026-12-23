"""Read-only audit runtime probes, wave 3 deep (disposable bench only)."""

import json

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt, nowdate

from ury.ury.doctype.ury_order import ury_order as uo
from ury.ury.report_api import day_close, financial, sales
from ury.ury.tests import test_audit_runtime_probe as W1
from ury.ury.tests.factories import make_branch

CO, BR, PROFILE, CUST, STAFF, MENU = W1.CO, W1.BR, W1.PROFILE, W1.CUST, W1.STAFF, W1.MENU
_q, _p = W1._q, W1._p
BR_B = "_Audit Probe Branch B"
MGR_A = "audit_mgr_a_only@example.com"
TAXT = "_Audit 5pct Incl"


class TestAuditRuntimeProbeDeep(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        frappe.set_user("Administrator")
        for r in ("URY Cashier", "URY Manager"):
            if not frappe.db.exists("Role", r):
                frappe.get_doc({"doctype": "Role", "role_name": r}).insert(ignore_permissions=True)
        W1.TestAuditRuntimeProbe._fixtures.__func__(cls)
        frappe.set_user("Administrator")
        W1._user(MGR_A, ["URY Manager"])
        br = frappe.get_doc("Branch", BR)
        if not any(u.user == MGR_A for u in br.user):
            br.append("user", {"user": MGR_A})
            br.save(ignore_permissions=True)
        make_branch(branch=BR_B)
        frappe.db.set_value("Branch", BR_B, "company", CO)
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

    # D1
    def test_d1_cross_branch_report_api(self):
        r = self._sync([W1._q("_AUDIT-A", 2)], table="_Audit T1")
        inv = r["name"]
        frappe.set_user("Administrator")
        # seed branch B sale: re-home a submitted-looking invoice to B (direct DB, disposable site)
        frappe.db.set_value("POS Invoice", inv, {"branch": BR_B, "docstatus": 1, "status": "Paid"})
        d = frappe.db.get_value("POS Invoice", inv, ["posting_date", "grand_total", "branch"], as_dict=True)
        _p("D1 seeded invoice", inv, d, "mgr roles", frappe.get_roles(MGR_A),
           "mgr branches", frappe.get_all("URY User", filters={"user": MGR_A}, pluck="parent"))
        frappe.set_user(MGR_A)
        results = {}
        calls = {
            "sales.get_today_sales": lambda: sales.get_today_sales(branch=BR_B, date=str(d.posting_date)),
            "sales.get_daywise_sales": lambda: sales.get_daywise_sales(str(d.posting_date), str(d.posting_date), branch=BR_B),
            "sales.get_daywise_invoices": lambda: sales.get_daywise_invoices(str(d.posting_date), str(d.posting_date), branch=BR_B),
            "financial.get_daily_pnl": lambda: financial.get_daily_pnl(str(d.posting_date), BR_B),
        }
        for k, fn in calls.items():
            try:
                results[k] = ("OK", json.dumps(fn(), default=str)[:400])
            except frappe.PermissionError as e:
                results[k] = ("PermissionError", str(e)[:100])
            except Exception as e:
                results[k] = ("OTHER", repr(e)[:200])
        for k, v in results.items():
            _p("D1", k, v)
        frappe.set_user("Administrator")
        frappe.db.set_value("POS Invoice", inv, {"docstatus": 0})
        leaks = [k for k, v in results.items() if v[0] == "OK"]
        self.assertEqual(leaks, [], "branch-A-only URY Manager read branch B data (DEEP-01)")

    # D2
    def test_d2_unrelated_work_order_in_checklist(self):
        frappe.set_user("Administrator")
        item = "_AUDIT-A"
        wo = frappe.new_doc("Work Order")
        wo.update({"company": CO, "production_item": item, "qty": 1, "status": "Not Started",
                   "docstatus": 1, "name": "_AUDIT-WO-0001"})
        wo.flags.name_set = True
        try:
            wo.db_insert()
            base = frappe.db.count("Work Order", {"docstatus": 1, "status": ["not in", ["Completed", "Stopped", "Cancelled"]]})
            res = day_close.get_close_day_checklist(BR, nowdate())
            up = [i for i in res["items"] if i["key"] == "unposted_production"][0] if isinstance(res, dict) and "items" in res else res
            _p("D2 open WOs company-wide", base, "checklist item", up)
            self.assertEqual(up["count"], 0, "unrelated-branch open Work Order counted/blocking in branch checklist (DEEP-02)")
        finally:
            frappe.db.delete("Work Order", {"name": "_AUDIT-WO-0001"})

    # D3
    def test_d3_cancel_unpaid_draft(self):
        res = {}
        def attempt(tag, table, printed, partial):
            frappe.set_user("Administrator")
            frappe.db.set_value("POS Profile", PROFILE, "allow_partial_payment", partial)
            frappe.set_user(STAFF)
            r = self._sync([_q("_AUDIT-A", 1)], table=table)
            inv = r["name"]
            if printed:
                frappe.db.set_value("POS Invoice", inv, "invoice_printed", 1)
            frappe.db.savepoint(tag)
            err = None
            try:
                uo.cancel_order(inv, "audit")
            except Exception as e:
                err = repr(e)[:200]
            ds = frappe.db.get_value("POS Invoice", inv, "docstatus")
            res[tag] = (err, ds)
            _p("D3", tag, "printed", printed, "allow_partial", partial, "err", err, "docstatus", ds,
               "occupied", self._occ(table))
        try:
            attempt("unprinted_partial0", "_Audit T1", 0, 0)
            attempt("unprinted_partial1", "_Audit T2", 0, 1)
            attempt("printed_partial0", "_Audit T3", 1, 0)
            attempt("printed_partial1", "_Audit T4", 1, 1)
        finally:
            frappe.set_user("Administrator")
            frappe.db.set_value("POS Profile", PROFILE, "allow_partial_payment", 0)
        _p("D3 summary", res)
        self.assertIsNone(res["unprinted_partial0"][0], "cancel_order fails on unpaid draft with default profile")
        self.assertIsNone(res["printed_partial0"][0], "cancel_order fails on printed unpaid draft")

    # D4
    def test_d4_midshift_price_change(self):
        r = self._sync([_q("_AUDIT-A", 1)], table="_Audit T1")
        inv = r["name"]
        frappe.set_user("Administrator")
        pl = frappe.db.get_value("Price List", {"restaurant_menu": MENU, "enabled": 1})
        ips = frappe.get_all("Item Price", filters={"item_code": "_AUDIT-A", "price_list": pl}, pluck="name")
        _p("D4 price list", pl, "item prices", ips)
        for n in ips:
            frappe.db.set_value("Item Price", n, "price_list_rate", 120)
        frappe.set_user(STAFF)
        r2 = self._sync([_q("_AUDIT-A", 1), _q("_AUDIT-B", 1)], table="_Audit T1", invoice=inv, last=inv)
        d = frappe.get_doc("POS Invoice", inv)
        rows = [(i.item_code, i.qty, i.rate, i.price_list_rate) for i in d.items]
        _p("D4 rows after add B", rows, "grand", d.grand_total, "KOTs", self._kots(inv))
        a = [x for x in rows if x[0] == "_AUDIT-A"][0]
        frappe.set_user("Administrator")
        for n in ips:
            frappe.db.set_value("Item Price", n, "price_list_rate", 100)
        self.assertEqual(flt(a[2]), 100, "fired item silently re-rated after mid-shift price change (D4)")

    # D5
    def test_d5_tax_inclusive_discount(self):
        frappe.set_user("Administrator")
        acct = frappe.db.get_value("Account", {"company": CO, "account_type": "Tax", "is_group": 0}, "name")
        if not frappe.db.exists("Sales Taxes and Charges Template", {"title": TAXT, "company": CO}):
            t = frappe.get_doc({"doctype": "Sales Taxes and Charges Template", "title": TAXT, "company": CO,
                                "is_default": 0, "taxes": [{"charge_type": "On Net Total", "account_head": acct,
                                "description": "GST 5% incl", "rate": 5, "included_in_print_rate": 1}]})
            t.insert(ignore_permissions=True)
        tname = frappe.db.get_value("Sales Taxes and Charges Template", {"title": TAXT, "company": CO})
        if not frappe.db.exists("Item", "_AUDIT-D"):
            frappe.get_doc({"doctype": "Item", "item_code": "_AUDIT-D", "item_name": "_AUDIT-D",
                            "item_group": W1.IGROUP, "stock_uom": "Nos", "is_stock_item": 0}).insert(ignore_permissions=True)
        menu = frappe.get_doc("URY Menu", MENU)
        if not any(i.item == "_AUDIT-D" for i in menu.items):
            menu.append("items", {"item": "_AUDIT-D", "rate": 105})
            menu.save(ignore_permissions=True)
        pl = frappe.db.get_value("Price List", {"restaurant_menu": MENU, "enabled": 1})
        ip = frappe.db.get_value("Item Price", {"item_code": "_AUDIT-D", "price_list": pl})
        if ip:
            frappe.db.set_value("Item Price", ip, "price_list_rate", 105)
        else:
            frappe.get_doc({"doctype": "Item Price", "item_code": "_AUDIT-D", "price_list": pl,
                            "price_list_rate": 105, "selling": 1}).insert(ignore_permissions=True)
        frappe.db.set_value("Branch", BR, "custom_default_tax_template", tname)
        frappe.set_user(STAFF)
        try:
            r = self._sync([_q("_AUDIT-D", 3)], table="_Audit T5")
            inv = r["name"]
            frappe.db.set_value("POS Invoice", inv, "invoice_printed", 1)
            d0 = frappe.get_doc("POS Invoice", inv)
            _p("D5 before discount: net", d0.net_total, "taxes", d0.total_taxes_and_charges, "grand", d0.grand_total,
               "tpl", d0.taxes_and_charges)
            tot = flt(d0.grand_total)
            uo.make_invoice(CUST, [{"mode_of_payment": "Cash", "amount": tot}], STAFF, PROFILE, STAFF,
                            additionalDiscount=10, table="_Audit T5", invoice=inv, submit_invoice=0)
            d = frappe.get_doc("POS Invoice", inv)
            _p("D5 after 10%: net_total", d.net_total, "total_taxes", d.total_taxes_and_charges, "grand", d.grand_total,
               "rounded", d.rounded_total, "rounding_adj", d.rounding_adjustment, "disc_amt", d.discount_amount,
               "apply_on", d.apply_discount_on, "tax rows", [(t.rate, t.tax_amount, t.included_in_print_rate) for t in d.taxes])
            # Expected: rate 105 incl 5% -> net 100/unit: net 300, tax 15, grand 315.
            # POS default apply_discount_on=Grand Total: 10% of 315 = 31.5 -> grand 283.5, net 270, tax 13.5,
            # rounded_total 284 (rounding_adjustment +0.5).
            self.assertEqual(
                (flt(d0.net_total), flt(d0.total_taxes_and_charges), flt(d0.grand_total)), (300, 15, 315))
            self.assertEqual((flt(d.net_total), flt(d.total_taxes_and_charges), flt(d.grand_total),
                              flt(d.rounded_total), flt(d.rounding_adjustment)), (270, 13.5, 283.5, 284, 0.5))
        finally:
            frappe.set_user("Administrator")
            frappe.db.set_value("Branch", BR, "custom_default_tax_template", None)
