import re,hashlib
PRICE='Price On Request due to Limited Stock and Availability'
STOP=re.compile(r'\b(?:discontinu(?:ed|ation)|production\s+(?:has\s+)?stopped|stopped\s+production|no\s+longer\s+(?:available|manufactured|produced)|obsolete|end[\s-]+of[\s-]+life)\b',re.I)
def clean(v):return str(v).strip() if v is not None else ''
def sha(b):return hashlib.sha256(b).hexdigest()
def slug(v):return re.sub(r'[^a-z0-9]+','-',v.lower()).strip('-')
def replace(s,a,b):
    assert a in s,('missing template anchor',a[:100])
    return s.replace(a,b,1)
