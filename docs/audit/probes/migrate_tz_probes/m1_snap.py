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
import json; s=snap(); s["mp_blocked"]=[m for m in s["mp_blocked"] if m in("Support","HR")]; print("SNAP",json.dumps(s,default=str))
