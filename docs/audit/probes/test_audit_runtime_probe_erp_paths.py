"""Read-only audit runtime probes, wave 4a: ERPNext-only capability paths (disposable bench only)."""

import json
import traceback
from unittest import mock

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, flt, nowdate, nowtime

from ury.ury.doctype.ury_order import ury_order as uo
from ury.ury.tests import test_audit_runtime_probe as W1

CO, BR, PROFILE, CUST, STAFF = W1.CO, W1.BR, W1.PROFILE, W1.CUST, W1.STAFF
_q, _p = W1._q, W1._p
CK = "_Audit CK Warehouse"
SUP = "_Audit Probe Supplier"
STK = "_AUDIT-STK"
ING = "_AUDIT-ING"
ING_B = "_AUDIT-ING-B"
BATCHED = "_AUDIT-BATCHED"
DISH = "_AUDIT-DISH"


def _try(tag, fn, *a, **kw):
    try:
        return fn(*a, **kw), None
    except Exception as e:  # noqa: BLE001
        tb = traceback.format_exc().strip().splitlines()[-4:]
        _p(tag, "ERROR", repr(e)[:300], "|", " / ".join(tb)[:300])
        return None, repr(e)


def _bin(item, wh):
    r = frappe.db.get_value("Bin", {"item_code": item, "warehouse": wh},
                            ["actual_qty", "reserved_qty", "projected_qty"], as_dict=True)
    return dict(r) if r else None


def _gl(vt, vn):
    return [(g.account, flt(g.debit), flt(g.credit)) for g in frappe.get_all(
        "GL Entry", filters={"voucher_type": vt, "voucher_no": vn, "is_cancelled": 0},
        fields=["account", "debit", "credit"])]


def _sle(vt, vn):
    return [(s.warehouse, flt(s.actual_qty), s.batch_no) for s in frappe.get_all(
        "Stock Ledger Entry", filters={"voucher_type": vt, "voucher_no": vn, "is_cancelled": 0},
        fields=["warehouse", "actual_qty", "batch_no"])]


