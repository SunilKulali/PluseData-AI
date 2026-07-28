import pandas as pd
import requests
import os
from pprint import pprint

# create sample dataframe with targeted issues
data = {
    'CustomerID': ['CUST-001','CUST-002','CUST-001','CUST-004'],  # duplicate CUST-001
    'Revenue': ['1000', 'N/A', '2500', '3000'],  # N/A in numeric
    'OrderDate': ['2024-01-15', '31-13-2024', '2024/03/05', '15-04-2024'],  # invalid date
    'Region': ['APAC', 'APAC-1', 'EMEA', 'APAC'],
    'Status': ['Active', 'active', 'Active', 'Active'],
}

df = pd.DataFrame(data)
path = os.path.abspath('sample_test.xlsx')
df.to_excel(path, index=False, engine='openpyxl')
print('Wrote sample file to', path)

url = 'http://127.0.0.1:8000/validate-excel'
with open(path, 'rb') as f:
    files = {'file': ('sample_test.xlsx', f, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')}
    r = requests.post(url, files=files)

print('\n== Validation Response ==')
resp = r.json()
pp = pprint
pp(resp)

session_id = resp.get('session_id')
print('\nsession_id =', session_id)

# find first fixable issue with suggested_fix
issues = (resp.get('errors', []) + resp.get('warnings', []))
fixable = None
for it in issues:
    if it.get('fixable') and it.get('suggested_fix') is not None:
        fixable = it
        break

if not fixable:
    print('No fixable suggestions found in response')
    raise SystemExit(0)

print('\nChosen issue to fix:')
pp(fixable)

apply_url = 'http://127.0.0.1:8000/apply-fix'
payload = {
    'session_id': session_id,
    'row': fixable['row'],
    'col': fixable['col'],
    'new_value': fixable['suggested_fix']
}
print('\nApplying fix:', payload)
ra = requests.post(apply_url, json=payload)
res_apply = ra.json()
print('\n== Apply Response ==')
pp(res_apply)

# show last audit entry
audit = res_apply.get('audit', [])
if audit:
    print('\nLast audit entry:')
    pp(audit[-1])

print('\nHealth score before -> after shown in responses above')

# confirm persistence by re-running a revalidation via applying same value again (no-op) and checking result
print('\nRe-validating (no-op apply) to confirm persistence')
rb = requests.post(apply_url, json=payload)
pp(rb.json())

print('\nTest complete')
