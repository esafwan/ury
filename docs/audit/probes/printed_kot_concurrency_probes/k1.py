import sys; sys.path.insert(0,".")
from lib import *
import os, time, json
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
sys.path[:0]=["/home/ubuntu/frappe/benches/uryaudit/apps/frappe","/home/ubuntu/frappe/benches/uryaudit/apps/ury"]
import frappe; frappe.init(site="uryaudit.localhost"); frappe.connect()
A1,A2="audit_a1@example.com","audit_a2@example.com"
MP="ury.ury.doctype.ury_order.ury_order."
def P(*a): print("K1>",*a,flush=True)
sA,sB=login(A1),login(A2)
def sync2(s,user,items,table,invoice=None,last=None,lmt=None):
    kw=dict(items=[{"item":i,"item_name":i,"qty":q,"comment":""} for i,q in items],cashier=user,owner=user,mode_of_payment="Cash",customer=CUST,no_of_pax=2,last_invoice=last,waiter=user,pos_profile=PROFILE,table=table,invoice=invoice,order_type="Dine In",room="_Audit Probe Room")
    if lmt: kw["last_modified_time"]=lmt
    return call(s,MP+"sync_order",**kw)
def state(inv):
    frappe.db.rollback()
    d=frappe.db.get_value("POS Invoice",inv,["docstatus","status","grand_total","paid_amount","invoice_printed","restaurant_table","modified","cancel_reason"],as_dict=1)
    d["lines"]=[(i.item_code,i.qty) for i in frappe.get_all("POS Invoice Item",filters={"parent":inv},fields=["item_code","qty"],order_by="idx")]
    d["pay"]=[(p.mode_of_payment,p.amount) for p in frappe.get_all("Sales Invoice Payment",filters={"parent":inv},fields=["mode_of_payment","amount"])]
    d["table_occ"]=frappe.db.get_value("URY Table",d["restaurant_table"],"occupied") if d["restaurant_table"] else None
    d["kots"]=[]
    for k in frappe.get_all("URY KOT",filters={"invoice":inv},fields=["name","type","order_status","docstatus","original_kot","production"],order_by="creation,name"):
        k["items"]=[(i.item,i.quantity,i.cancelled_qty) for i in frappe.get_all("URY KOT Items",filters={"parent":k.name},fields=["item","quantity","cancelled_qty"],order_by="idx")]
        d["kots"].append(k)
    return d
def show(label,inv):
    d=state(inv); P(label,"docstatus",d["docstatus"],d["status"],"printed",d["invoice_printed"],"grand",d["grand_total"],"paid",d["paid_amount"],"pay",d["pay"],"table_occ",d["table_occ"],"cancel_reason",d["cancel_reason"]); P("   lines",d["lines"])
    for k in d["kots"]: P("   KOT",k.name,k.type,k.order_status,"ds",k.docstatus,"orig",k.original_kot,"unit",k.production,k["items"])
    return d
def fresh(table,items=(("_AUDIT-A",2),("_AUDIT-B",1))):
    c,j=sync2(sA,A1,list(items),table)
    if c!=200 or "name" not in (j.get("message") or {}): P("create FAIL",c,short(j)); return None
    inv=j["message"]["name"]; return inv
def mod(inv):
    frappe.db.rollback(); return str(frappe.db.get_value("POS Invoice",inv,"modified"))
def tt(label,fn):
    t=time.time(); r=fn(); P(label,"->",r[0],short(r[1]) if isinstance(r[1],dict) else r[1],"%.2fs"%(time.time()-t)); return r
frappe.db.set_value("POS Profile",PROFILE,"custom_enable_kot_reprint",1); frappe.db.commit()
which=sys.argv[1:] or ["2","3","4","5"]
import shutil
# reset tables
frappe.db.sql("update `tabURY Table` set occupied=0, latest_invoice_time=null where branch='_Audit Probe Branch'"); frappe.db.commit()

