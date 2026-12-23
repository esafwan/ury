import os
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
import frappe
frappe.init(site="uryaudit.localhost"); frappe.connect()
e=frappe.get_all("Error Log",filters={"method":["like","URY KOT print%"]},fields=["error"],order_by="creation desc",limit=1)[0]
print(e.error[:1800])
print(frappe.db.count("URY Print Job"), frappe.db.count("Error Log",{"method":["like","URY KOT print%"]}))
print([ (p.parent,p.role,p.read) for p in frappe.get_all("DocPerm",filters={"parent":"URY Print Job"},fields=["parent","role","read"])])
