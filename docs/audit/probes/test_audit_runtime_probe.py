"""Read-only audit runtime probes (disposable bench only)."""

import json

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.permissions import add_permission, update_permission_property
from frappe.utils import flt

from ury.ury.doctype.ury_order import ury_order as uo
from ury.ury.tests.factories import make_branch

CO = "_Test Company"
BR = "_Audit Probe Branch"
ROOM = "_Audit Probe Room"
PROFILE = "_Audit Probe POS Profile"
MENU = "_Audit Probe Menu"
PLIST = MENU
IGROUP = "_Audit Probe Dishes"
UNIT = "_Audit Probe Unit"
DEPT = "_Audit Probe Dept"
STAFF = "audit_staff@example.com"
CASHIER = "audit_cashier_only@example.com"
CUST = "_Audit Probe Customer"
PRICES = {"_AUDIT-A": 100, "_AUDIT-B": 50, "_AUDIT-C": 30}


def _p(*a):
    print("PROBE>", *a, flush=True)


def _user(email, roles, in_branch=True):
    if frappe.db.exists("User", email):
        u = frappe.get_doc("User", email)
    else:
        u = frappe.get_doc({"doctype": "User", "email": email, "first_name": email.split("@")[0],
                            "send_welcome_email": 0, "enabled": 1}).insert(ignore_permissions=True)
    for r in roles:
        if r not in frappe.get_roles(email):
            u.add_roles(r)
    return u


def _q(item, qty):
    return {"item": item, "item_name": item, "qty": qty, "comment": ""}


