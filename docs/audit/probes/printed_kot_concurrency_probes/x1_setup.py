import os,sys
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
sys.path[:0]=["/home/ubuntu/frappe/benches/uryaudit/apps/frappe","/home/ubuntu/frappe/benches/uryaudit/apps/ury"]
import frappe; frappe.init(site="uryaudit.localhost"); frappe.connect(); frappe.set_user("Administrator")
from frappe.permissions import add_permission, update_permission_property
CO="_Test Company"; P="_Audit Probe POS Profile"; A1="audit_a1@example.com"; BR="_Audit Probe Branch"
# Card MoP
if not frappe.db.exists("Mode of Payment","Card"):
    frappe.get_doc({"doctype":"Mode of Payment","mode_of_payment":"Card","type":"Bank"}).insert()
mop=frappe.get_doc("Mode of Payment","Card")
bank=frappe.db.get_value("Account",{"company":CO,"is_group":0,"account_type":"Bank"},"name")
print("bank acct",bank)
if not any(a.company==CO for a in mop.accounts):
    mop.append("accounts",{"company":CO,"default_account":bank}); mop.save()
p=frappe.get_doc("POS Profile",P)
if not any(r.mode_of_payment=="Card" for r in p.payments):
    p.append("payments",{"mode_of_payment":"Card"}); p.save(ignore_permissions=True)
for dt,pts in {"POS Closing Entry":("select","read","write","create","submit","cancel"),"POS Opening Entry":("select","read","write","create","submit"),"POS Invoice":("select","read","write","create","submit","cancel"),"Sales Invoice":("select","read")}.items():
    if not frappe.db.exists("Custom DocPerm",{"parent":dt,"role":"URY Cashier","permlevel":0}): add_permission(dt,"URY Cashier",0)
    for q in pts: update_permission_property(dt,"URY Cashier",0,q,1)
# reset: remove stale open entries, create A1 opening
for o in frappe.get_all("POS Opening Entry",filters={"pos_profile":P,"status":"Open","docstatus":1},pluck="name"):
    d=frappe.get_doc("POS Opening Entry",o); d.cancel() if hasattr(d,"cancel") else None
frappe.db.commit()
print("POS Settings invoice_type:",frappe.db.get_single_value("POS Settings","invoice_type"))
frappe.set_user(A1)
e=frappe.new_doc("POS Opening Entry"); e.pos_profile=P; e.user=A1; e.company=CO; e.period_start_date=frappe.utils.get_datetime(); e.branch=BR
e.set("balance_details",[{"mode_of_payment":"Cash","opening_amount":1000},{"mode_of_payment":"Card","opening_amount":0}])
e.insert(ignore_permissions=True); e.submit(); frappe.db.commit()
print("opening",e.name,e.status,e.period_start_date)
