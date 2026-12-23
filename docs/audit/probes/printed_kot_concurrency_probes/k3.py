import sys; sys.path.insert(0,".")
from lib import *
import os, time
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
sys.path[:0]=["/home/ubuntu/frappe/benches/uryaudit/apps/frappe","/home/ubuntu/frappe/benches/uryaudit/apps/ury"]
import frappe; frappe.init(site="uryaudit.localhost"); frappe.connect()
A1,A2="audit_a1@example.com","audit_a2@example.com"
MP="ury.ury.doctype.ury_order.ury_order."
def P(*a): print("K3>",*a,flush=True)
sA,sB=login(A1),login(A2)
import ury.ury.api.ury_kot_reprint as R
printed=[]
R.print_kot=lambda printer,inv,fmt,doc=None,production_unit=None: (printed.append([(i.item_code,i.qty) for i in doc.items]) or True)
R._full_ticket_rows=lambda pos_invoice,takeaway:[frappe._dict(printer="FAKE",custom_kot_reprint_format="Fake",custom_block_takeaway_kot=0)]
def sync2(s,u,items,tb,inv,lmt):
    return call(s,MP+"sync_order",items=[{"item":i,"item_name":i,"qty":q,"comment":""} for i,q in items],cashier=u,owner=u,mode_of_payment="Cash",customer=CUST,no_of_pax=2,last_invoice=inv,waiter=u,pos_profile=PROFILE,table=tb,invoice=inv,order_type="Dine In",room="_Audit Probe Room",last_modified_time=lmt)
for off in (0.0,0.1,0.2,0.3,0.4,0.5,0.7,1.5):
    tb="_Audit T1"; frappe.db.sql("update `tabURY Table` set occupied=0 where name=%s",tb); frappe.db.commit()
    c,j=sync2(sA,A1,[("_AUDIT-A",2),("_AUDIT-B",1),("_AUDIT-C",1)],tb,None,None); inv=j["message"]["name"]
    jcall(sA,"ury.ury.api.ury_print.qz_print_update",invoice=inv); frappe.db.rollback(); lm=str(frappe.db.get_value("POS Invoice",inv,"modified"))
    printed.clear(); res={}
    def void(): res["void"]=sync2(sB,A2,[("_AUDIT-A",2),("_AUDIT-C",1)],tb,inv,lm)[0]
    t=threading.Thread(target=void); t.start(); time.sleep(off)
    frappe.db.rollback(); frappe.set_user(A1)
    try: res["rp"]=R.reprint_kot(inv)
    except Exception as e: res["rp"]="EXC "+type(e).__name__+" "+str(e)[:80]
    t.join(); frappe.set_user("Administrator"); frappe.db.rollback()
    fin=[(r.item_code,r.qty) for r in frappe.get_all("POS Invoice Item",filters={"parent":inv},fields=["item_code","qty"],order_by="idx")]
    P("offset %.2f"%off,inv,"void http",res.get("void"),"reprint",res.get("rp"),"| REPRINT LINES",printed,"| FINAL LINES",fin,"| STALE" if printed and printed[0]!=fin else "| consistent")