class TestAuditRuntimeProbe(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        frappe.set_user("Administrator")
        for r in ("URY Cashier", "URY Manager"):
            if not frappe.db.exists("Role", r):
                frappe.get_doc({"doctype": "Role", "role_name": r}).insert(ignore_permissions=True)
        cls._fixtures()

    @classmethod
    def _fixtures(cls):
        staff = _user(STAFF, ["URY Manager", "URY Cashier", "System Manager"])
        cashier = _user(CASHIER, ["URY Cashier"])
        for dt, pts in {"POS Opening Entry": ("select", "read", "create", "write", "submit"),
                        "POS Invoice": ("select", "read", "write", "create", "submit", "cancel")}.items():
            if not frappe.db.exists("Custom DocPerm", {"parent": dt, "role": "URY Cashier", "permlevel": 0}):
                add_permission(dt, "URY Cashier", 0)
            for p in pts:
                update_permission_property(dt, "URY Cashier", 0, p, 1)

        if frappe.db.exists("Branch", BR):
            br = frappe.get_doc("Branch", BR)
            br.set("user", [])
            br.append("user", {"user": STAFF})
            br.append("user", {"user": CASHIER})
            br.save(ignore_permissions=True)
        else:
            br = make_branch(branch=BR, user=[{"user": STAFF}, {"user": CASHIER}])

        if not frappe.db.exists("URY Room", ROOM):
            frappe.get_doc({"doctype": "URY Room", "name": ROOM, "branch": BR}).insert(ignore_permissions=True)

        if not frappe.db.exists("Customer", CUST):
            frappe.get_doc({"doctype": "Customer", "customer_name": CUST, "customer_type": "Individual",
                            "customer_group": "Individual", "territory": "All Territories"}
                           ).insert(ignore_permissions=True, ignore_mandatory=True)

        if not frappe.db.exists("Item Group", IGROUP):
            frappe.get_doc({"doctype": "Item Group", "item_group_name": IGROUP,
                            "parent_item_group": "All Item Groups"}).insert(ignore_permissions=True)
        for code in PRICES:
            if not frappe.db.exists("Item", code):
                frappe.get_doc({"doctype": "Item", "item_code": code, "item_name": code, "item_group": IGROUP,
                                "stock_uom": "Nos", "is_stock_item": 0}).insert(ignore_permissions=True)

        if not frappe.db.exists("URY Menu", MENU):
            frappe.get_doc({"doctype": "URY Menu", "name": MENU, "enabled": 1, "branch": BR,
                            "items": [{"item": c, "rate": r} for c, r in PRICES.items()]}
                           ).insert(ignore_permissions=True, ignore_mandatory=True)
        frappe.db.set_value("Branch", BR, {"company": CO, "custom_invoice_series_prefix": "AUDP-",
                                           "custom_active_menu": MENU, "custom_default_room": ROOM})

        wh = frappe.db.get_value("Warehouse", {"company": CO, "is_group": 0}, "name")
        cc = frappe.db.get_value("Cost Center", {"company": CO, "is_group": 0}, "name")
        if not frappe.db.exists("URY Production Department", DEPT):
            frappe.get_doc({"doctype": "URY Production Department", "department_name": DEPT, "enabled": 1,
                            "company": CO, "branch": BR, "department_warehouse": wh, "cost_center": cc}
                           ).insert(ignore_permissions=True)
        dept = frappe.db.exists("URY Production Department", DEPT) or DEPT
        if not frappe.db.exists("URY Production Unit", {"production": UNIT}):
            frappe.get_doc({"doctype": "URY Production Unit", "production": UNIT, "branch": BR,
                            "enabled": 1, "department": dept, "warehouse": wh,
                            "item_groups": [{"item_group": IGROUP}]}).insert(ignore_permissions=True)

        for t in ("T1", "T2", "T3", "T4", "T5"):
            n = f"_Audit {t}"
            if not frappe.db.exists("URY Table", n):
                frappe.get_doc({"doctype": "URY Table", "name": n, "branch": BR, "restaurant_room": ROOM,
                                "no_of_seats": 4}).insert(ignore_permissions=True)

        if frappe.db.exists("POS Profile", PROFILE):
            frappe.delete_doc("POS Profile", PROFILE, ignore_permissions=True, force=1)
        acct = lambda f: frappe.db.get_value("Account", {"company": CO, "is_group": 0, **f}, "name")
        prof = frappe.get_doc({
            "doctype": "POS Profile", "name": PROFILE, "naming_series": "_T-POS Profile-", "company": CO,
            "currency": "INR", "warehouse": wh, "cost_center": cc, "branch": BR,
            "income_account": acct({"account_type": "Income Account"}),
            "expense_account": acct({"account_type": "Cost of Goods Sold"}),
            "write_off_account": acct({"account_name": ["like", "%Write Off%"]}),
            "write_off_cost_center": cc, "write_off_limit": 0, "selling_price_list": PLIST,
            "custom_kot_naming_series": "KOT-URY-", "custom_enable_discount": 1, "remove_items": 1,
            "cash_discount_account": acct({"account_name": ["like", "%Write Off%"]}),
            "transfer_role_permissions": [{"role": "URY Manager"}],
            "role_allowed_for_billing": [{"role": "URY Cashier"}],
            "applicable_for_users": [{"user": STAFF, "default": 1}],
        })
        prof.append("payments", {"mode_of_payment": "Cash", "default": 1})
        prof.insert(ignore_permissions=True)
        cls.profile = prof

        frappe.set_user(STAFF)
        if not frappe.db.exists("POS Opening Entry", {"pos_profile": PROFILE, "status": "Open", "docstatus": 1}):
            e = frappe.new_doc("POS Opening Entry")
            e.pos_profile = PROFILE
            e.user = STAFF
            e.company = CO
            e.period_start_date = frappe.utils.get_datetime()
            e.branch = BR
            e.set("balance_details", [{"mode_of_payment": "Cash"}])
            e.insert(ignore_permissions=True)
            e.submit()
        frappe.set_user("Administrator")
        frappe.db.commit()

    def _purge(self):
        frappe.set_user("Administrator")
        invs = frappe.get_all("POS Invoice", filters={"pos_profile": PROFILE}, pluck="name")
        for k in frappe.get_all("URY KOT", filters={"pos_profile": PROFILE}, pluck="name"):
            frappe.db.delete("URY KOT Items", {"parent": k})
            frappe.db.delete("URY KOT", {"name": k})
        for i in invs:
            for dt in ("POS Invoice Item", "Sales Invoice Payment", "Sales Taxes and Charges"):
                frappe.db.delete(dt, {"parent": i})
            frappe.db.delete("POS Invoice", {"name": i})
        frappe.db.sql("update `tabURY Table` set occupied=0, latest_invoice_time=null where branch=%s", BR)
        frappe.db.commit()

    def setUp(self):
        self._purge()
        frappe.set_user(STAFF)

    def tearDown(self):
        frappe.set_user("Administrator")

    # helpers
    def _sync(self, items, table=None, invoice=None, order_type="Dine In", last=None):
        inv = invoice
        return uo.sync_order(
            items=json.dumps(items), cashier=STAFF, owner=STAFF, mode_of_payment="Cash", customer=CUST,
            no_of_pax=2, last_invoice=last, waiter=STAFF, pos_profile=PROFILE, table=table, invoice=inv,
            order_type=order_type, room=ROOM if table else None)

    def _kots(self, inv):
        out = []
        for k in frappe.get_all("URY KOT", filters={"invoice": inv}, fields=["name", "type", "production", "docstatus"],
                                order_by="creation"):
            items = frappe.get_all("URY KOT Items", filters={"parent": k.name}, fields=["item", "quantity", "cancelled_qty"])
            out.append((k.name, k.type, k.production, k.docstatus, [(i.item, i.quantity, i.cancelled_qty) for i in items]))
        return out

    def _occ(self, t):
        return frappe.db.get_value("URY Table", t, "occupied")

    # P1
    def test_p1_dinein_sync(self):
        r = self._sync([_q("_AUDIT-A", 2)], table="_Audit T1")
        inv = frappe.get_doc("POS Invoice", r["name"])
        _p("P1 invoice", inv.name, "docstatus", inv.docstatus, "grand", inv.grand_total, "rounded", inv.rounded_total,
           "table", inv.restaurant_table)
        _p("P1 KOTs", self._kots(inv.name), "T1 occupied", self._occ("_Audit T1"))
        self.assertEqual(inv.docstatus, 0)
        self.assertEqual(flt(inv.grand_total), 200)
        kots = self._kots(inv.name)
        self.assertEqual(len(kots), 1)
        self.assertEqual(kots[0][4], [("_AUDIT-A", 2.0, 0.0)])
        self.assertEqual(self._occ("_Audit T1"), 1)

    # P2
    def test_p2_amend_after_fire(self):
        r = self._sync([_q("_AUDIT-A", 2)], table="_Audit T2")
        r2 = self._sync([_q("_AUDIT-A", 1)], table="_Audit T2", invoice=r["name"],
                        last=r["name"])
        inv = frappe.get_doc("POS Invoice", r["name"])
        kots = self._kots(inv.name)
        _p("P2 invoice", inv.name, "qty", [(i.item_code, i.qty) for i in inv.items], "grand", inv.grand_total)
        _p("P2 KOTs", kots, "status", r2.get("status") if isinstance(r2, dict) else r2)
        types = [k[1] for k in kots]
        self.assertTrue(any(t in ("Partially cancelled", "Cancelled") for t in types), types)
        cancel = [k for k in kots if k[1] in ("Partially cancelled", "Cancelled")]
        self.assertEqual([(i[0], i[2]) for i in cancel[0][4]], [("_AUDIT-A", 1.0)])

    # P3
    def test_p3_retry_duplicate_takeaway(self):
        before = frappe.db.count("POS Invoice", {"pos_profile": PROFILE})
        kw = dict(items=[_q("_AUDIT-A", 1)], table=None, invoice=None, order_type="Take Away")
        r1 = self._sync(**kw)
        r2 = None
        err = None
        try:
            r2 = self._sync(**kw)
        except Exception as e:
            err = repr(e)
        after = frappe.db.count("POS Invoice", {"pos_profile": PROFILE})
        _p("P3 first", r1.get("name") if isinstance(r1, dict) else r1, "second",
           r2.get("name") if isinstance(r2, dict) else r2, "err", err, "new invoices", after - before)
        _p("P3 KOT counts", [(n, len(self._kots(n))) for n in {r1.get("name"), (r2 or {}).get("name")} if n])
        self.assertEqual(after - before, 1, "retry of identical takeaway sync created duplicate invoice (ORD-002)")

    # P4
    def test_p4_table_transfer_unrelated_table(self):
        r = self._sync([_q("_AUDIT-A", 1)], table="_Audit T1" if False else "_Audit T4")
        inv = r["name"]
        # T3 is occupied by an unrelated order
        r3 = self._sync([_q("_AUDIT-B", 1)], table="_Audit T3")
        err = None
        try:
            uo.table_transfer("_Audit T3", "_Audit T5", inv)
        except (frappe.PermissionError, frappe.ValidationError) as e:
            err = repr(e)
        i4 = frappe.db.get_value("POS Invoice", inv, "restaurant_table")
        i3 = frappe.db.get_value("POS Invoice", r3["name"], "restaurant_table")
        _p("P4 err", err, "invoice(on T4) now on", i4, "T3 occ", self._occ("_Audit T3"), "T4 occ",
           self._occ("_Audit T4"), "T5 occ", self._occ("_Audit T5"), "unrelated T3 invoice table", i3)
        self.assertIsNotNone(err, "transfer with table param unrelated to invoice was accepted (ORD-003)")

    # P5
    def test_p5_split_pay_sibling_table_stays_occupied(self):
        r = self._sync([_q("_AUDIT-A", 1), _q("_AUDIT-B", 1)], table="_Audit T5")
        src = frappe.get_doc("POS Invoice", r["name"])
        frappe.db.set_value("POS Invoice", src.name, "invoice_printed", 1)
        src.reload()
        b_row = [i for i in src.items if i.item_code == "_AUDIT-B"][0]
        sp = uo.split_bill(src.name, json.dumps([{"name": b_row.name, "qty": 1}]))
        sib = sp["new_invoice"]
        frappe.db.set_value("POS Invoice", sib, "invoice_printed", 1)
        sib_doc = frappe.get_doc("POS Invoice", sib)
        res = uo.make_invoice(CUST, [{"mode_of_payment": "Cash", "amount": sib_doc.rounded_total or sib_doc.grand_total}],
                              STAFF, PROFILE, STAFF, table="_Audit T5", invoice=sib)
        src.reload()
        _p("P5 split", sp, "pay result", res, "source docstatus", src.docstatus, "source rounded", src.rounded_total,
           "T5 occupied", self._occ("_Audit T5"))
        self.assertEqual(src.docstatus, 0)
        self.assertEqual(self._occ("_Audit T5"), 1, "table freed although source bill unpaid (ORD-004)")

    # P6
    def test_p6_payment_change_and_roundoff_je(self):
        r = self._sync([_q("_AUDIT-A", 4), _q("_AUDIT-B", 1), _q("_AUDIT-C", 1)], table="_Audit T1")
        inv = r["name"]
        frappe.db.set_value("POS Invoice", inv, "invoice_printed", 1)
        err = None
        try:
            res = uo.make_invoice(CUST, [{"mode_of_payment": "Cash", "amount": 500}], STAFF, PROFILE, STAFF,
                                  table="_Audit T1", invoice=inv)
        except Exception as e:
            res = None
            err = repr(e)
        d = frappe.get_doc("POS Invoice", inv)
        _p("P6 make_invoice", res, "err", err, "grand", d.grand_total, "rounded", d.rounded_total,
           "paid", d.paid_amount, "change", d.change_amount, "docstatus", d.docstatus,
           "payments", [(p.mode_of_payment, p.amount) for p in d.payments])
        # hook against a Sales-Invoice-like doc built from the real figures
        debit_to = frappe.db.get_value("Account", {"company": CO, "account_type": "Receivable", "is_group": 0}, "name")
        cc = frappe.db.get_value("Cost Center", {"company": CO, "is_group": 0}, "name")
        si = frappe.get_doc({"doctype": "Sales Invoice", "company": CO, "customer": CUST, "currency": "INR",
                             "selling_price_list": "Standard Selling", "update_stock": 0,
                             "items": [{"item_code": "_AUDIT-A", "qty": 1, "rate": 480, "cost_center": cc,
                                        "income_account": frappe.db.get_value("Account", {"company": CO, "account_type": "Income Account", "is_group": 0}, "name")}]})
        si.insert(ignore_permissions=True)
        si.submit()
        _p("P6 real Sales Invoice", si.name, si.grand_total, si.rounded_total)
        doc = frappe._dict(is_pos=1, rounded_total=480, paid_amount=500, change_amount=20, grand_total=480,
                           pos_profile=PROFILE, debit_to=si.debit_to, company=CO, name=si.name,
                           customer=CUST, cost_center=cc, posting_date=frappe.utils.nowdate())
        doc.db_set = lambda *a, **k: None
        n0 = frappe.db.count("Journal Entry")
        from ury.ury.hooks.ury_sales_invoice import round_off_journal_entry
        round_off_journal_entry(doc)
        n1 = frappe.db.count("Journal Entry")
        je = frappe.get_all("Journal Entry", order_by="creation desc", limit=1,
                            fields=["name", "total_debit", "user_remark"]) if n1 > n0 else None
        errs = [e.error[-600:] for e in frappe.get_all("Error Log", filters={"method": ["like", "Cash Discount%"]}, fields=["error"], order_by="creation desc", limit=1)]
        _p("P6 hook: JE before", n0, "after", n1, "je", je, "hook error logs", errs)
        self.assertGreaterEqual(flt(d.change_amount), 20, "change not tracked on POS invoice")
        self.assertEqual(n1, n0, "hook posted a JE for change handed back to customer (FIN-02)")

    # P7
    def test_p7_discount_requires_manager(self):
        r = self._sync([_q("_AUDIT-A", 2)], table="_Audit T2")
        inv = r["name"]
        frappe.set_user(CASHIER)
        err = None
        res = None
        try:
            res = uo.make_invoice(CUST, [{"mode_of_payment": "Cash", "amount": 100}], CASHIER, PROFILE, CASHIER,
                                  additionalDiscount=100, table="_Audit T2", invoice=inv, submit_invoice=0)
        except Exception as e:
            err = repr(e)
        frappe.set_user("Administrator")
        d = frappe.get_doc("POS Invoice", inv)
        _p("P7 roles", frappe.get_roles(CASHIER), "res", res, "err", err, "disc%", d.additional_discount_percentage,
           "discount_amount", d.discount_amount, "grand", d.grand_total)
        self.assertIsNotNone(err, "URY Cashier-only user applied a 100% discount (MGR-03)")