if "2" in which:
    P("=== STEP 1+2: create, KOT fire, print bill, concurrent edits")
    inv=fresh("_Audit T1"); P("invoice",inv); show("after create",inv)
    c,j=jcall(sA,"ury.ury.api.ury_print.qz_print_update",invoice=inv); P("qz_print_update",c,short(j)); show("after bill print",inv)
    lm=mod(inv); P("both terminals loaded modified=",lm)
    # A: A 2->1, remove B ; B: add C (B's snapshot = A2,B1 + C1)
    fA=lambda: sync2(sA,A1,[("_AUDIT-A",1)],"_Audit T1",invoice=inv,last=inv,lmt=lm)
    fB=lambda: sync2(sB,A2,[("_AUDIT-A",2),("_AUDIT-B",1),("_AUDIT-C",1)],"_Audit T1",invoice=inv,last=inv,lmt=lm)
    rs=race([fA,fB])
    P("A(reduce/remove) ->",rs[0][0],str(rs[0][1])[:260]); P("B(add C) ->",rs[1][0],str(rs[1][1])[:260])
    show("FINAL step2",inv)
    P("expected-if-no-conflict: A1,C1 (A reduce + B add merged) ; any single winner = last-write-wins")
    STEP2=inv

if "3" in which:
    P("=== STEP 3: reprint vs concurrent void")
    inv=fresh("_Audit T2",(("_AUDIT-A",2),("_AUDIT-B",1),("_AUDIT-C",1))); P("invoice",inv)
    jcall(sA,"ury.ury.api.ury_print.qz_print_update",invoice=inv)
    lm=mod(inv)
    res={}
    def rp():
        t=time.time(); r=call(sA,"ury.ury.api.ury_kot_reprint.reprint_kot",invoice_number=inv); res["rp_t"]=time.time(); return r
    def vd():
        r=sync2(sB,A2,[("_AUDIT-A",2),("_AUDIT-C",1)],"_Audit T2",invoice=inv,last=inv,lmt=lm); res["vd_t"]=time.time(); return r
    rs=race([rp,vd])
    P("reprint ->",rs[0][0],str(rs[0][1])[:300]); P("void B ->",rs[1][0],str(rs[1][1])[:200])
    show("FINAL step3",inv)

SEED = "4s" in which
if "4" in which or SEED:
    P("=== STEP 4%s: cancel_order vs make_invoice"%(" (seeded payment=grand_total so cancel can proceed)" if SEED else ""))
    for n in range(4):
        tb="_Audit T%d"%(3+n%3)
        frappe.db.sql("update `tabURY Table` set occupied=0 where name=%s",tb); frappe.db.commit()
        inv=fresh(tb); P("--- run",n,"invoice",inv,tb)
        c,j=jcall(sA,"ury.ury.api.ury_print.qz_print_update",invoice=inv)
        frappe.db.rollback(); gt=frappe.db.get_value("POS Invoice",inv,"grand_total")
        if SEED:
            frappe.db.sql("update `tabSales Invoice Payment` set amount=%s,base_amount=%s where parent=%s",(gt,gt,inv)); frappe.db.sql("update `tabPOS Invoice` set paid_amount=%s,base_paid_amount=%s where name=%s",(gt,gt,inv)); frappe.db.commit()
        def cn(): return call(sA,MP+"cancel_order",invoice_id=inv,reason="K1 race cancel")
        def pay(): return jcall(sB,MP+"make_invoice",customer=CUST,payments=[{"mode_of_payment":"Cash","amount":gt}],cashier=A2,pos_profile=PROFILE,owner=A2,table=tb,invoice=inv)
        rs=race([cn,pay])
        P("cancel ->",rs[0][0],str(rs[0][1])[:230]); P("pay ->",rs[1][0],str(rs[1][1])[:230])
        d=show("FINAL step4 run %d"%n,inv)
        frappe.db.rollback()
        P("   GL live rows:",frappe.db.sql("select count(*),sum(debit),sum(credit) from `tabGL Entry` where voucher_no=%s and is_cancelled=0",inv),"GL cancelled rows",frappe.db.count("GL Entry",{"voucher_no":inv,"is_cancelled":1}))

