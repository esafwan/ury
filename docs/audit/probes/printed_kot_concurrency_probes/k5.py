import sys; sys.path.insert(0,".")
from lib import *
import os
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
sys.path[:0]=["/home/ubuntu/frappe/benches/uryaudit/apps/frappe","/home/ubuntu/frappe/benches/uryaudit/apps/ury"]
import frappe; frappe.init(site="uryaudit.localhost"); frappe.connect()
def P(*a): print("K5>",*a,flush=True)
sA=login("audit_a1@example.com"); sAd=login("Administrator")
INV=sys.argv[1:]
def view(label,s):
    c,j=jcall(s,"ury.ury.api.ury_kot_display.kot_list"); 
    if c!=200: P(label,c,str(j)[:200]); return
    ks=[k for k in j["message"]["KOT"] if k["invoice"] in INV]
    P(label,"total shown",len(j["message"]["KOT"]),"for probe invoices:")
    for k in sorted(ks,key=lambda k:k["name"]): P("   ",k["invoice"],k["name"],k["type"],k.get("verified"),[(i["item"],i["quantity"],i.get("cancelled_qty"),i.get("state")) for i in k["kot_items"]])
view("KDS before manager confirm (A1 view)",sA)
frappe.db.rollback()
for k in frappe.get_all("URY KOT",filters={"invoice":["in",INV],"type":["in",["Partially cancelled","Cancelled"]],"verified":0},pluck="name"):
    c,j=jcall(sAd,"ury.ury.api.ury_kot_display.confirm_cancel_kot",name=k); P("confirm_cancel_kot",k,c,str(j)[:100])
view("KDS after manager confirm (A1 view)",sA)
frappe.db.rollback()
for i in INV: P(i,"final invoice lines",[(r.item_code,r.qty) for r in frappe.get_all("POS Invoice Item",filters={"parent":i},fields=["item_code","qty"])],"docstatus",frappe.db.get_value("POS Invoice",i,"docstatus"))
