import sys; sys.path.insert(0,".")
from lib import *
import os, time, datetime, threading
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
sys.path[:0]=["/home/ubuntu/frappe/benches/uryaudit/apps/frappe","/home/ubuntu/frappe/benches/uryaudit/apps/ury"]
import frappe; frappe.init(site="uryaudit.localhost"); frappe.connect()
A1,A2="audit_a1@example.com","audit_a2@example.com"
MP="ury.ury.doctype.ury_order.ury_order."
def P(*a): print("X1>",*a,flush=True)
s1,s2=login(A1),login(A2)
LOG=[]
def newinv(s,user,items,table=None,order_type="Dine In",invoice=None,last=None):
    c,j=jcall(s,"ury.ury.doctype.ury_order.ury_order.sync_order",items=[{"item":i,"item_name":i,"qty":q,"comment":""} for i,q in items],cashier=user,owner=user,mode_of_payment="Cash",customer=CUST,no_of_pax=2,last_invoice=last,waiter=user,pos_profile=PROFILE,table=table,invoice=invoice,order_type=order_type,room="_Audit Probe Room" if table else None)
    if c!=200: P("sync_order FAIL",c,short(j)); return None
    return j["message"]["name"]
def mark_printed(inv): frappe.db.rollback(); frappe.db.set_value("POS Invoice",inv,"invoice_printed",1); frappe.db.commit()
def pay(s,user,inv,payments,table=None,disc=None):
    kw=dict(customer=CUST,payments=payments,cashier=user,pos_profile=PROFILE,owner=user,table=table,invoice=inv)
    if disc: kw["additionalDiscount"]=disc
    c,j=jcall(s,MP+"make_invoice",**kw); return c,short(j)
def snap(inv):
    frappe.db.rollback(); d=frappe.db.get_value("POS Invoice",inv,["name","owner","docstatus","status","grand_total","rounded_total","rounding_adjustment","paid_amount","change_amount","order_type","posting_time","consolidated_invoice","creation"],as_dict=1)
    d["pay"]=[(p.mode_of_payment,p.amount) for p in frappe.get_all("Sales Invoice Payment",filters={"parent":inv},fields=["mode_of_payment","amount"],order_by="idx")]
    return d
rec=[]  # (label, inv)
def mk(label,s,user,items,pays,table=None,ot="Dine In",disc=None,creator=None,cs=None):
    cs=cs or s; creator=creator or user
    inv=newinv(cs,creator,items,table=table,order_type=ot)
    if not inv: return None
    mark_printed(inv)
    r=pay(s,user,inv,pays,table=table,disc=disc); P(label,inv,"created by",creator,"paid by",user,r)
    rec.append((label,inv)); return inv
frappe.db.set_value("POS Profile",PROFILE,"custom_enable_kot_reprint",1); frappe.db.commit()
P("== PRE-CLOSE INVOICES")
mk("I1 takeaway exact cash",s1,A1,[("_AUDIT-A",2)],[{"mode_of_payment":"Cash","amount":200}],ot="Take Away")
mk("I2 dine-in cash w/ change",s1,A1,[("_AUDIT-A",2)],[{"mode_of_payment":"Cash","amount":250}],table="_Audit T1",creator=A2,cs=s2)
mk("I3 dine-in cash+card",s1,A1,[("_AUDIT-A",2),("_AUDIT-C",1)],[{"mode_of_payment":"Cash","amount":100},{"mode_of_payment":"Card","amount":130}],table="_Audit T2",creator=A2,cs=s2)
# I4 void attempt
v=newinv(s1,A1,[("_AUDIT-B",1)],order_type="Take Away")
c,j=jcall(s1,MP+"cancel_order",invoice_id=v,reason="customer left"); P("I4 void attempt",v,c,short(j),"docstatus",snap(v)["docstatus"]); rec.append(("I4 void",v))
# I5 dine in KOT fired, void item after firing, refire via reprint
i5=newinv(s2,A2,[("_AUDIT-A",2),("_AUDIT-B",1)],table="_Audit T3")
frappe.db.rollback(); P("I5 KOTs after first fire",[(k.name,k.type,k.docstatus) for k in frappe.get_all("URY KOT",filters={"invoice":i5},fields=["name","type","docstatus"],order_by="creation")])
newinv(s2,A2,[("_AUDIT-A",2)],table="_Audit T3",invoice=i5,last=i5)   # void B
newinv(s2,A2,[("_AUDIT-A",2),("_AUDIT-C",1)],table="_Audit T3",invoice=i5,last=i5)  # add C -> fire
c,j=jcall(s2,"ury.ury.api.ury_kot_reprint.reprint_kot",invoice_number=i5); P("I5 reprint_kot",c,str(j)[:300])
frappe.db.rollback()
for k in frappe.get_all("URY KOT",filters={"invoice":i5},fields=["name","type","docstatus"],order_by="creation"):
    P("  KOT",k.name,k.type,k.docstatus,[(i.item,i.quantity,i.cancelled_qty) for i in frappe.get_all("URY KOT Items",filters={"parent":k.name},fields=["item","quantity","cancelled_qty"])])
