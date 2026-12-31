"""Independent calculations after shared URL parsing. No user URLs are opened."""
import math,re,itertools,binascii
from urllib.parse import unquote
from features import BRANDS,COMMON,SHORTENERS,WORDS,parse,NAMES
from predictor import MODEL
def entropy(text):
    if not text:return 0
    n=len(text)
    return math.log2(n)-sum(text.count(c)*math.log2(text.count(c)) for c in set(text))/n

def reference(raw):
    u,host,domain,label,depth,ip,_=parse(raw)
    h=host[4:] if host.startswith("www.") else host
    path='' if u.path=='/' else u.path
    q,f=u.query,u.fragment
    tail=path+('?' if q else '')+q+('#' if f else '')+f
    s=(u.netloc.rpartition('@')[0]+'@' if '@' in u.netloc else '')+h+(':%d'%u.port if u.port else '')+tail
    suffix=h.rsplit('.',1)[-1]
    filename=path.split('/')[-1]
    ext=filename.rpartition('.')[2].lower() if '.' in filename else ''
    words=lambda x:sum(1 for _ in WORDS.finditer(x))
    fraction=lambda x,fn:len(list(filter(fn,x)))/max(1,len(x))
    longest=lambda x,p:max((len(list(g)) for k,g in itertools.groupby(x,p) if k),default=0)
    decoded=unquote(path).lower()
    data=('^'+h+path.lower()+('?' + q.lower() if q else '')+('#'+f.lower() if f else '')+'$')[:512].encode()
    ix={binascii.crc32(data[i:j])%131072 for i in range(len(data)) for j in range(i+3,min(i+5,len(data))+1)}
    weights=MODEL['pattern']
    logit=weights['bias']+math.fsum(weights['coef'][i] for i in ix)/math.sqrt(max(1,len(ix)))
    return list(map(float,[
      len(s),len(h),len(label),0 if ip else max(0,len(h.split('.'))-len(domain.split('.'))),
      len(h.split('-'))-1,len(list(filter(str.isdigit,h))),ip,'xn--' in h,entropy(h),
      fraction(h,str.isdigit),max(len(t) for t in h.split('.')),words(h),entropy(s),
      fraction(s,str.isdigit),1-fraction(s,str.isalnum),longest(s,lambda c:c in '0123456789'),
      len(path),len(re.findall('[^/]+',path)),len(q),len(q.split('&')) if q else 0,
      len(re.findall('%',s)),len(re.findall('@',s)),len(unquote(tail).split('://'))-1,
      len(path.split('//'))-1,u.port is not None and u.port not in [443,80],words(unquote(s)),
      len(s.split('-'))-1,len(s.split('.'))-1,len(s.split('='))-1,not ip and suffix not in COMMON,
      entropy(label),fraction(label,lambda c:c in 'aeiou'),longest(label,lambda c:c in 'bcdfghjklmnpqrstvwxyz'),
      sum(a!=b for a,b in zip(map(str.isdigit,label),map(str.isdigit,label[1:]))),
      max(len(list(g)) for k,g in itertools.groupby(label)),len(dict.fromkeys(h)),len(suffix),suffix=='org',
      any(t in ['ac','edu','gov','mil'] for t in h.split('.')[-2:]),len(suffix)==2,
      any(h.find(k)>=0 and domain not in v for k,v in BRANDS.items()),domain in SHORTENERS,
      len(ext),ext in 'php asp aspx jsp cgi'.split(),ext in 'exe scr msi zip rar apk dmg iso bat cmd'.split(),
      fraction(path,str.isupper),entropy(path),max(len(x) for x in path.split('/')),len(f),words(decoded),
      entropy(q),any(len(t)>=32 for t in re.split('[^a-zA-Z0-9_-]',path+'?'+q)),
      any(x.endswith(('.com','.org','.net','.info','.co','.io','.edu','.gov')) for x in decoded.split('/')),
      (len(path)-len(set(path)))/max(1,len(path)),logit]))
