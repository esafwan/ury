import frappe, json, importlib
from datetime import datetime, timezone, timedelta
frappe.db.set_single_value("System Settings","time_zone","Asia/Kolkata"); frappe.db.commit()
import frappe.utils as fu
print("TZ-SYS", fu.get_system_timezone(), "nowdate", fu.nowdate())
B="M2PROBE"
frappe.db.sql("delete from `tabPOS Invoice` where branch=%s",B)
for i,(d,amt) in enumerate([("2026-12-21",100),("2026-12-22",200),("2026-12-23",300)]):
    doc=frappe.get_doc({"doctype":"POS Invoice","name":f"M2-{i}","branch":B,"posting_date":d,"posting_time":"10:00:00","grand_total":amt,"status":"Paid","docstatus":1,"waiter":"Administrator","company":"X","customer":"X"})
    doc.db_insert()
frappe.db.commit()
mods=["ury.ury.report.sales_insights_yesterday.sales_insights_yesterday","ury.ury.report.employee_stats_details_yesterday.employee_stats_details_yesterday"]
IST=timezone(timedelta(hours=5,minutes=30))
for label,h,m in [("00:30",0,30),("01:00",1,0),("04:00",4,0),("05:29",5,29),("05:31",5,31),("06:00",6,0),("12:00",12,0)]:
    ist=datetime(2026,12,23,h,m,tzinfo=IST); utc=ist.astimezone(timezone.utc).replace(tzinfo=None)
    frappe.db.sql("SET SESSION timestamp=%s",(int(ist.timestamp()),))
    class FD(datetime):
        @classmethod
        def today(cls): return utc   # python today() under TZ=UTC OS
    for mn in mods:
        mod=importlib.import_module(mn); orig=mod.datetime; mod.datetime=FD
        try:
            cols,data=mod.execute({"branch":B})[:2]
            r=data[0] if data else None
            print("RES",label,"IST ->",utc,"UTC |",mn.split(".")[-1],"|",{k:v for k,v in (r or {}).items() if k in("Date","Total Revenue","employee","Employee","Sales","Grand Total")} if isinstance(r,dict) else r)
        except Exception as e: print("ERR",mn,repr(e)[:200])
        finally: mod.datetime=orig
frappe.db.sql("SET SESSION timestamp=DEFAULT")
frappe.db.sql("delete from `tabPOS Invoice` where branch=%s",B); frappe.db.commit()
