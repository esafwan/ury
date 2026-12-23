"""Read-only audit runtime probes: back-office ledger flows (disposable bench only)."""

import traceback

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import flt, nowdate, nowtime

from ury.ury.tests.factories import make_branch

CO = "_Test Company"
BR = "_Audit BO Branch"
WH_NAME = "_Audit BO WH"
RAW = "_AUDIT-BO-RAW-KG"
FG = "_AUDIT-BO-FG"
RAW_G = "_AUDIT-BO-RAW-G"
FG2 = "_AUDIT-BO-FG2"
SC_ITEM = "_AUDIT-BO-SC"
SC3B_ITEM = "_AUDIT-BO-SC3B"
SC4_ITEM = "_AUDIT-BO-SC4"
PREP = "_AUDIT-BO-PREPROD"
PREP_RM = "_AUDIT-BO-PREPROD-RM"


def _p(*a):
	print("PROBE>", *a, flush=True)


def _wh():
	abbr = frappe.db.get_value("Company", CO, "abbr")
	name = f"{WH_NAME} - {abbr}"
	if not frappe.db.exists("Warehouse", name):
		frappe.get_doc({"doctype": "Warehouse", "warehouse_name": WH_NAME, "company": CO}).insert()
	return name


def _uom(name):
	if not frappe.db.exists("UOM", name):
		frappe.get_doc({"doctype": "UOM", "uom_name": name}).insert()


def _item(code, uom, extra=None):
	if frappe.db.exists("Item", code):
		return
	d = {
		"doctype": "Item", "item_code": code, "item_name": code, "item_group": "All Item Groups",
		"stock_uom": uom, "is_stock_item": 1, "valuation_rate": 100, "standard_rate": 100,
	}
	d.update(extra or {})
	frappe.get_doc(d).insert()


def _receipt(item, wh, qty, rate):
	se = frappe.get_doc({
		"doctype": "Stock Entry", "stock_entry_type": "Material Receipt", "company": CO,
		"items": [{"item_code": item, "t_warehouse": wh, "qty": qty, "basic_rate": rate}],
	})
	se.insert()
	se.submit()
	return se


def _bom(item, rows, qty=1):
	b = frappe.get_doc({
		"doctype": "BOM", "item": item, "quantity": qty, "company": CO, "is_active": 1, "is_default": 1,
		"rm_cost_as_per": "Valuation Rate", "items": rows,
	})
	b.insert()
	b.submit()
	return b.name


def _bin(item, wh):
	return flt(frappe.db.get_value("Bin", {"item_code": item, "warehouse": wh}, "actual_qty"))


def _sles(vno):
	return frappe.get_all(
		"Stock Ledger Entry", filters={"voucher_no": vno}, fields=["item_code", "actual_qty", "stock_value_difference", "is_cancelled"],
		order_by="creation",
	)


def _gl(vno):
	rows = frappe.get_all("GL Entry", filters={"voucher_no": vno}, fields=["debit", "credit", "is_cancelled"])
	return {
		"rows": len(rows), "debit": sum(r.debit for r in rows), "credit": sum(r.credit for r in rows),
		"cancelled_rows": sum(1 for r in rows if r.is_cancelled),
	}


