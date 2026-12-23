import os
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
import frappe
from frappe.utils.password import update_password
frappe.init(site="uryaudit.localhost"); frappe.connect(); frappe.set_user("Administrator")
for u in ("audit_staff@example.com","audit_cashier_only@example.com"):
    update_password(u, os.environ["URYAUDIT_LOCALHOST_ADMIN_PASSWORD"])
    user=frappe.get_doc("User",u)
    for r in ("URY Captain","URY Cashier"):
        if r not in frappe.get_roles(u): user.add_roles(r)
frappe.db.commit(); print("ok")
