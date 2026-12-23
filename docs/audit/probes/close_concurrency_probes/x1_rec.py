import os,sys
os.chdir("/home/ubuntu/frappe/benches/uryaudit/sites")
sys.path[:0]=["/home/ubuntu/frappe/benches/uryaudit/apps/frappe","/home/ubuntu/frappe/benches/uryaudit/apps/ury"]
import frappe; frappe.init(site="uryaudit.localhost"); frappe.connect()
from frappe.utils import flt
P="_Audit Probe POS Profile"
ce=frappe.get_all("POS Closing Entry",filters={"pos_profile":P,"docstatus":1},pluck="name")[0]; c=frappe.get_doc("POS Closing Entry",ce)
print("CLOSING",ce,c.status,"user",c.user,"grand",c.grand_total,"net",c.net_total,"period",c.period_start_date,c.period_end_date,"posted",c.posting_date,c.posting_time)
print(" rows:",[r.pos_invoice for r in c.pos_invoices])
print(" recon:",[(r.mode_of_payment,r.opening_amount,r.expected_amount,r.closing_amount,r.difference) for r in c.payment_reconciliation])
print(" pos_transactions:",[ (r.get("pos_invoice") or r.as_dict().get("name")) for r in c.get("pos_transactions") or []][:3], "taxes",[(t.account_head,t.amount) for t in c.taxes])
inc={r.pos_invoice for r in c.pos_invoices}
rows=frappe.get_all("POS Invoice",filters={"pos_profile":P},fields=["name","owner","docstatus","status","order_type","restaurant_table","grand_total","rounded_total","rounding_adjustment","paid_amount","change_amount","consolidated_invoice","creation"],order_by="name")
print("\nPOS INVOICES (name owner ds status type grand rounded paid change consolidated_into in_closing)")
tot={"inc":0,"orph":0}
for r in rows:
    pay=[(p.mode_of_payment,p.amount) for p in frappe.get_all("Sales Invoice Payment",filters={"parent":r.name},fields=["mode_of_payment","amount"],order_by="idx")]
    print(r.name,r.owner.split("@")[0],r.docstatus,r.status,r.order_type,r.grand_total,r.rounded_total,r.paid_amount,r.change_amount,r.consolidated_invoice,"IN" if r.name in inc else "--",pay)
    if r.docstatus==1: tot["inc" if r.name in inc else "orph"]+=r.grand_total
print("submitted grand: in closing",tot["inc"],"not in closing (orphan)",tot["orph"])
ml=frappe.get_all("POS Invoice Merge Log",fields=["name","docstatus","pos_closing_entry","consolidated_invoice","customer","creation"]); print("\nMERGE LOGS",ml)
sis=set(m.consolidated_invoice for m in ml if m.consolidated_invoice)
for si in sis:
    d=frappe.get_doc("Sales Invoice",si)
    print("SI",si,"ds",d.docstatus,"is_consolidated",d.is_consolidated,"is_pos",d.is_pos,"grand",d.grand_total,"rounded",d.rounded_total,"rounding_adj",d.rounding_adjustment,"paid",d.paid_amount,"change",d.change_amount,"outstanding",d.outstanding_amount,"posting",d.posting_date,d.posting_time,"update_stock",d.update_stock,"pos_closing_entry",d.get("pos_closing_entry"))
    print("  items",len(d.items),"qty",sum(i.qty for i in d.items),"amount",sum(i.amount for i in d.items),"payments",[(p.mode_of_payment,p.amount) for p in d.payments],"taxes",[(t.account_head,t.tax_amount) for t in d.taxes])
    gl=frappe.get_all("GL Entry",filters={"voucher_no":si,"is_cancelled":0},fields=["account","debit","credit","party"])
    print("  GL",[(g.account,g.debit,g.credit) for g in gl],"Dr",sum(g.debit for g in gl),"Cr",sum(g.credit for g in gl))
print("\nis_consolidated of all SIs:",frappe.get_all("Sales Invoice",fields=["name","is_consolidated","docstatus"]))
# whole-company GL balance for vouchers touched
allgl=frappe.db.sql("select voucher_type,voucher_no,sum(debit),sum(credit) from `tabGL Entry` where is_cancelled=0 group by voucher_type,voucher_no",as_list=1); print("GL by voucher",allgl)
print("JEs:",frappe.get_all("Journal Entry",fields=["name","voucher_type","total_debit","total_credit","remark","docstatus"]))
acct=frappe.db.sql("select account,sum(debit),sum(credit) from `tabGL Entry` where is_cancelled=0 group by account",as_list=1); print("GL by account",acct)
print("opening",frappe.db.get_value("POS Opening Entry",c.pos_opening_entry,["status","pos_closing_entry"]))
print("SLE count",frappe.db.count("Stock Ledger Entry"),"POS drafts remaining",frappe.get_all("POS Invoice",filters={"pos_profile":P,"docstatus":0},fields=["name","restaurant_table","owner"]))
print("Table occupied:",frappe.get_all("URY Table",filters={"branch":"_Audit Probe Branch"},fields=["name","occupied"]))
