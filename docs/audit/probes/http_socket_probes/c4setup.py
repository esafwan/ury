import os
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
import frappe
frappe.init(site="uryaudit.localhost"); frappe.connect(); frappe.set_user("Administrator")
print("URY Printer Settings fields", [f.fieldname for f in frappe.get_meta("URY Printer Settings").fields])
P="_Audit Dead Printer"
if not frappe.db.exists("Network Printer Settings",P):
    d=frappe.get_doc({"doctype":"Network Printer Settings","name":P,"server_ip":"127.0.0.1","port":6319,"printer_name":"NoSuchPrinter"})
    d.flags.name=P
    d.insert(ignore_permissions=True,ignore_if_duplicate=True,ignore_mandatory=True) if False else d.db_insert()
print(frappe.db.exists("Network Printer Settings",P))
u=frappe.get_doc("URY Production Unit",{"production":"_Audit Probe Unit"})
print("unit",u.name,len(u.printer_settings))
if not any(r.printer==P for r in u.printer_settings):
    u.append("printer_settings",{"printer":P,"custom_kot_print":1,"bill":0}); u.save(ignore_permissions=True)
frappe.db.commit(); print("rows",[(r.printer,r.get("custom_kot_print")) for r in frappe.get_doc("URY Production Unit",u.name).printer_settings])