if "4x" in which:
    P("=== STEP 4x: seeded payment; sequential + staggered cancel/pay")
    def setup(tb):
        frappe.db.sql("update `tabURY Table` set occupied=0 where name=%s",tb); frappe.db.commit()
        inv=fresh(tb); jcall(sA,"ury.ury.api.ury_print.qz_print_update",invoice=inv)
        frappe.db.rollback(); gt=frappe.db.get_value("POS Invoice",inv,"grand_total")
        frappe.db.sql("update `tabSales Invoice Payment` set amount=%s,base_amount=%s where parent=%s",(gt,gt,inv)); frappe.db.sql("update `tabPOS Invoice` set paid_amount=%s,base_paid_amount=%s where name=%s",(gt,gt,inv)); frappe.db.commit()
        return inv,gt
    def cnf(inv): return lambda: call(sA,MP+"cancel_order",invoice_id=inv,reason="K1 cancel")
    def pyf(inv,gt,tb): return lambda: jcall(sB,MP+"make_invoice",customer=CUST,payments=[{"mode_of_payment":"Cash","amount":gt}],cashier=A2,pos_profile=PROFILE,owner=A2,table=tb,invoice=inv)
    tb="_Audit T3"
    inv,gt=setup(tb); r1=cnf(inv)(); P("4x-a cancel first ->",r1[0],str(r1[1])[:160]); r2=pyf(inv,gt,tb)(); P("4x-a then pay ->",r2[0],str(r2[1])[:260]); show("4x-a FINAL",inv)
    inv,gt=setup(tb); r2=pyf(inv,gt,tb)(); P("4x-b pay first ->",r2[0],str(r2[1])[:160]); r1=cnf(inv)(); P("4x-b then cancel ->",r1[0],str(r1[1])[:260]); show("4x-b FINAL",inv)
    for off in (-0.2,-0.1,-0.05,0.05,0.1,0.2):
        inv,gt=setup(tb)
        def d1(): 
            if off>0: time.sleep(off)
            return cnf(inv)()
        def d2():
            if off<0: time.sleep(-off)
            return pyf(inv,gt,tb)()
        rs=race([d1,d2]); P("4x stagger cancel_delay=%.2f cancel->"%off,rs[0][0],str(rs[0][1])[:110],"| pay->",rs[1][0],str(rs[1][1])[:110]); show("   FINAL",inv)

if "2b" in which:
    P("=== STEP 2b: repeat race x4 + sequential stale-token + no-token variants")
    for n in range(4):
        tb="_Audit T%d"%(1+n); frappe.db.sql("update `tabURY Table` set occupied=0 where name=%s",tb); frappe.db.commit()
        inv=fresh(tb,(("_AUDIT-A",2),("_AUDIT-B",1))); jcall(sA,"ury.ury.api.ury_print.qz_print_update",invoice=inv); lm=mod(inv)
        rs=race([lambda: sync2(sA,A1,[("_AUDIT-A",1)],tb,invoice=inv,last=inv,lmt=lm), lambda: sync2(sB,A2,[("_AUDIT-A",2),("_AUDIT-B",1),("_AUDIT-C",1)],tb,invoice=inv,last=inv,lmt=lm)])
        P("race",n,inv,"A->",rs[0][0],(rs[0][1].get("exc_type") or (rs[0][1].get("message") or {}).get("status") or "ok") if isinstance(rs[0][1],dict) else rs[0][1],"| B->",rs[1][0],(rs[1][1].get("exc_type") or "ok")); d=state(inv); P("   final lines",d["lines"],"KOTs",[(k.name,k.type,k["items"]) for k in d["kots"]])
    tb="_Audit T5"; frappe.db.sql("update `tabURY Table` set occupied=0 where name=%s",tb); frappe.db.commit()
    inv=fresh(tb); lm=mod(inv)
    r=sync2(sB,A2,[("_AUDIT-A",2),("_AUDIT-B",1),("_AUDIT-C",1)],tb,invoice=inv,last=inv,lmt=lm); P("seq: B adds C (fresh token) ->",r[0],"ok" if "name" in (r[1].get("message") or {}) else r[1])
    r=sync2(sA,A1,[("_AUDIT-A",1)],tb,invoice=inv,last=inv,lmt=lm); P("seq: A reduce/remove with STALE token ->",r[0],str(r[1].get("message"))[:60]); d=state(inv); P("   final lines (A edit rejected?)",d["lines"])
    r=sync2(sA,A1,[("_AUDIT-A",1)],tb,invoice=inv,last=inv,lmt=None); P("seq: A reduce/remove with NO token ->",r[0],"applied" if "name" in (r[1].get("message") or {}) else str(r[1])[:150]); d=state(inv); P("   final lines",d["lines"],"KOTs",[(k.name,k.type,k["items"]) for k in d["kots"]])
