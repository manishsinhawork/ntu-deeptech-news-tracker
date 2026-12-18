import json, re, html, datetime, urllib.request
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET
from pathlib import Path

FEEDS=json.loads(Path('feeds.json').read_text(encoding='utf-8'))
MAX_ARTICLES=150
BASE_PER_SOURCE=5  # First pass: up to five newest qualifying articles per source.
SOFT_SOURCE_CAP=15 # Second pass: prevents high-volume feeds dominating.
RULES=[('Physical AI & Robotics',['robot','autonom','automation']),('Semiconductors & Photonics',['semiconductor','chip','photon','laser']),('Quantum',['quantum']),('Healthcare & Biotech',['biotech','health','medical','drug','therapy']),('Energy & Climate',['climate','battery','energy','carbon','solar','hydrogen']),('Advanced Materials & Manufacturing',['material','manufactur','3d print']),('AI & Computing',['ai ','artificial intelligence','comput','model','data center','cyber'])]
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
def parse(blob,source):
 root=ET.fromstring(blob); rows=[]
 for e in root.iter():
  if e.tag.rsplit('}',1)[-1] not in ('item','entry'):continue
  title=text(child(e,'title'));link=child(e,'link')
  if not link:
   for a in e:
    if a.tag.rsplit('}',1)[-1]=='link' and a.attrib.get('href'):link=a.attrib['href'];break
  summary=text(child(e,'description') or child(e,'summary') or child(e,'content'))[:450]
  pub=dateval(child(e,'pubDate') or child(e,'published') or child(e,'updated') or child(e,'date'))
  if not title or not link.startswith('http'):continue
  body=(title+' '+summary).lower();domain=next((label for label,words in RULES if any(w in body for w in words)),'Other Deep Tech')
  geo='Singapore & SEA' if any(w in body for w in ['singapore','malaysia','indonesia','vietnam','thailand','southeast asia']) else 'Global'
  rows.append(dict(id=link,url=link,title=title,summary=summary,source=source,published=pub,domain=domain,geography=geo))
 return rows

now=datetime.datetime.now(datetime.timezone.utc)
by_source={};errors=[]
for source,url in FEEDS.items():
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; NTU-IE-NewsTracker/1.0)'})
  with urllib.request.urlopen(req,timeout=18) as response:blob=response.read(3_000_000)
  items={}
  for x in parse(blob,source):
   if not x['published']:continue
   published=datetime.datetime.fromisoformat(x['published'])
   if published<=now and (now-published).total_seconds()<=8*86400:items[x['url']]=x
  by_source[source]=sorted(items.values(),key=lambda x:x['published'],reverse=True)
 except Exception as ex:
  by_source[source]=[]
  errors.append(f'{source}: {str(ex)[:130]}')

selected=[];seen=set();counts={s:0 for s in FEEDS}
def take(x):
 if x['url'] in seen or len(selected)>=MAX_ARTICLES:return
 seen.add(x['url']);selected.append(x);counts[x['source']]+=1
# Guarantee reasonable representation from each source that has qualifying stories.
for source,items in by_source.items():
 for x in items[:BASE_PER_SOURCE]:take(x)
# Fill remaining slots by recency, subject to a generous per-source cap.
remaining=sorted((x for items in by_source.values() for x in items),key=lambda x:x['published'],reverse=True)
for x in remaining:
 if counts[x['source']]<SOFT_SOURCE_CAP:take(x)
 if len(selected)>=MAX_ARTICLES:break
# If fewer than 150 articles qualify under the cap, fill any remaining slots.
for x in remaining:
 if len(selected)>=MAX_ARTICLES:break
 take(x)
selected.sort(key=lambda x:x['published'],reverse=True)
if not selected:raise RuntimeError('No recent stories retrieved; keeping previous news.json. '+str(errors))
Path('news.json').write_text(json.dumps({'updatedAt':now.isoformat(),'articles':selected},ensure_ascii=False,indent=2),encoding='utf-8')
print('Published',len(selected),'articles from',sum(bool(v) for v in counts.values()),'sources')
print('Source article counts:',counts)
print('Source errors:',errors)
