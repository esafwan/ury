import sys; sys.path.insert(0,".")
from lib import *
import os, time
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
sys.path[:0]=["/home/ubuntu/frappe/benches/uryaudit/apps/frappe","/home/ubuntu/frappe/benches/uryaudit/apps/ury"]
import frappe; frappe.init(site="uryaudit.localhost"); frappe.connect()
A1,A2="audit_a1@example.com","audit_a2@example.com"
MP="ury.ury.doctype.ury_order.ury_order."
def P(*a): print("X1b>",*a,flush=True)
s1,s2=login(A1),login(A2)
st=json.load(open("x1_state.json")); old=st["closing"]
# 1 React retry reuses the same draft
r=s1.put(BASE+"/api/resource/POS Closing Entry/"+old,json={"docstatus":1}); P("retry submit of SAME stale draft (React pendingCloseDoc path):",r.status_code,(r.json().get("exception") or "")[:200])
frappe.db.rollback(); d=frappe.get_doc("POS Closing Entry",old); P("stale draft docstatus",d.docstatus,"pos_invoices rows",len(d.pos_invoices))
# 2 discard stale draft, recreate (quiet period) like cashier pressing close again
r=s1.delete(BASE+"/api/resource/POS Closing Entry/"+old); P("delete stale draft",r.status_code)
oe=frappe.get_all("POS Opening Entry",filters={"status":"Open","docstatus":1,"pos_profile":PROFILE},fields=["name","period_start_date"])[0]
start=str(oe.period_start_date); end=frappe.utils.now_datetime().strftime("%Y-%m-%d %H:%M:%S.%f")
c,j=call(s1,"erpnext.accounts.doctype.pos_closing_entry.pos_closing_entry.get_invoices",start=start,end=end,pos_profile=PROFILE,user=A1); m=j["message"]
exp={p["mode_of_payment"]:p["amount"] for p in m["payments"]}
P("get_invoices (A1)",len(m["invoices"]),sorted(i["name"] for i in m["invoices"]),"payments",m["payments"],"grand",sum(i["grand_total"] for i in m["invoices"]))
recon=[{"mode_of_payment":"Cash","opening_amount":1000,"expected_amount":1000+exp.get("Cash",0),"closing_amount":1000+exp.get("Cash",0),"difference":0},{"mode_of_payment":"Card","opening_amount":0,"expected_amount":exp.get("Card",0),"closing_amount":exp.get("Card",0),"difference":0}]
doc=dict(doctype="POS Closing Entry",pos_profile=PROFILE,pos_opening_entry=oe.name,user=A1,company=CO,period_start_date=start,period_end_date=end,posting_date=end[:10],posting_time=end[11:19],payment_reconciliation=recon,grand_total=sum(i["grand_total"] for i in m["invoices"]),net_total=sum(i["net_total"] for i in m["invoices"]),total_quantity=sum(i["total_qty"] for i in m["invoices"]))
r=s1.post(BASE+"/api/resource/POS Closing Entry",json=doc); ce=r.json()["data"]; P("insert",r.status_code,ce["name"],"rows",len(ce["pos_invoices"]))
r=s1.put(BASE+"/api/resource/POS Closing Entry/"+ce["name"],json={"docstatus":1}); P("submit",r.status_code,(r.json().get("data",{}).get("status") if r.status_code==200 else r.text[:500]))
t0=time.time()
for i in range(60):
    time.sleep(2); frappe.db.rollback(); stt=frappe.db.get_value("POS Closing Entry",ce["name"],["status","docstatus"])
    P("poll",int(time.time()-t0),"s status",stt)
    if stt[0] in ("Submitted","Failed"): break
# 3 post-close: can anyone still sell/pay against the closed shift?
inv=jcall(s1,MP+"sync_order",items=[{"item":"_AUDIT-C","item_name":"_AUDIT-C","qty":1,"comment":""}],cashier=A1,owner=A1,mode_of_payment="Cash",customer=CUST,no_of_pax=1,last_invoice=None,waiter=A1,pos_profile=PROFILE,table=None,invoice=None,order_type="Take Away",room=None)
P("post-close sync_order",inv[0],short(inv[1]))
if inv[0]==200:
    n=inv[1]["message"]["name"]; r=jcall(s1,MP+"make_invoice",customer=CUST,payments=[{"mode_of_payment":"Cash","amount":30}],cashier=A1,pos_profile=PROFILE,owner=A1,table=None,invoice=n); P("post-close make_invoice",n,r[0],short(r[1]))
json.dump({"closing":ce["name"],"old_closing":old,"opening":oe.name,"start":start},open("x1_state2.json","w"))
