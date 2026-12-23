import frappe, json
def snap():
    out={}
    r=frappe.get_doc("Role","URY Cashier"); out["role"]={k:r.get(k) for k in("desk_access","two_factor_auth","home_page","restrict_to_domain")}
    rp=frappe.get_doc("Role Profile","URY Cashier"); out["rp_roles"]=sorted(x.role for x in rp.roles)
    mp=frappe.get_doc("Module Profile","URY Cashier"); out["mp_blocked"]=sorted(x.module for x in mp.block_modules)
    wf=frappe.get_doc("Workflow","URY Sales Plan"); out["wf"]=[(t.state,t.action,t.next_state,t.allowed) for t in wf.transitions][:3]
    out["wf_is_active"]=wf.is_active
    out["cs_site_local"]=frappe.db.exists("Client Script","ZZ Local Script")
    out["cs_count"]=frappe.db.count("Client Script")
    return out
def run():
    out={"before":snap()}
    r=frappe.get_doc("Role","URY Cashier"); r.desk_access=0 if r.desk_access else 1; r.two_factor_auth=1; r.save()
    rp=frappe.get_doc("Role Profile","URY Cashier"); rp.append("roles",{"role":"Accounts User"}); rp.save()
    mp=frappe.get_doc("Module Profile","URY Cashier"); mp.append("block_modules",{"module":"HR"} if frappe.db.exists("Module Def","HR") else {"module":"Support"}); mp.save()
    wf=frappe.get_doc("Workflow","URY Sales Plan"); wf.transitions[0].allowed="System Manager"; wf.flags.ignore_links=True; wf.save()
    frappe.get_doc({"doctype":"Client Script","name":"ZZ Local Script","dt":"Sales Invoice","view":"Form","enabled":1,"script":"console.log('local')"}).insert()
    frappe.db.commit()
    out["after_customize"]=snap()
    print(json.dumps(out,default=str,indent=1))
run()