mark_printed(i5); P("I5 pay",i5,pay(s1,A1,i5,[{"mode_of_payment":"Card","amount":230}],table="_Audit T3")); rec.append(("I5 dine-in KOT/void/refire",i5))
mk("I6 takeaway 12.5% disc cash 88",s1,A1,[("_AUDIT-A",1)],[{"mode_of_payment":"Cash","amount":88}],ot="Take Away",disc=12.5)
mk("I7 takeaway cash 150",s1,A1,[("_AUDIT-B",3)],[{"mode_of_payment":"Cash","amount":150}],ot="Take Away")
for n in range(4): mk(f"I{8+n} takeaway card 30",s1,A1,[("_AUDIT-C",1)],[{"mode_of_payment":"Card","amount":30}],ot="Take Away")
frappe.db.rollback()
sub=[l for l,i in rec if frappe.db.get_value("POS Invoice",i,"docstatus")==1]
P("pre-close submitted count",len(sub),"of",len(rec))
# an unpaid draft left open at close time (dine-in, never paid)
dr=newinv(s2,A2,[("_AUDIT-B",2)],table="_Audit T4"); P("open draft left during close",dr); rec.append(("DRAFT open",dr))

# ---- CLOSE
P("== CLOSE (React flow: GET get_invoices -> POST insert -> PUT docstatus=1) with concurrent paying")
frappe.db.rollback()
oe=frappe.get_all("POS Opening Entry",filters={"pos_profile":PROFILE,"status":"Open","docstatus":1},fields=["name","period_start_date","user"])[0]
start=str(oe.period_start_date); now=lambda: frappe.utils.now_datetime().strftime("%Y-%m-%d %H:%M:%S.%f")
end=now()
c,j=call(s1,"erpnext.accounts.doctype.pos_closing_entry.pos_closing_entry.get_invoices",start=start,end=end,pos_profile=PROFILE,user=A1)
m=j["message"]; P("get_invoices at dialog:",len(m["invoices"]),"invoices; payments",m["payments"],"grand",sum(i["grand_total"] for i in m["invoices"]))
exp={p["mode_of_payment"]:p["amount"] for p in m["payments"]}
recon=[{"mode_of_payment":"Cash","opening_amount":1000,"expected_amount":1000+exp.get("Cash",0),"closing_amount":1000+exp.get("Cash",0),"difference":0},
       {"mode_of_payment":"Card","opening_amount":0,"expected_amount":exp.get("Card",0),"closing_amount":exp.get("Card",0),"difference":0}]
doc=dict(doctype="POS Closing Entry",pos_profile=PROFILE,pos_opening_entry=oe.name,user=A1,company=CO,period_start_date=start,period_end_date=end,
   posting_date=end[:10],posting_time=end[11:19],payment_reconciliation=recon,grand_total=sum(i["grand_total"] for i in m["invoices"]),net_total=sum(i["net_total"] for i in m["invoices"]),total_quantity=sum(i["total_qty"] for i in m["invoices"]))
stop=threading.Event(); conc=[]; lk=threading.Lock()
def captain_loop(tag,s,user,ot,tbl):
    n=0
    while not stop.is_set() and n<3:
        n+=1; t0=time.time()
        inv=newinv(s,user,[("_AUDIT-C",1)],table=tbl if ot=="Dine In" else None,order_type=ot)
        if not inv: continue
        r=pay(s1 if tag=="A1" else s,A1 if tag=="A1" else user,inv,[{"mode_of_payment":"Cash","amount":30}],table=tbl if ot=="Dine In" else None)
        with lk: conc.append((tag,inv,user,r,time.strftime("%H:%M:%S",time.localtime(t0)),time.time()))
        P("  concurrent",tag,inv,r)
ths=[threading.Thread(target=captain_loop,args=("A2cap",s2,A2,"Take Away",None)),threading.Thread(target=captain_loop,args=("A1",s1,A1,"Take Away",None))]
t_ins=time.time(); r=s1.post(BASE+"/api/resource/POS Closing Entry",json=doc); P("insert draft",r.status_code,(r.json().get("data",{}).get("name") if r.status_code==200 else r.text[:600]))
if r.status_code!=200: stop.set(); sys.exit(1)
ce=r.json()["data"]; P("draft pos_invoices rows:",len(ce.get("pos_invoices",[])),"payment_recon",[(x["mode_of_payment"],x["expected_amount"],x["closing_amount"]) for x in ce.get("payment_reconciliation",[])])
for t in ths: t.start()
time.sleep(1.0)  # let concurrent invoices land between insert and submit
t_sub=time.time(); r2=s1.put(BASE+"/api/resource/POS Closing Entry/"+ce["name"],json={"docstatus":1}); P("submit",r2.status_code,(r2.json().get("data",{}).get("status") if r2.status_code==200 else r2.text[:900]))
submit1=r2.status_code
time.sleep(1); stop.set(); [t.join() for t in ths]
json.dump({"closing":ce["name"],"first_submit_status":submit1,"conc":[(a,b,c_,d,e) for a,b,c_,d,e,f in conc],"rec":rec,"opening":oe.name,"start":start,"end":end},open("x1_state.json","w"),default=str)
P("state saved; closing",ce["name"])
