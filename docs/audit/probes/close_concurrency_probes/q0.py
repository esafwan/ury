import os,sys
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
sys.path[:0]=["/home/ubuntu/frappe/benches/uryaudit/apps/frappe","/home/ubuntu/frappe/benches/uryaudit/apps/ury"]
import frappe; frappe.init(site="uryaudit.localhost"); frappe.connect()
P="_Audit Probe POS Profile"
print(frappe.get_all("POS Opening Entry",filters={"pos_profile":P},fields=["name","status","docstatus","user","period_start_date"]))
print(frappe.get_all("POS Closing Entry",fields=["name","docstatus","status"]))
print(frappe.db.count("POS Invoice",{"pos_profile":P}), frappe.db.count("POS Invoice"), frappe.db.count("Sales Invoice"))
print(frappe.get_all("POS Invoice",filters={"pos_profile":P},fields=["name","docstatus","status","consolidated_invoice"],limit=20))
print([ (r.mode_of_payment,r.default) for r in frappe.get_doc("POS Profile",P).payments])
print(frappe.get_all("POS Invoice Merge Log",fields=["name","docstatus"]))
print(frappe.db.get_single_value("Selling Settings","customer_group"))
print(frappe.db.get_value("Company","_Test Company",["default_cash_account","default_bank_account","round_off_account","round_off_cost_center"]))
print(frappe.db.get_value("Mode of Payment Account",{"parent":"Card","company":"_Test Company"},"default_account"), frappe.db.get_value("Mode of Payment Account",{"parent":"Cash","company":"_Test Company"},"default_account"))
print(frappe.db.get_value("POS Profile",P,["write_off_account","company"]))
print(frappe.conf.get("ury_pos_use_merge") , frappe.db.get_single_value("Accounts Settings","use_sales_invoice_in_pos") if frappe.db.has_column("Accounts Settings","use_sales_invoice_in_pos") else "no-col")
