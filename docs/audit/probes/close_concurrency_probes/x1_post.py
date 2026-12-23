import sys; sys.path.insert(0,".")
from lib import *
MP="ury.ury.doctype.ury_order.ury_order."
s1=login("audit_a1@example.com")
# draft AUDP-00035 (dine-in T4, 100) left open across close; pay it post-close
c,j=jcall(s1,MP+"make_invoice",customer=CUST,payments=[{"mode_of_payment":"Cash","amount":100}],cashier="audit_a1@example.com",pos_profile=PROFILE,owner="audit_a1@example.com",table="_Audit T4",invoice="AUDP-00035")
print("pay open draft AUDP-00035 after close:",c,short(j))
