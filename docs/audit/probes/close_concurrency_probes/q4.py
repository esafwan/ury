import os,sys
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
sys.path[:0]=["/home/ubuntu/frappe/benches/uryaudit/apps/frappe","/home/ubuntu/frappe/benches/uryaudit/apps/ury"]
import frappe; frappe.init(site="uryaudit.localhost"); frappe.connect(); frappe.set_user("Administrator")
for n in frappe.get_all("POS Closing Entry",filters={"docstatus":0},pluck="name"): frappe.delete_doc("POS Closing Entry",n,force=1); print("deleted draft",n)
frappe.db.commit()
print(frappe.get_all("POS Opening Entry",fields=["name","status","docstatus"]))
