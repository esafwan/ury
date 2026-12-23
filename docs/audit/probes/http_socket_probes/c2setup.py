import os
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
import frappe
frappe.init(site="uryaudit.localhost"); frappe.connect(); frappe.set_user("Administrator")
BR="_Audit Probe Branch"; PROFILE="_Audit Probe POS Profile"; CUST="_Audit Probe Customer"
print("price lists", frappe.get_all("Price List",filters={"restaurant_menu":"_Audit Probe Menu"},pluck="name"))
print("item prices", frappe.get_all("Item Price",filters={"price_list":"_Audit Probe Menu"},fields=["item_code","price_list_rate"]))
name="_Audit Self Order Profile"
if frappe.db.exists("URY Self Ordering Profile",name): frappe.delete_doc("URY Self Ordering Profile",name,force=1)
d=frappe.get_doc({"doctype":"URY Self Ordering Profile","name":name,"profile_name":name,"branch":BR,"pos_profile":PROFILE,"default_customer":CUST,"enabled":1,"enable_qr_table_ordering":1,"enable_qr_pickup_ordering":1,"allow_add_to_running_table":1,"enable_request_bill":1,"qr_signing_secret":frappe.generate_hash(length=24),"staff_pin":"1234"})
d.insert(ignore_permissions=True)
print("profile",d.name)
# add-on: _AUDIT-A has add-on _AUDIT-C
it=frappe.get_doc("Item","_AUDIT-A")
f=[x for x in it.meta.fields if x.options=="Item Add On"]; print("addon fields",[x.fieldname for x in f])
if f and not it.get(f[0].fieldname): it.append(f[0].fieldname,{"item":"_AUDIT-C"}); it.save(ignore_permissions=True)
frappe.db.commit()
