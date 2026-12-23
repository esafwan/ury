import sys; sys.path.insert(0,".")
from lib import *
import os
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
sys.path[:0]=["/home/ubuntu/frappe/benches/uryaudit/apps/frappe","/home/ubuntu/frappe/benches/uryaudit/apps/ury"]
import frappe; frappe.init(site="uryaudit.localhost"); frappe.connect()
for r in frappe.get_all("POS Invoice",filters={"pos_profile":PROFILE},fields=["name","owner","docstatus","order_type","restaurant_table","grand_total","paid_amount","invoice_printed","conversion_rate","currency","status","consolidated_invoice"],order_by="creation"): print(r)
s1=login("audit_a1@example.com")
c,j=jcall(s1,"ury.ury.doctype.ury_order.ury_order.make_invoice",customer=CUST,payments=[{"mode_of_payment":"Cash","amount":150}],cashier="audit_a1@example.com",pos_profile=PROFILE,owner="audit_a1@example.com",table=None,invoice="AUDP-00016")
print(c,(j.get("exc") or "")[-1500:])