class TestAuditRuntimeProbeErpPaths(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        frappe.set_user("Administrator")
        for r in ("URY Cashier", "URY Manager"):
            if not frappe.db.exists("Role", r):
                frappe.get_doc({"doctype": "Role", "role_name": r}).insert(ignore_permissions=True)
        W1.TestAuditRuntimeProbe._fixtures.__func__(cls)
        frappe.set_user("Administrator")
        cls.wh = frappe.db.get_value("POS Profile", PROFILE, "warehouse")
        parent = frappe.db.get_value("Warehouse", {"company": CO, "is_group": 1}, "name")
        if not frappe.db.exists("Warehouse", {"warehouse_name": CK, "company": CO}):
            frappe.get_doc({"doctype": "Warehouse", "warehouse_name": CK, "company": CO,
                            "parent_warehouse": parent}).insert(ignore_permissions=True)
        cls.ck = frappe.db.get_value("Warehouse", {"warehouse_name": CK, "company": CO}, "name")
        if not frappe.db.exists("Supplier", SUP):
            frappe.get_doc({"doctype": "Supplier", "supplier_name": SUP, "supplier_group": "Local"}
                           ).insert(ignore_permissions=True, ignore_mandatory=True)
        cls.rej = frappe.db.get_value("Warehouse", {"warehouse_name": "_Audit ZZ QC Rejected", "company": CO}, "name")
        if not cls.rej:
            cls.rej = frappe.get_doc({"doctype": "Warehouse", "warehouse_name": "_Audit ZZ QC Rejected", "company": CO,
                                      "parent_warehouse": parent}).insert(ignore_permissions=True).name
        def mk(code, **kw):
            if not frappe.db.exists("Item", code):
                frappe.get_doc({"doctype": "Item", "item_code": code, "item_name": code, "item_group": W1.IGROUP,
                                "stock_uom": "Nos", "is_stock_item": 1, **kw}).insert(ignore_permissions=True)
        mk(STK)
        mk(ING)
        mk(ING_B)
        mk(BATCHED, has_batch_no=1, create_new_batch=1, batch_number_series="_AUDB-.####", has_expiry_date=1,
           shelf_life_in_days=30)
        mk("_AUDIT-QCI", inspection_required_before_purchase=1)
        mk(DISH, is_stock_item=0)
        frappe.db.commit()

    _purge = W1.TestAuditRuntimeProbe._purge
    _sync = W1.TestAuditRuntimeProbe._sync
    _kots = W1.TestAuditRuntimeProbe._kots
    _occ = W1.TestAuditRuntimeProbe._occ
    _pay = None

    def setUp(self):
        self._purge()
        frappe.set_user(STAFF)

    def tearDown(self):
        frappe.set_user("Administrator")

    # helpers
    def _pay_inv(self, inv, table, amount):
        frappe.db.set_value("POS Invoice", inv, "invoice_printed", 1)
        return _try("pay", uo.make_invoice, CUST, [{"mode_of_payment": "Cash", "amount": amount}], STAFF, PROFILE,
                    STAFF, table=table, invoice=inv)

    def _ensure_open(self):
        frappe.set_user("Administrator")
        if frappe.db.exists("POS Opening Entry", {"pos_profile": PROFILE, "status": "Open", "docstatus": 1}):
            frappe.set_user(STAFF)
            return
        frappe.set_user(STAFF)
        e = frappe.new_doc("POS Opening Entry")
        e.update({"pos_profile": PROFILE, "user": STAFF, "company": CO, "branch": BR,
                  "period_start_date": frappe.utils.get_datetime()})
        e.set("balance_details", [{"mode_of_payment": "Cash"}])
        e.insert(ignore_permissions=True)
        e.submit()

    def _receipt(self, item, wh, qty, rate=10, batch=False):
        se = frappe.new_doc("Stock Entry")
        se.update({"stock_entry_type": "Material Receipt", "company": CO, "to_warehouse": wh})
        row = {"item_code": item, "qty": qty, "t_warehouse": wh, "basic_rate": rate}
        se.append("items", row)
        se.insert(ignore_permissions=True)
        se.submit()
        return se

    def _closing(self, submit=True, count_equal=True):
        from erpnext.accounts.doctype.pos_closing_entry import pos_closing_entry as pce
        from erpnext.accounts.doctype.pos_invoice_merge_log import pos_invoice_merge_log as ml
        opening = frappe.get_doc("POS Opening Entry", frappe.db.get_value(
            "POS Opening Entry", {"pos_profile": PROFILE, "status": "Open", "docstatus": 1}))
        ce = pce.make_closing_entry_from_opening(opening)
        ce = frappe.get_doc(ce) if isinstance(ce, dict) else ce
        for x in ce.payment_reconciliation:
            if count_equal:
                x.closing_amount = x.expected_amount
        ce.insert(ignore_permissions=True)
        if submit:
            with mock.patch.object(ml, "enqueue_job", lambda job, **kw: job(**kw)):
                ce.submit()
            ce.reload()
        return ce

    # E1
    def test_e1_refund(self):
        from erpnext.controllers.sales_and_purchase_return import make_return_doc
        self._ensure_open()
        r = self._sync([_q("_AUDIT-A", 2), _q("_AUDIT-B", 1)], table="_Audit T1")
        inv = r["name"]
        _, perr = self._pay_inv(inv, "_Audit T1", 250)
        _p("E1 paid", frappe.db.get_value("POS Invoice", inv, ["docstatus", "status", "grand_total", "paid_amount"]),
           perr, "KOTs", self._kots(inv), "T1 occupied", self._occ("_Audit T1"))
        ret, err = _try("E1 make_return", make_return_doc, "POS Invoice", inv)
        info = None
        if ret:
            ret.pos_profile = PROFILE
            for p in ret.payments:
                p.amount = -250 if p.mode_of_payment == "Cash" else p.amount
            _, err = _try("E1 insert", ret.insert, ignore_permissions=True)
            if not err:
                _, err = _try("E1 submit", ret.submit)
            info = (ret.name, ret.docstatus, ret.is_return, ret.return_against, ret.grand_total, ret.status,
                    ret.get("restaurant_table"), ret.get("order_type"))
        _p("E1 return", info, err, "orig status", frappe.db.get_value("POS Invoice", inv, "status"),
           "KOTs after", self._kots(inv), "T1 occupied", self._occ("_Audit T1"),
           "reservations", frappe.get_all("URY Stock Reservation", filters={"order_ref": ["like", "%" + inv + "%"]},
                                          fields=["status", "qty"]),
           "return KOTs", self._kots(ret.name) if ret and ret.name else None)
        ce, cerr = _try("E1 closing", self._closing)
        if ce:
            logs = frappe.get_all("POS Invoice Merge Log", filters={"pos_closing_entry": ce.name},
                                  fields=["name", "consolidated_invoice", "docstatus"])
            _p("E1 closing", ce.name, ce.docstatus, ce.status, ce.get("error_message"), "invoices",
               [(x.pos_invoice, x.grand_total) for x in ce.pos_invoices], "merge logs", logs)
            _p("E1 POS invoices after close", [(x.name, x.status, x.is_return, x.consolidated_invoice, x.docstatus) for x in
               frappe.get_all("POS Invoice", filters={"pos_profile": PROFILE}, fields=["name", "status", "is_return",
                                                                                      "consolidated_invoice", "docstatus"])],
               "merge log rows", [(l.parent, l.pos_invoice, l.customer, l.grand_total) for l in frappe.get_all(
                   "POS Invoice Reference", filters={"parenttype": "POS Invoice Merge Log"},
                   fields=["parent", "pos_invoice", "customer", "grand_total"])])
            cons = frappe.get_all("POS Invoice Merge Log", filters={"pos_closing_entry": ce.name},
                                  fields=["name", "consolidated_invoice", "consolidated_credit_note"])
            _p("E1 merge logs full", cons, "Merge Log fields", [f.fieldname for f in frappe.get_meta("POS Invoice Merge Log").fields])
            si_name = next((c.consolidated_invoice for c in cons if c.consolidated_invoice), None)
            cn = next((c.consolidated_credit_note for c in cons if c.consolidated_credit_note), None)
            ret_si = frappe.get_all("Sales Invoice", filters={"is_return": 1, "is_consolidated": 1, "creation": [">=", ce.creation]},
                                    fields=["name", "grand_total", "return_against", "docstatus"])
            _p("E1 consolidated return SIs", ret_si)
            cn = cn or (ret_si[0].name if ret_si else None)
            for n in (si_name, cn):
                if n:
                    d = frappe.get_doc("Sales Invoice", n)
                    gl = _gl("Sales Invoice", n)
                    _p("E1 consolidated", n, "is_return", d.is_return, "is_consolidated", d.get("is_consolidated"),
                       "grand", d.grand_total, "docstatus", d.docstatus, "GL", gl)
            net = 0
            for n in (si_name, cn):
                if n:
                    net += sum(g[1] - g[2] for g in _gl("Sales Invoice", n) if "Debtors" in g[0] or "Cash" in g[0])
            _p("E1 GL net (cash/debtor side) of SI + CN", net)
            # refund after shift closed: return against consolidated SI
            if si_name:
                self._ensure_open()
                r2, e2 = _try("E1b make_return SI", make_return_doc, "Sales Invoice", si_name)
                if r2:
                    r2.items = [r2.items[0]]
                    r2.items[0].qty = -1
                    _, e2 = _try("E1b insert", r2.insert, ignore_permissions=True)
                    if not e2:
                        _, e2 = _try("E1b submit", r2.submit)
                    _p("E1b return vs consolidated SI", r2.name, r2.docstatus, r2.is_return, r2.return_against,
                       r2.grand_total, r2.is_pos, r2.get("update_stock"), "err", e2, "GL", _gl("Sales Invoice", r2.name))
        self.assertIsNone(perr)
        self.assertIsNotNone(ret)

    # E2
    def test_e2_cash_movement(self):
        self._ensure_open()
        inv = self._sync([_q("_AUDIT-A", 1)], table="_Audit T2")["name"]
        self._pay_inv(inv, "_Audit T2", 100)
        frappe.set_user("Administrator")
        cash = frappe.db.get_value("Mode of Payment Account", {"parent": "Cash", "company": CO}, "default_account")
        exp = frappe.db.get_value("Account", {"company": CO, "root_type": "Expense", "is_group": 0}, "name")
        cc = frappe.db.get_value("Cost Center", {"company": CO, "is_group": 0}, "name")
        from erpnext.accounts.doctype.pos_closing_entry import pos_closing_entry as pce
        opening = frappe.get_doc("POS Opening Entry", frappe.db.get_value(
            "POS Opening Entry", {"pos_profile": PROFILE, "status": "Open", "docstatus": 1}))

        def recon():
            ce = pce.make_closing_entry_from_opening(opening)
            ce = frappe.get_doc(ce) if isinstance(ce, dict) else ce
            return [(x.mode_of_payment, flt(x.opening_amount), flt(x.expected_amount), flt(x.closing_amount))
                    for x in ce.payment_reconciliation]
        before = recon()
        je = frappe.get_doc({"doctype": "Journal Entry", "voucher_type": "Cash Entry", "company": CO,
                             "posting_date": nowdate(), "user_remark": "audit cash out",
                             "accounts": [{"account": exp, "debit_in_account_currency": 40, "cost_center": cc},
                                          {"account": cash, "credit_in_account_currency": 40, "cost_center": cc}]})
        _, err = _try("E2 JE", lambda: (je.insert(ignore_permissions=True), je.submit()))
        after = recon()
        _p("E2 cash account", cash, "JE", je.name, je.docstatus, "err", err, "recon before JE", before,
           "recon after JE", after, "GL", _gl("Journal Entry", je.name))
        self.assertEqual(before, after, "closing expected cash changed with JE (record only)") if err is None else None

    # E3
    def test_e3_delivery(self):
        self._ensure_open()
        r, err = _try("E3 sync Delivery", self._sync, [_q("_AUDIT-A", 2), _q("_AUDIT-B", 1)], None, None, "Delivery")
        _p("E3 sync", r, err)
        self.assertIsNotNone(r)
        inv = r["name"]
        d = frappe.get_doc("POS Invoice", inv)
        flds = {k: d.get(k) for k in ("order_type", "docstatus", "status", "customer", "customer_address",
                                     "shipping_address_name", "contact_mobile", "mobile_number", "order_info",
                                     "restaurant_table", "custom_aggregator_id", "invoice_printed", "invoice_created")}
        _p("E3 invoice fields", flds, "KOTs", self._kots(inv))
        _p("E3 delivery-like POS Invoice fields", [f.fieldname for f in d.meta.fields
                                                     if any(w in f.fieldname for w in ("deliver", "driver", "dispatch", "rider"))])
        _, perr = self._pay_inv(inv, None, flt(d.rounded_total or d.grand_total))
        _p("E3 paid", frappe.db.get_value("POS Invoice", inv, ["docstatus", "status", "paid_amount", "outstanding_amount"]),
           perr, "KOTs", self._kots(inv))

    # E4
    def test_e4_central_kitchen(self):
        frappe.set_user("Administrator")
        self._receipt(STK, self.ck, 20)
        _p("E4 bins after receipt", "CK", _bin(STK, self.ck), "branch", _bin(STK, self.wh))
        mv0 = frappe.db.count("URY Stock Movement")
        rs0 = frappe.db.count("URY Stock Reservation")
        se = frappe.new_doc("Stock Entry")
        se.update({"stock_entry_type": "Material Transfer", "company": CO, "from_warehouse": self.ck, "to_warehouse": self.wh})
        se.append("items", {"item_code": STK, "qty": 8, "s_warehouse": self.ck, "t_warehouse": self.wh})
        _, err = _try("E4 transfer", lambda: (se.insert(ignore_permissions=True), se.submit()))
        _p("E4 transfer", se.name, se.docstatus, err, "SLE", _sle("Stock Entry", se.name), "GL", _gl("Stock Entry", se.name),
           "bins CK", _bin(STK, self.ck), "branch", _bin(STK, self.wh),
           "URY Stock Movement delta", frappe.db.count("URY Stock Movement") - mv0,
           "URY Stock Reservation delta", frappe.db.count("URY Stock Reservation") - rs0)
        fields = [f.fieldname for f in frappe.get_meta("Stock Entry").fields if "transit" in f.fieldname]
        _p("E4 transit fields on Stock Entry", fields)
        # in-transit
        try:
            tw = frappe.db.get_value("Warehouse", {"company": CO, "warehouse_type": "Transit", "is_group": 0}, "name")
            if not tw:
                parent = frappe.db.get_value("Warehouse", {"company": CO, "is_group": 1}, "name")
                wt = "Transit"
                if not frappe.db.exists("Warehouse Type", wt):
                    frappe.get_doc({"doctype": "Warehouse Type", "name": wt}).insert(ignore_permissions=True)
                tw = frappe.get_doc({"doctype": "Warehouse", "warehouse_name": "_Audit Transit", "company": CO,
                                     "warehouse_type": wt, "parent_warehouse": parent}).insert(ignore_permissions=True).name
            s1 = frappe.new_doc("Stock Entry")
            s1.update({"stock_entry_type": "Material Transfer", "company": CO, "from_warehouse": self.ck,
                       "to_warehouse": self.wh, "add_to_transit": 1})
            s1.append("items", {"item_code": STK, "qty": 5, "s_warehouse": self.ck, "t_warehouse": tw})
            s1.to_warehouse = tw
            s1.insert(ignore_permissions=True)
            s1.submit()
            _p("E4 transit leg1", s1.name, s1.docstatus, "SLE", _sle("Stock Entry", s1.name),
               "bins CK", _bin(STK, self.ck), "transit", _bin(STK, tw), "branch", _bin(STK, self.wh))
            from erpnext.stock.doctype.stock_entry.stock_entry import make_stock_in_entry
            s2 = make_stock_in_entry(s1.name)
            s2.to_warehouse = self.wh
            for it in s2.items:
                it.t_warehouse = self.wh
            s2.insert(ignore_permissions=True)
            s2.submit()
            _p("E4 transit leg2", s2.name, s2.docstatus, "SLE", _sle("Stock Entry", s2.name),
               "bins transit", _bin(STK, tw), "branch", _bin(STK, self.wh),
               "URY Stock Movement total delta", frappe.db.count("URY Stock Movement") - mv0)
        except Exception as e:  # noqa: BLE001
            _p("E4 transit SKIPPED/ERROR", repr(e)[:400])
        self.assertEqual(frappe.db.count("URY Stock Movement") - mv0, 0, "URY Stock Movement rows auto-created by ERPNext transfer (record)") \
            if False else None

    # E5
    def test_e5_incoming_qc(self):
        frappe.set_user("Administrator")
        item = "_AUDIT-QCI"
        pr = frappe.new_doc("Purchase Receipt")
        pr.update({"company": CO, "supplier": SUP, "set_warehouse": self.wh, "posting_date": nowdate(), "rejected_warehouse": self.rej})
        pr.append("items", {"item_code": item, "qty": 10, "received_qty": 10, "rate": 10, "warehouse": self.wh})
        pr.items[0].qty = 7
        pr.items[0].rejected_qty = 3
        pr.items[0].rejected_warehouse = self.rej
        _, err = _try("E5 PR insert", pr.insert, ignore_permissions=True)
        _, err_nosubmit = _try("E5 PR submit without QI", pr.submit) if not err else (None, "insert-failed")
        _p("E5 submit without QI (expect blocked)", err_nosubmit)
        if err:
            return
        pr.reload()
        qi = frappe.get_doc({"doctype": "Quality Inspection", "company": CO, "inspection_type": "Incoming",
                             "reference_type": "Purchase Receipt", "reference_name": pr.name, "item_code": item,
                             "sample_size": 1, "inspected_by": "Administrator", "status": "Accepted",
                             "child_row_reference": pr.items[0].name, "report_date": nowdate()})
        _, qerr = _try("E5 QI", lambda: (qi.insert(ignore_permissions=True), qi.submit()))
        if not qerr:
            frappe.db.set_value("Purchase Receipt Item", pr.items[0].name, "quality_inspection", qi.name)
            pr.reload()
            if pr.docstatus == 0:
                _, serr = _try("E5 PR submit with QI", pr.submit)
            else:
                serr = None
            pr.reload()
            _p("E5 PR", pr.name, pr.docstatus, "err", serr, "QI", qi.name, "SLE", _sle("Purchase Receipt", pr.name),
               "GL", _gl("Purchase Receipt", pr.name), "Bin accepted", _bin(item, self.wh), "Bin rejected", _bin(item, self.rej),
               "URY reservations", frappe.db.count("URY Stock Reservation"))
        else:
            _p("E5 SKIPPED QI creation", qerr)

    # E6
    def test_e6_supplier_return(self):
        from erpnext.controllers.sales_and_purchase_return import make_return_doc
        frappe.set_user("Administrator")
        pr = frappe.new_doc("Purchase Receipt")
        pr.update({"company": CO, "supplier": SUP, "set_warehouse": self.wh, "posting_date": nowdate()})
        pr.append("items", {"item_code": ING, "qty": 5, "rate": 12, "warehouse": self.wh})
        pr.insert(ignore_permissions=True)
        pr.submit()
        b0 = _bin(ING, self.wh)
        ret, err = _try("E6 make_return", make_return_doc, "Purchase Receipt", pr.name)
        if ret:
            ret.items[0].qty = -1
            ret.items[0].received_qty = -1
            _, err = _try("E6 insert", ret.insert, ignore_permissions=True)
            if not err:
                _, err = _try("E6 submit", ret.submit)
        _p("E6 PR", pr.name, "return", ret.name if ret else None, ret.docstatus if ret else None, "err", err,
           "bin before", b0, "after", _bin(ING, self.wh), "SLE", _sle("Purchase Receipt", ret.name) if ret else None,
           "GL", _gl("Purchase Receipt", ret.name) if ret else None, "GL orig", _gl("Purchase Receipt", pr.name))
        self.assertIsNotNone(ret)

    # E7
    def test_e7_substitution_bom_edit(self):
        from ury.ury.api import ury_recipe_cache as rc
        frappe.set_user("Administrator")
        frappe.flags.ury_recipe_cache_in_test = True
        try:
            def mkbom(ing):
                b = frappe.get_doc({"doctype": "BOM", "item": DISH, "quantity": 1, "company": CO, "is_active": 1,
                                    "is_default": 0, "with_operations": 0,
                                    "items": [{"item_code": ing, "qty": 2, "rate": 5}]})
                b.insert(ignore_permissions=True)
                b.submit()
                return b
            b1 = mkbom(ING)
            v1 = rc.get_bom_vector(b1.name)
            _p("E7 vector v1", b1.name, [(c["component_item"], c["qty_per_unit"]) for c in v1.get("components", [])])
            # "edit" a submitted BOM: only allowed route is amend/new BOM; try direct child edit after submit
            try:
                frappe.db.set_value("BOM Item", b1.items[0].name, "item_code", ING_B)
                direct = True
            except Exception as e:  # noqa: BLE001
                direct = repr(e)
            v1b = rc.get_bom_vector(b1.name)
            _p("E7 after raw DB edit of submitted BOM item (no doc event)", direct,
               "cached vector still", [(c["component_item"]) for c in v1b.get("components", [])])
            # supported route: new BOM with substitute, old one deactivated
            frappe.db.set_value("BOM Item", b1.items[0].name, "item_code", ING)
            b2 = mkbom(ING_B)
            b1.reload()
            b1.is_active = 0
            b1.save_after_submit = True
            _, err = _try("E7 deactivate old", lambda: (b1.db_set("is_active", 0), b1.run_method("on_update_after_submit")))
            v1c = rc.get_bom_vector(b1.name)
            v2 = rc.get_bom_vector(b2.name)
            _p("E7 old BOM after deactivate", "usable", rc.is_usable(v1c), v1c.get("error"), "new BOM vector",
               [(c["component_item"]) for c in v2.get("components", [])], "usable", rc.is_usable(v2))
            _p("E7 note", "Item.default_bom is not switched automatically; URY reads the BOM the item points to",
               frappe.db.get_value("Item", DISH, "default_bom"), "BOM is_default", frappe.db.get_value("BOM", b1.name, "is_default"))
        finally:
            frappe.flags.ury_recipe_cache_in_test = False
            frappe.db.delete("BOM Item", {"parent": ["in", frappe.get_all("BOM", filters={"item": DISH}, pluck="name")]}) if False else None

    # E8
    def test_e8_batch_expiry(self):
        frappe.set_user("Administrator")
        se = frappe.new_doc("Stock Entry")
        se.update({"stock_entry_type": "Material Receipt", "company": CO, "to_warehouse": self.wh})
        se.append("items", {"item_code": BATCHED, "qty": 10, "t_warehouse": self.wh, "basic_rate": 20})
        _, err = _try("E8 receipt", lambda: (se.insert(ignore_permissions=True), se.submit()))
        if err:
            _p("E8 SKIPPED receipt", err)
            return
        sle = _sle("Stock Entry", se.name)
        batches = frappe.get_all("Batch", filters={"item": BATCHED}, fields=["name", "expiry_date", "batch_qty"])
        _p("E8 received", sle, "batches", batches, "bin", _bin(BATCHED, self.wh))
        # URY path 1: POS sale of a batched stock item
        frappe.db.set_value("Item", "_AUDIT-A", {"is_stock_item": 1})
        frappe.db.set_value("Item", "_AUDIT-A", {"is_stock_item": 0})
        item = "_AUDIT-BATCHED"
        menu = frappe.get_doc("URY Menu", W1.MENU)
        if not any(r.item == item for r in menu.items):
            menu.append("items", {"item": item, "rate": 40})
            menu.save(ignore_permissions=True)
        frappe.get_doc({"doctype": "Item Price", "item_code": item, "price_list": W1.PLIST, "price_list_rate": 40}
                       ).insert(ignore_permissions=True, ignore_if_duplicate=True) if not frappe.db.exists(
            "Item Price", {"item_code": item, "price_list": W1.PLIST}) else None
        frappe.set_user(STAFF)
        self._ensure_open()
        frappe.set_user(STAFF)
        r, serr = _try("E8 sync batched item", self._sync, [_q(item, 1)], "_Audit T3")
        _p("E8 sync", r, serr)
        if r:
            inv = r["name"]
            self._pay_inv(inv, "_Audit T3", 40)
            d = frappe.get_doc("POS Invoice", inv)
            _p("E8 POS invoice item batch fields", [(i.item_code, i.get("batch_no"), i.get("use_serial_batch_fields"),
                                                     i.get("serial_and_batch_bundle")) for i in d.items],
               "docstatus", d.docstatus)
            ce, cerr = _try("E8 closing", self._closing)
            if ce:
                logs = frappe.get_all("POS Invoice Merge Log", filters={"pos_closing_entry": ce.name},
                                      fields=["consolidated_invoice"])
                si = next((l.consolidated_invoice for l in logs if l.consolidated_invoice), None)
                _p("E8 closing", ce.name, ce.docstatus, ce.status, (ce.get("error_message") or "")[:300], "SI", si,
                   "SI SLE", _sle("Sales Invoice", si) if si else None,
                   "batches after", frappe.get_all("Batch", filters={"item": BATCHED}, fields=["name", "batch_qty"]),
                   "bin", _bin(BATCHED, self.wh))
