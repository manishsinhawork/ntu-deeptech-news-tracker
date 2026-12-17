import json, re, html, datetime, urllib.request
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET
from pathlib import Path

FEEDS = {
 'TechCrunch':'https://techcrunch.com/feed/',
 'MIT Technology Review':'https://www.technologyreview.com/feed',
 'Financial Times Technology':'https://www.ft.com/technology?format=rss',
 'The Robot Report':'https://www.therobotreport.com/feed/',
 'The Quantum Insider':'https://thequantuminsider.com/feed/',
 '3D Printing Industry':'https://3dprintingindustry.com/feed/',
 'MedTech Dive':'https://www.medtechdive.com/feeds/news/',
 'Fierce Biotech':'https://www.fiercebiotech.com/rss/xml',
 'a16z':'https://www.a16z.news/feed',
}
RULES=[('Physical AI & Robotics',['robot','autonom','automation']),('Semiconductors & Photonics',['semiconductor','chip','photon','laser']),('Quantum',['quantum']),('Healthcare & Biotech',['biotech','health','medical','drug','therapy']),('Energy & Climate',['climate','battery','energy','carbon','solar','hydrogen']),('Advanced Materials & Manufacturing',['material','manufactur','3d print']),('AI & Computing',['ai ','artificial intelligence','comput','model','data center','cyber'])]
def text(x): return html.unescape(re.sub(r'<[^>]+>',' ',x or '')).strip()
def child(node,name):
 for e in node:
  if e.tag.rsplit('}',1)[-1].lower()==name.lower(): return (e.text or '').strip()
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
  title=text(child(e,'title')); link=child(e,'link');
  if not link:
   for a in e:
    if a.tag.rsplit('}',1)[-1]=='link' and a.attrib.get('href'):link=a.attrib['href'];break
  summary=text(child(e,'description') or child(e,'summary') or child(e,'content'))[:450]
  pub=dateval(child(e,'pubDate') or child(e,'published') or child(e,'updated'))
  if not title or not link.startswith('http'):continue
  body=(title+' '+summary).lower(); domain=next((label for label,words in RULES if any(w in body for w in words)),'Other Deep Tech')
  geo='Singapore & SEA' if any(w in body for w in ['singapore','malaysia','indonesia','vietnam','thailand','southeast asia']) else 'Global'
  rows.append(dict(id=link,url=link,title=title,summary=summary,source=source,published=pub,domain=domain,geography=geo))
 return rows
articles={};errors=[]
for source,url in FEEDS.items():
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; NTU-IE-NewsTracker/1.0)'})
  with urllib.request.urlopen(req,timeout=18) as response: blob=response.read(3_000_000)
  for item in parse(blob,source):articles[item['url']]=item
 except Exception as ex:errors.append(f'{source}: {str(ex)[:130]}')
now=datetime.datetime.now(datetime.timezone.utc)
recent=[x for x in articles.values() if x['published'] and (now-datetime.datetime.fromisoformat(x['published'])).days<=7]
recent.sort(key=lambda x:x['published'],reverse=True)
if not recent:raise RuntimeError('No recent stories retrieved; refusing to overwrite previous good feed. '+str(errors))
output={'updatedAt':now.isoformat(),'articles':recent[:150]}
Path('news.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
print(f'Published {len(output["articles"])} articles; feed errors: {errors}')
