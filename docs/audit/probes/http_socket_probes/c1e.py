import sys; sys.path.insert(0,"."); from lib import *
import os
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
import frappe; frappe.init(site="uryaudit.localhost"); frappe.connect()
def state(table=None):
    frappe.db.rollback()
    invs=frappe.get_all("POS Invoice",filters={"pos_profile":PROFILE},fields=["name","docstatus","restaurant_table","order_type","grand_total","paid_amount","custom_ury_order_number","invoice_printed","status","waiter"],order_by="creation")
    for i in invs: i["items"]=[(r.item_code,r.qty) for r in frappe.get_all("POS Invoice Item",filters={"parent":i.name},fields=["item_code","qty"])]; i["pay"]=[(p.mode_of_payment,p.amount) for p in frappe.get_all("Sales Invoice Payment",filters={"parent":i.name},fields=["mode_of_payment","amount"])]
    kots=[(k.name,k.invoice,k.type,k.order_no,k.docstatus) for k in frappe.get_all("URY KOT",filters={"pos_profile":PROFILE},fields=["name","invoice","type","order_no","docstatus"],order_by="creation")]
    return invs,kots
def purge():
    frappe.db.rollback()
    for k in frappe.get_all("URY KOT",filters={"pos_profile":PROFILE},pluck="name"):
        frappe.db.delete("URY KOT Items",{"parent":k}); frappe.db.delete("URY KOT",{"name":k})
    for i in frappe.get_all("POS Invoice",filters={"pos_profile":PROFILE},pluck="name"):
        for dt in ("POS Invoice Item","Sales Invoice Payment","Sales Taxes and Charges"): frappe.db.delete(dt,{"parent":i})
        frappe.db.delete("POS Invoice",{"name":i})
    frappe.db.sql("update `tabURY Table` set occupied=0, latest_invoice_time=null where branch=%s",BR); frappe.db.commit()
purge()
A1,A2="audit_staff@example.com","audit_cashier_only@example.com"
s1,s2=login(A1),login(A2)
print("== C1e: same terminal double-tap sync_order (identical payload, new table order)")
res=race([lambda:sync(s1,[("_AUDIT-A",1)],table="_Audit T5",user=A1) for _ in range(2)])
for r in res: print(r[0],short(r[1]))
invs,kots=state(); print([(i["name"],i["restaurant_table"],i["items"]) for i in invs]); print(kots)
purge()
u=frappe.get_doc("URY Production Unit",{"production":"_Audit Probe Unit"}); u.set("printer_settings",[]); u.save(ignore_permissions=True)
frappe.db.delete("URY Ordering Session",{"ordering_profile":"_Audit Self Order Profile"}); frappe.db.commit(); print("cleanup done")
