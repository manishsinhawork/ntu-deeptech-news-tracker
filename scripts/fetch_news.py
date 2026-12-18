import json, re, html, datetime, urllib.request
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET
from pathlib import Path

FEEDS=json.loads(Path('feeds.json').read_text(encoding='utf-8'))
MAX_ARTICLES=150
BASE_PER_SOURCE=5
SOFT_SOURCE_CAP=15
RULES=[('Physical AI & Robotics',['robot','autonom','automation']),('Semiconductors & Photonics',['semiconductor','chip','photon','laser']),('Quantum',['quantum']),('Healthcare & Biotech',['biotech','health','medical','drug','therapy']),('Energy & Climate',['climate','battery','energy','carbon','solar','hydrogen']),('Advanced Materials & Manufacturing',['material','manufactur','3d print']),('AI & Computing',['ai ','artificial intelligence','comput','model','data center','cyber'])]
TECH_TERMS=['deep tech','deeptech','technology','innovation','research','spin-off','startup','start-up','venture','commercialis','commercializ','patent','licens','quantum','semiconductor','photon','robot','artificial intelligence',' ai ','battery','biotech','biomedical','medical device','3d print','advanced material','drug discovery','solar cell','cybersecurity','electric aircraft','energy storage','carbon capture','funding','fund']
def text(x):return html.unescape(re.sub(r'<[^>]+>',' ',x or '')).strip()
def child(node,name):
 for e in node:
  if e.tag.rsplit('}',1)[-1].lower()==name.lower():return (e.text or '').strip()
 return ''
def dateval(raw):
 try:return parsedate_to_datetime(raw).astimezone(datetime.timezone.utc).isoformat()
 except Exception:
  try:return datetime.datetime.fromisoformat(raw.replace('Z','+00:00')).astimezone(datetime.timezone.utc).isoformat()
  except Exception:return ''
def classify(title,summary=''):
 body=(title+' '+summary).lower()
 return next((label for label,words in RULES if any(w in body for w in words)),'Other Deep Tech')
# Apply strict relevance checks only to the two Straits Times feeds.
ST_SOURCES = {'Straits Times Singapore', 'Straits Times NTU'}
NTU_PATTERN = re.compile(r'\bNTU\b|Nanyang Technological University|NTUitive', re.I)
ST_TECH_PATTERN = re.compile(
    r'deep[ -]?tech|spin[ -]?off|start[ -]?up|venture|funding|invest(?:ment|or|s)?|'
    r'commercialis|commercializ|licens(?:e|ing)|patent|research|scientist|'
    r'innovation|technology|robotic|autonom|artificial intelligence|\bAI\b|'
    r'quantum|semiconductor|photon|biotech|biomedical|medical device|'
    r'drug discovery|advanced material|manufactur|engineering|'
    r'climate tech|energy storage|battery|cybersecurity|laboratory|lab', re.I)
ST_EXCLUDE_PATTERN = re.compile(
    r'voyeurism|cheat(?:ing|ed)? victims|student housing|dormitor|'
    r'campus fire|university ranking|admissions|tuition fee|pickleball', re.I)

def relevant_st_article(article):
    headline = article['title']
    content = headline + ' ' + article['summary']
    return (bool(NTU_PATTERN.search(content))
            and bool(ST_TECH_PATTERN.search(content))
            and not bool(ST_EXCLUDE_PATTERN.search(headline)))

def parse_rss(blob,source):
 root=ET.fromstring(blob);rows=[]
 for e in root.iter():
  if e.tag.rsplit('}',1)[-1] not in ('item','entry'):continue
  title=text(child(e,'title'));link=child(e,'link')
  if not link:
   for a in e:
    if a.tag.rsplit('}',1)[-1]=='link' and a.attrib.get('href'):link=a.attrib['href'];break
  summary=text(child(e,'description') or child(e,'summary') or child(e,'content'))[:450]
  pub=dateval(child(e,'pubDate') or child(e,'published') or child(e,'updated') or child(e,'date'))
  if not title or not link.startswith('http'):continue
  body=(title+' '+summary).lower()
  geo='Singapore & SEA' if any(w in body for w in ['singapore','malaysia','indonesia','vietnam','thailand','southeast asia']) else 'Global'
  rows.append(dict(id=link,url=link,title=title,summary=summary,source=source,published=pub,domain=classify(title,summary),geography=geo))
 return rows
now=datetime.datetime.now(datetime.timezone.utc)
by_source={};errors=[];diagnostics={}
for source,url in FEEDS.items():
 stats={'retrieved':0,'dated':0,'recent':0,'relevant':0,'eligible':0,'published':0,'status':'OK'}
 diagnostics[source]=stats
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; NTU-IE-NewsTracker/1.0)'})
  with urllib.request.urlopen(req,timeout=18) as resp:blob=resp.read(3_000_000)
  parsed=parse_rss(blob,source)
  stats['retrieved']=len(parsed)
  items={}
  for x in parsed:
   if not x['published']:continue
   stats['dated']+=1
   pub=datetime.datetime.fromisoformat(x['published'])
   if not (pub<=now and (now-pub).total_seconds()<=8*86400):continue
   stats['recent']+=1
   if source in ST_SOURCES and not relevant_st_article(x):continue
   stats['relevant']+=1
   items[x['url']]=x
  stats['eligible']=len(items)
  by_source[source]=sorted(items.values(),key=lambda x:x['published'],reverse=True)
 except Exception as ex:
  by_source[source]=[]
  stats['status']='ERROR: '+str(ex)[:130]
  errors.append(f"{source}: {str(ex)[:130]}")
selected=[];seen=set();counts={s:0 for s in by_source}
def take(x):
 if x['url'] in seen or len(selected)>=MAX_ARTICLES:return
 seen.add(x['url']);selected.append(x);counts[x['source']]+=1
# Reserve up to 12 slots for NTU news when qualifying articles exist.
ntu_sources=[k for k in by_source if k.startswith('NTU ')]
ntu_items=sorted((x for k in ntu_sources for x in by_source[k]),key=lambda x:x['published'],reverse=True)
for x in ntu_items[:12]:take(x)
for source,items in by_source.items():
 for x in items[:BASE_PER_SOURCE]:take(x)
remaining=sorted((x for items in by_source.values() for x in items),key=lambda x:x['published'],reverse=True)
for x in remaining:
 if counts[x['source']]<SOFT_SOURCE_CAP:take(x)
 if len(selected)>=MAX_ARTICLES:break
for x in remaining:
 if len(selected)>=MAX_ARTICLES:break
 take(x)
for source,count in counts.items():
 diagnostics[source]['published']=count
print('SOURCE DIAGNOSTICS (retrieved=parsed entries; dated=valid dates; recent=last 8 days; relevant=after source filter; eligible=unique URLs; published=selected):')
for source,stats in diagnostics.items():
 print(f"  {source}: retrieved={stats['retrieved']}, dated={stats['dated']}, recent={stats['recent']}, relevant={stats['relevant']}, eligible={stats['eligible']}, published={stats['published']}, status={stats['status']}")
selected.sort(key=lambda x:x['published'],reverse=True)
if not selected:raise RuntimeError('No recent stories retrieved; keeping previous news.json. '+str(errors))
Path('news.json').write_text(json.dumps({'updatedAt':now.isoformat(),'articles':selected},ensure_ascii=False,indent=2),encoding='utf-8')
print('Published',len(selected),'articles; counts:',counts)
print('Source errors:',errors)
