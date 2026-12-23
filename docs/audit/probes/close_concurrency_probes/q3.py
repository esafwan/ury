import sys; sys.path.insert(0,".")
from lib import *
s1=login("audit_a1@example.com")
st=json.load(open("x1_state2.json"))
r=s1.put(BASE+"/api/resource/POS Closing Entry/"+st["closing"],json={"docstatus":1}); print(r.status_code); j=r.json(); print(j.get("exception"), (j.get("_server_messages") or "")[:800])
