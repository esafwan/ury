import os, re, json, requests, threading
BASE="http://127.0.0.1:8470"; H={"Host":"uryaudit.localhost"}
PW=os.environ["URYAUDIT_LOCALHOST_ADMIN_PASSWORD"]
CO="_Test Company"; BR="_Audit Probe Branch"; PROFILE="_Audit Probe POS Profile"; CUST="_Audit Probe Customer"
def login(u):
    s=requests.Session(); s.headers.update(H)
    r=s.post(BASE+"/api/method/login",data={"usr":u,"pwd":PW}); assert r.status_code==200,r.text[:200]
    for path in ("/desk","/app"):
        t=s.get(BASE+path)
        m=re.search(r'csrf_token\s*=\s*"([^"]+)"',t.text)
        if m: s.headers["X-Frappe-CSRF-Token"]=m.group(1); break
    return s
def call(s,method,**kw):
    r=s.post(BASE+"/api/method/"+method,data={k:(json.dumps(v) if isinstance(v,(list,dict)) else ("" if v is None else v)) for k,v in kw.items() })
    try: j=r.json()
    except Exception: j={"raw":r.text[:300]}
    return r.status_code,j
def short(j):
    if "exc_type" in j or "exc" in j: return {"exc_type":j.get("exc_type"),"msg":(j.get("_server_messages") or j.get("exception") or "")[:200]}
    m=j.get("message"); 
    return {"message":(m if not isinstance(m,dict) else {k:m.get(k) for k in ("name","status","docstatus","grand_total","rounded_total","custom_ury_order_number","paid_amount") if k in m})}
def sync(s,items,table=None,invoice=None,order_type="Dine In",last=None,user="audit_a1@example.com"):
    return call(s,"ury.ury.doctype.ury_order.ury_order.sync_order",items=[{"item":i,"item_name":i,"qty":q,"comment":""} for i,q in items],cashier=user,owner=user,mode_of_payment="Cash",customer=CUST,no_of_pax=2,last_invoice=last,waiter=user,pos_profile=PROFILE,table=table,invoice=invoice,order_type=order_type,room="_Audit Probe Room" if table else None)
def race(fns):
    b=threading.Barrier(len(fns)); out=[None]*len(fns)
    def w(i):
        b.wait(); out[i]=fns[i]()
    ts=[threading.Thread(target=w,args=(i,)) for i in range(len(fns))]
    [t.start() for t in ts]; [t.join() for t in ts]; return out
def jcall(s,method,**kw):
    r=s.post(BASE+"/api/method/"+method,json=kw)
    try: j=r.json()
    except Exception: j={"raw":r.text[:300]}
    return r.status_code,j
