import sys; sys.path.insert(0,"."); from lib import *
import socketio, time
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
import frappe; frappe.init(site="uryaudit.localhost"); frappe.connect()
B1="audit_b1@example.com"
sb=login(B1)
print("B1 branch via API:",call(sb,"ury.ury_pos.api.getBranch")[1].get("message") or call(sb,"ury.ury_pos.api.getBranch")[1].get("exc_type"))
sid=sb.cookies.get("sid")
events=[]
sio=socketio.Client(reconnection=False)
sio.on("*",lambda ev,*a:events.append((time.time(),ev,a[0] if a else None)),namespace="/uryaudit.localhost")
sio.connect("http://127.0.0.1:9470",namespaces=["/uryaudit.localhost"],headers={"Cookie":f"sid={sid}","Origin":"http://uryaudit.localhost","Host":"uryaudit.localhost"},transports=["polling"],wait_timeout=10)
print("B1 socket connected:",sio.connected)
time.sleep(1)
sa=login("audit_staff@example.com")
t0=time.time()
c,j=sync(sa,[("_AUDIT-A",1)],table="_Audit T1",user="audit_staff@example.com"); inv=j["message"]["name"]; print("A sync_order",c,inv)
c,j=sync(sa,[("_AUDIT-A",2)],table="_Audit T1",invoice=inv,last=inv,user="audit_staff@example.com"); print("A modify",c)
c,j=sync(sa,[("_AUDIT-B",1)],order_type="Take Away",user="audit_staff@example.com"); print("A takeaway",c)
frappe.db.rollback(); frappe.db.set_value("POS Invoice",inv,"invoice_printed",1); frappe.db.commit()
c,j=jcall(sa,"ury.ury.doctype.ury_order.ury_order.make_invoice",customer=CUST,payments=[{"mode_of_payment":"Cash","amount":200}],cashier="audit_staff@example.com",pos_profile=PROFILE,owner="audit_staff@example.com",table="_Audit T1",invoice=inv); print("A pay",c,j.get("message"))
time.sleep(4)
print("events received by Branch-B user B1:",len(events))
for t,ev,p in events: print(f"  +{t-t0:.1f}s {ev}", (sorted(p["kot"].keys()) if ev.startswith("kot_update") else p))
sio.disconnect()
# cleanup
frappe.db.rollback()