class TestAuditRuntimeProbeBackoffice(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.setup_error = None
		try:
			if not frappe.db.exists("Company", CO):
				raise RuntimeError("_Test Company missing")
			cls.wh = _wh()
			make_branch(branch=BR, company=CO)
			for u in ("Kg", "Gram", "Nos"):
				_uom(u)
			_item(RAW, "Kg")
			_item(FG, "Nos")
			_item(RAW_G, "Kg", {"uoms": [{"uom": "Kg", "conversion_factor": 1}, {"uom": "Gram", "conversion_factor": 0.001}]})
			_item(FG2, "Nos")
			_item(SC_ITEM, "Kg")
			_item(SC3B_ITEM, "Kg")
			_item(SC4_ITEM, "Kg")
			_item(PREP, "Nos")
			_item(PREP_RM, "Kg")
			for it, q in ((RAW, 1000), (RAW_G, 1000), (SC_ITEM, 10), (SC3B_ITEM, 10), (SC4_ITEM, 10), (PREP_RM, 100)):
				_receipt(it, cls.wh, q, 100)
			frappe.db.commit()
		except Exception:
			cls.setup_error = traceback.format_exc()
			_p("SETUP ERROR", cls.setup_error)

	def setUp(self):
		if self.setup_error:
			self.skipTest(f"SETUP FAILED: {self.setup_error[-600:]}")

	def _bulk(self, bom, qty):
		bp = frappe.get_doc({
			"doctype": "Bulk Production", "posting_date": nowdate(), "branch": BR, "company": CO,
			"warehouse": self.wh, "bulk_production_items": [{"bom": bom, "qty": qty}],
		})
		bp.insert()
		bp.submit()
		bp.reload()
		return bp

	# R1 PROD-01
	def test_r1_bulk_production_cancel_reverses_stock(self):
		bom = _bom(FG, [{"item_code": RAW, "qty": 2, "uom": "Kg", "stock_uom": "Kg", "conversion_factor": 1}])
		start = {RAW: _bin(RAW, self.wh), FG: _bin(FG, self.wh)}
		bp = self._bulk(bom, 5)
		_p("R1 status", bp.status, "error", bp.error, "production_items", [r.stock_entry for r in bp.production_items])
		after_submit = {RAW: _bin(RAW, self.wh), FG: _bin(FG, self.wh)}
		_p("R1 start", start, "after submit", after_submit)
		ses = [r.stock_entry for r in bp.production_items if r.stock_entry]
		self.assertTrue(ses, f"no Stock Entry created; status={bp.status} error={bp.error}")
		bp.cancel()
		bp.reload()
		end = {RAW: _bin(RAW, self.wh), FG: _bin(FG, self.wh)}
		for se in ses:
			_p("R1 SE", se, "docstatus", frappe.db.get_value("Stock Entry", se, "docstatus"),
				"SLE", _sles(se), "GL", _gl(se))
		_p("R1 after cancel Bin", end, "BP docstatus", bp.docstatus, "status", bp.status)
		self.assertEqual(end, start, "Bin not restored after Bulk Production cancel")
		for se in ses:
			self.assertTrue(all(s.is_cancelled for s in _sles(se)), "SLE not flagged cancelled")

	# R2 PROD-02
	def test_r2_bulk_production_uom_conversion(self):
		bom = _bom(FG2, [{
			"item_code": RAW_G, "qty": 500, "uom": "Gram", "stock_uom": "Kg", "conversion_factor": 0.001,
		}])
		bi = frappe.get_doc("BOM", bom).items[0]
		_p("R2 BOM row qty", bi.qty, "uom", bi.uom, "stock_qty", bi.stock_qty, "cf", bi.conversion_factor)
		start = _bin(RAW_G, self.wh)
		bp = self._bulk(bom, 1)
		_p("R2 status", bp.status, "error", bp.error)
		consumed = start - _bin(RAW_G, self.wh)
		se = [r.stock_entry for r in bp.production_items if r.stock_entry]
		if se:
			rows = frappe.get_all("Stock Entry Detail", filters={"parent": se[0]},
				fields=["item_code", "qty", "uom", "conversion_factor", "transfer_qty", "s_warehouse", "t_warehouse"])
			_p("R2 SE rows", rows)
		_p("R2 Bin start", start, "consumed Kg", consumed, "expected 0.5")
		self.assertAlmostEqual(consumed, 0.5, places=3, msg=f"consumed {consumed} Kg, expected 0.5 Kg")

	def _correction(self, item, new_qty):
		sc = frappe.get_doc({
			"doctype": "Stock Correction", "naming_series": "STK-CORR-.YYYY.-", "company": CO,
			"branch": BR, "posting_date": nowdate(), "posting_time": nowtime(),
			"period_end_date": frappe.utils.now(), "cost_center": frappe.db.get_value("Company", CO, "cost_center"),
			"items": [{"item_code": item, "warehouse": self.wh, "qty": new_qty, "uom": "Kg"}],
		})
		sc.insert()
		frappe.db.commit()
		return sc

	# R3 PROC-03 / PROC-01
	def test_r3_stock_correction_fractional_issue(self):
		start = _bin(SC_ITEM, self.wh)
		sc = self._correction(SC_ITEM, start - 0.75)
		_p("R3 draft item rate", sc.items[0].valuation_rate, "current_qty", sc.items[0].current_qty)
		try:
			sc.submit()
		except Exception as e:
			_p("R3 submit exception", type(e).__name__, str(e)[:300])
		sc.reload()
		_p("R3 SC docstatus", sc.docstatus, "status", sc.status, "error", sc.error)
		ses = [r.stock_entry for r in sc.correction_stock_entries]
		self.assertTrue(ses, f"no correction stock entry; status={sc.status} error={sc.error}")
		se = frappe.get_doc("Stock Entry", ses[0])
		row = se.items[0]
		_p("R3 SE", se.name, se.stock_entry_type, "qty", row.qty, "basic_rate", row.basic_rate,
			"basic_amount", row.basic_amount, "SLE", _sles(se.name), "Bin", _bin(SC_ITEM, self.wh), "start", start)
		self.assertAlmostEqual(flt(row.qty), 0.75, places=3)
		self.assertAlmostEqual(flt(row.basic_amount), 0.75 * flt(row.basic_rate), places=2,
			msg=f"amount {row.basic_amount} != 0.75*rate {0.75 * flt(row.basic_rate)}")
		# R4 normal cancel on the same doc
		sc.cancel()
		sc.reload()
		_p("R4 normal cancel: SC docstatus", sc.docstatus, "SE docstatus", frappe.db.get_value("Stock Entry", se.name, "docstatus"),
			"SLE", _sles(se.name), "Bin", _bin(SC_ITEM, self.wh))
		self.assertEqual(_bin(SC_ITEM, self.wh), start, "Bin not restored after Stock Correction cancel")

	# R3b retry recursion (bounded)
	def test_r3b_stock_correction_retry_recursion_bounded(self):
		from ury.ury.doctype.stock_correction import stock_correction as scm

		start = _bin(SC3B_ITEM, self.wh)
		sc = self._correction(SC3B_ITEM, start - 1)
		calls = {"n": 0}

		class _Stop(BaseException):
			pass

		def forced(*a, **k):
			calls["n"] += 1
			if calls["n"] >= 6:
				raise _Stop()
			raise frappe.ValidationError("forced non-lock error (missing account)")

		orig = scm.get_stock_balance_for
		scm.get_stock_balance_for = forced
		try:
			try:
				sc.create_stock_entries()
			except _Stop:
				pass
		finally:
			scm.get_stock_balance_for = orig
		_p("R3b create_stock_entries invocations after one non-lock failure (capped at 6):", calls["n"])
		self.assertLessEqual(calls["n"], 1, "non-lock failure retried recursively (unbounded, cut at 6)")

	# R4 (cancel where SE cancel fails)
	def test_r4_stock_correction_cancel_when_stock_entry_cancel_fails(self):
		start = _bin(SC4_ITEM, self.wh)
		sc = self._correction(SC4_ITEM, start + 5)
		try:
			sc.submit()
		except Exception as e:
			_p("R4b submit exception", type(e).__name__, str(e)[:300])
		sc.reload()
		ses = [r.stock_entry for r in sc.correction_stock_entries]
		if not ses:
			self.skipTest(f"SKIPPED: correction SE not created; status={sc.status} error={sc.error}")
		# consume the received stock so cancelling the receipt would cause negative stock
		out = frappe.get_doc({
			"doctype": "Stock Entry", "stock_entry_type": "Material Issue", "company": CO,
			"items": [{"item_code": SC4_ITEM, "s_warehouse": self.wh, "qty": _bin(SC4_ITEM, self.wh)}],
		})
		out.insert()
		out.submit()
		frappe.db.commit()
		_p("R4b Bin before cancel", _bin(SC4_ITEM, self.wh), "start", start)
		try:
			sc.cancel()
		except Exception as e:
			_p("R4b cancel raised", type(e).__name__, str(e)[:300])
		sc.reload()
		se_ds = frappe.db.get_value("Stock Entry", ses[0], "docstatus")
		_p("R4b SE rows", frappe.get_all("Stock Entry Detail", filters={"parent": ses[0]}, fields=["qty", "s_warehouse", "t_warehouse"]),
			"SE SLE", _sles(ses[0]), "out SLE", _sles(out.name), "Bin SLE sum", sum(x.actual_qty for x in frappe.get_all("Stock Ledger Entry", filters={"item_code": SC4_ITEM, "is_cancelled": 0}, fields=["actual_qty"])))
		_p("R4b SC docstatus", sc.docstatus, "SE docstatus", se_ds, "Bin", _bin(SC4_ITEM, self.wh))
		self.assertFalse(sc.docstatus == 2 and se_ds == 1,
			"Stock Correction cancelled while its Stock Entry is still submitted (failure swallowed)")

	# R5 TEST-02
	def test_r5_wastage_capture_approve_real_db(self):
		name = "_AUDIT-BO-IA-1"
		if not frappe.db.exists("URY Issue Authorization", name):
			ia = frappe.get_doc({
				"doctype": "URY Issue Authorization", "name": name, "plan": "_x", "plan_approval_hash": "x",
				"branch": BR, "company": CO, "department": "_x", "component_item": RAW, "stock_uom": "Kg",
				"status": "Authorized", "authorized_qty": 10,
			})
			ia.db_insert()
		from ury.ury.api.ury_wastage import approve_wastage, capture_wastage

		err = None
		w = None
		try:
			w = capture_wastage(name, 1.5, "Spoilage", branch=BR, company=CO)
			_p("R5 captured", w.name, w.status)
			w = approve_wastage(w.name)
			_p("R5 approved", w.name, w.status)
		except Exception as e:
			err = e
			_p("R5 exception", type(e).__name__, str(e)[:300])
		self.assertIsNone(err, f"wastage flow raised {type(err).__name__}: {err}")

	# R6 PROD-04
	def test_r6_manufacture_without_work_order_rejected(self):
		cfg = frappe.get_all("DocType", filters={"name": "URY Item Production Configuration"})
		_p("R6 config doctype exists", bool(cfg))
		if cfg:
			meta = frappe.get_meta("URY Item Production Configuration")
			_p("R6 config fields", [f.fieldname for f in meta.fields])
			doc = {"doctype": "URY Item Production Configuration", "item": PREP, "branch": BR,
				"production_policy": "PRE_PRODUCED", "sourcing_mode": "IN_HOUSE", "active": 1}
			try:
				d = frappe.get_doc({k: v for k, v in doc.items() if k == "doctype" or meta.has_field(k)})
				d.insert(ignore_mandatory=True)
				_p("R6 config created", d.name)
			except Exception as e:
				_p("R6 config create failed", type(e).__name__, str(e)[:300])
		se = frappe.get_doc({
			"doctype": "Stock Entry", "stock_entry_type": "Manufacture", "company": CO,
			"from_warehouse": self.wh, "to_warehouse": self.wh, "fg_completed_qty": 1,
			"items": [
				{"item_code": PREP_RM, "s_warehouse": self.wh, "qty": 1, "basic_rate": 100},
				{"item_code": PREP, "t_warehouse": self.wh, "qty": 1, "basic_rate": 100, "is_finished_item": 1},
			],
		})
		rejected = False
		try:
			se.insert()
			se.submit()
			_p("R6 Manufacture SE without work order SUBMITTED", se.name, "docstatus", se.docstatus)
		except Exception as e:
			rejected = True
			_p("R6 rejected", type(e).__name__, str(e)[:300])
		self.assertTrue(rejected, "Manufacture SE for pre-produced item accepted without Work Order")
