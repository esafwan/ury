import sys; sys.path.insert(0,"."); from lib import *
import socketio, time, glob
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
import frappe; frappe.init(site="uryaudit.localhost"); frappe.connect()
B1="audit_b1@example.com"; ST="audit_staff@example.com"
sb=login(B1); events=[]
sio=socketio.Client(reconnection=False); sio.on("*",lambda ev,*a:events.append((ev,a[0] if a else None)),namespace="/uryaudit.localhost")
sio.connect("http://127.0.0.1:9470",namespaces=["/uryaudit.localhost"],headers={"Cookie":f"sid={sb.cookies.get('sid')}","Origin":"http://uryaudit.localhost","Host":"uryaudit.localhost"},transports=["polling"])
frappe.db.rollback(); before=set(frappe.get_all("URY Print Job",pluck="name"))
sa=login(ST)
c,j=sync(sa,[("_AUDIT-A",1)],table="_Audit T1",user=ST); inv=j["message"]["name"]; print("A sync_order",c,inv,"(KOT print should target dead printer)")
for t in range(12):
    time.sleep(3); frappe.db.rollback()
    jobs=[x for x in frappe.get_all("URY Print Job",fields=["name","status","job_type","printer","failure_reason","job_owner","production","reference_name"]) if x.name not in before]
    if jobs: break
print("new URY Print Job rows:",jobs)
print("URY KOT:",frappe.get_all("URY KOT",filters={"invoice":inv},fields=["name","docstatus"]))
print("Error Log (recent):",[(e.method,(e.error or "")[:200]) for e in frappe.get_all("Error Log",fields=["method","error"],order_by="creation desc",limit=3)])
print("realtime events B1 got during print:",[ev for ev,p in events])
# forge a failed A-branch print job record + file and call retry as B1 (unrelated branch)
from ury.ury.printing.file_store import save_job, get_print_jobs_dir
jid="_Audit_Dead_Printer-FORGED1"
open("/tmp/audit_forged.pdf","wb").write(b"%PDF-1.4 audit")
save_job(jid,{"print_job_id":jid,"job_type":"KOT","status":"Failed","printer":"_Audit Dead Printer","invoice":inv,"reference_doctype":"URY KOT","reference_name":"KOT-URY-X","production":"_Audit Probe Unit","pos_profile":PROFILE,"file_path":"/tmp/audit_forged.pdf","job_owner":ST})
print("jobs dir",get_print_jobs_dir())
r=jcall(sb,"ury.ury.printing.api.retry_print_job",print_job_id=jid); print("B1 retry_print_job (branch A job):",r[0],json.dumps(r[1],default=str)[:500])
r=jcall(sb,"ury.ury.printing.api.retry_print_job",print_job_id="nonexistent"); print("B1 retry nonexistent:",r[0],json.dumps(r[1],default=str)[:200])
g=requests.Session(); g.headers.update(H)
r=jcall(g,"ury.ury.printing.api.retry_print_job",print_job_id=jid); print("Guest retry:",r[0])
print("B1 can read URY Print Job via REST:",sb.get(BASE+"/api/resource/URY Print Job").status_code)
os.remove(os.path.join(get_print_jobs_dir(),jid+".json")); os.remove("/tmp/audit_forged.pdf")
frappe.db.rollback()
