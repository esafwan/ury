import sys; sys.path.insert(0,"."); from lib import *
import os
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
import frappe; frappe.init(site="uryaudit.localhost"); frappe.connect()
SO="ury.ury.api.self_ordering."
def show(tag,r,n=500):
    c,j=r; print(f"[{tag}] HTTP {c}", json.dumps(j,default=str)[:n]); return j
staff=login("audit_staff@example.com")
tok=jcall(staff,SO+"generate_qr_token",profile="_Audit Self Order Profile",table="_Audit T5")[1]["message"]
ptok=jcall(staff,SO+"generate_qr_token",profile="_Audit Self Order Profile")[1]["message"]
g=requests.Session(); g.headers.update(H)   # Guest, no cookie
show("guest generate_qr_token (staff only)", jcall(g,SO+"generate_qr_token",profile="_Audit Self Order Profile",table="_Audit T5"),250)
ctx=show("guest get_ordering_context(table QR)",jcall(g,SO+"get_ordering_context",token=tok),700)["message"]; S=ctx["session"]
menu=show("guest get_customer_menu",jcall(g,SO+"get_customer_menu",session=S),700)
show("guest get_customer_product _AUDIT-A (add-ons)",jcall(g,SO+"get_customer_product",session=S,item_code="_AUDIT-A"),900)
show("guest get_customer_product off-menu Item",jcall(g,SO+"get_customer_product",session=S,item_code="Dummy-Not-On-Menu"),250)
show("guest get_item_availability (MENU-03)",jcall(g,"ury.ury.api.ury_availability.get_item_availability",item_code="_AUDIT-A",branch=ctx["branch"],company=ctx["company"]),400)
show("guest get_item_availability via GET",(lambda r:(r.status_code,r.json()))(g.get(BASE+"/api/method/ury.ury.api.ury_availability.get_item_availability",params=dict(item_code="_AUDIT-A",branch=ctx["branch"],company=ctx["company"]))),300)
show("bad session",jcall(g,SO+"get_customer_menu",session="x"*64),200)
print("-- tampering: client price + add-ons")
inv=show("guest add_customer_items (rate=1, addons=[_AUDIT-C], qty 2 of A)",jcall(g,SO+"add_customer_items",session=S,items=[{"item":"_AUDIT-A","qty":2,"comment":"x","rate":1,"price_list_rate":1,"discount_percentage":100,"addons":[{"item":"_AUDIT-C","qty":1}],"add_ons":["_AUDIT-C"]}]),1200)
print("-- DB view"); frappe.db.rollback()
sess=frappe.get_all("URY Ordering Session",filters={"table":"_Audit T5"},fields=["name","invoice"],order_by="creation desc",limit=1)[0]; print(sess)
def dump():
    frappe.db.rollback()
    for i in frappe.get_all("POS Invoice",filters={"restaurant_table":"_Audit T5","docstatus":0},fields=["name","grand_total","order_type","custom_order_source","custom_ordering_session","customer"]):
        print(" invoice",i,[(r.item_code,r.qty,r.rate,r.discount_percentage) for r in frappe.get_all("POS Invoice Item",filters={"parent":i.name},fields=["item_code","qty","rate","discount_percentage"])])
    print(" kots",[(k.name,k.invoice,k.type,k.order_no,[(x.item,x.quantity) for x in frappe.get_all("URY KOT Items",filters={"parent":k.name},fields=["item","quantity"])]) for k in frappe.get_all("URY KOT",filters={"invoice":["like","AUDP%"],"restaurant_table":"_Audit T5"},fields=["name","invoice","type","order_no"])])
dump()
print("-- duplicate submit: same payload twice sequentially")
show("2nd identical add_customer_items",jcall(g,SO+"add_customer_items",session=S,items=[{"item":"_AUDIT-B","qty":1,"comment":""}]),300)
show("3rd identical (double tap)",jcall(g,SO+"add_customer_items",session=S,items=[{"item":"_AUDIT-B","qty":1,"comment":""}]),300)
dump()
print("-- duplicate submit: concurrent double tap, fresh pickup session")
pc=jcall(g,SO+"get_ordering_context",token=ptok)[1]["message"]; S2=pc["session"]
res=race([lambda:jcall(g,SO+"add_customer_items",session=S2,items=[{"item":"_AUDIT-C","qty":1,"comment":""}]) for _ in range(2)])
for r in res: print("  ",r[0],json.dumps(r[1],default=str)[:300])
frappe.db.rollback()
for i in frappe.get_all("POS Invoice",filters={"custom_ordering_session":["like","%"],"order_type":"Take Away","pos_profile":PROFILE,"docstatus":0},fields=["name","grand_total","custom_ury_order_number"]):
    print(" pickup invoice",i,[(r.item_code,r.qty,r.rate) for r in frappe.get_all("POS Invoice Item",filters={"parent":i.name},fields=["item_code","qty","rate"])])
print("-- invalid qty / foreign item / many")
show("negative qty",jcall(g,SO+"add_customer_items",session=S,items=[{"item":"_AUDIT-A","qty":-1}]),250)
show("fractional qty 0.001",jcall(g,SO+"add_customer_items",session=S,items=[{"item":"_AUDIT-C","qty":0.001}]),250)
show("off-menu item",jcall(g,SO+"add_customer_items",session=S,items=[{"item":"Dummy-Not-On-Menu","qty":1}]),250)
show("get_customer_order",jcall(g,SO+"get_customer_order",session=S),600)
