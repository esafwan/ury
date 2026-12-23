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
print("== C1c: double-tap make_invoice on same invoice")
purge()
code,j=sync(s1,[("_AUDIT-A",2)],table="_Audit T3",user=A1); inv=j["message"]["name"]
frappe.db.set_value("POS Invoice",inv,"invoice_printed",1); frappe.db.commit()
def pay(s,u): return jcall(s,"ury.ury.doctype.ury_order.ury_order.make_invoice",customer=CUST,payments=[{"mode_of_payment":"Cash","amount":200}],cashier=u,pos_profile=PROFILE,owner=u,table="_Audit T3",invoice=inv)
res=race([lambda:pay(s1,A1),lambda:pay(s1,A1)])
for r in res: print(r[0],short(r[1]))
invs,kots=state(); print("invoices",json.dumps(invs,default=str))
print("payment entries/GL:",frappe.db.count("GL Entry",{"voucher_no":inv}), "sles", frappe.db.count("Stock Ledger Entry",{"voucher_no":inv}))
print("== C1c2: double-tap from two different cashier sessions")
purge()
code,j=sync(s1,[("_AUDIT-A",2)],table="_Audit T4",user=A1); inv=j["message"]["name"]
frappe.db.set_value("POS Invoice",inv,"invoice_printed",1); frappe.db.commit()
res=race([lambda:pay(s1,A1),lambda:pay(s2,A2)])
for r in res: print(r[0],short(r[1]))
invs,kots=state(); print("invoices",json.dumps(invs,default=str))
print("GL entries",frappe.db.count("GL Entry",{"voucher_no":inv,"is_cancelled":0}))
purge()
