import os,sys
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
sys.path[:0]=["/home/ubuntu/frappe/benches/uryaudit/apps/frappe","/home/ubuntu/frappe/benches/uryaudit/apps/ury"]
import frappe; frappe.init(site="uryaudit.localhost"); frappe.connect()
for d in ("Customer Group","Territory","Company","Mode of Payment","Account"):
    print(d,frappe.db.count(d), frappe.get_all(d,pluck="name",limit=6))
