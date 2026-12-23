import sys; sys.path.insert(0,".")
import os
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
sys.path[:0]=["/home/ubuntu/frappe/benches/uryaudit/apps/frappe","/home/ubuntu/frappe/benches/uryaudit/apps/ury"]
import frappe; frappe.init(site="uryaudit.localhost"); frappe.connect(); frappe.set_user("Administrator")
P="_Audit Probe POS Profile"
for c in frappe.get_all("POS Closing Entry",filters={"pos_profile":P,"docstatus":1},pluck="name"):
    d=frappe.get_doc("POS Closing Entry",c); d.cancel(); print("cancelled",c)
for c in frappe.get_all("POS Closing Entry",filters={"pos_profile":P},pluck="name"): frappe.delete_doc("POS Closing Entry",c,force=1,ignore_permissions=True)
for o in frappe.get_all("POS Opening Entry",filters={"pos_profile":P,"docstatus":1,"status":"Open"},pluck="name"):
    d=frappe.get_doc("POS Opening Entry",o); d.cancel(); print("cancelled open",o)
invs=frappe.get_all("POS Invoice",filters={"pos_profile":P},pluck="name")
print("invoices",len(invs),"GL for them",frappe.db.count("GL Entry",{"voucher_no":["in",invs or ["x"]]}),"SLE",frappe.db.count("Stock Ledger Entry",{"voucher_no":["in",invs or ["x"]]}))
for k in frappe.get_all("URY KOT",filters={"pos_profile":P},pluck="name"):
    frappe.db.delete("URY KOT Items",{"parent":k}); frappe.db.delete("URY KOT",{"name":k})
for i in invs:
    for dt in ("POS Invoice Item","Sales Invoice Payment","Sales Taxes and Charges"): frappe.db.delete(dt,{"parent":i})
    frappe.db.delete("POS Invoice",{"name":i})
frappe.db.sql("update `tabURY Table` set occupied=0, latest_invoice_time=null where branch='_Audit Probe Branch'")
frappe.db.commit(); print("reset done")
