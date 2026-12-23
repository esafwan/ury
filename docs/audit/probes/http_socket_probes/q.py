import os
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
import frappe
frappe.init(site="uryaudit.localhost"); frappe.connect()
print(frappe.get_all("URY User",filters={"parenttype":"Branch"},fields=["parent","user"]))
print(frappe.get_all("Branch",pluck="name"), frappe.db.count("Item"), frappe.db.count("Company"))
print(frappe.get_all("User",filters={"name":["like","audit%"]},pluck="name"))
