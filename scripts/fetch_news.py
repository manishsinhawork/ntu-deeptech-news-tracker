import json, re, html, datetime, urllib.request, urllib.parse, urllib.robotparser, time
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import xml.etree.ElementTree as ET
from pathlib import Path

FEEDS=json.loads(Path('feeds.json').read_text(encoding='utf-8'))
MAX_ARTICLES=150
BASE_PER_SOURCE=5
SOFT_SOURCE_CAP=15
RULES=[('Physical AI & Robotics',['robot','autonom','automation']),('Semiconductors & Photonics',['semiconductor','chip','photon','laser']),('Quantum',['quantum']),('Healthcare & Biotech',['biotech','health','medical','drug','therapy']),('Energy & Climate',['climate','battery','energy','carbon','solar','hydrogen']),('Advanced Materials & Manufacturing',['material','manufactur','3d print']),('AI & Computing',['ai ','artificial intelligence','comput','model','data center','cyber'])]
TECH_TERMS=['deep tech','deeptech','technology','innovation','research','spin-off','startup','start-up','venture','commercialis','commercializ','patent','licens','quantum','semiconductor','photon','robot','artificial intelligence',' ai ','battery','biotech','biomedical','medical device','3d print','advanced material','drug discovery','solar cell','cybersecurity','electric aircraft','energy storage','carbon capture','funding','fund']
AGENT='NTU-IE-DeepTech-NewsTracker/1.0 (+public news links; daily fetch)'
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
class NTULinks(HTMLParser):
 def __init__(self):super().__init__();self.links=[];self.href=None;self.parts=[];self.after=[]
 def handle_starttag(self,tag,attrs):
  if tag=='a':self.href=dict(attrs).get('href');self.parts=[]
 def handle_data(self,data):
  if self.href is not None:self.parts.append(data)
  self.after.append(data)
 def handle_endtag(self,tag):
  if tag=='a' and self.href is not None:
   title=' '.join(' '.join(self.parts).split())
   if title:self.links.append((self.href,title,len(self.after)))
   self.href=None;self.parts=[]
def ntu_direct():
 base='https://www.ntu.edu.sg'
 robots=urllib.robotparser.RobotFileParser();robots.set_url(base+'/robots.txt')
 try:robots.read()
 except Exception as ex:raise RuntimeError('Could not check NTU robots.txt: '+str(ex))
 collected=[]
 for page in (1,2):
  url=base+'/research/news?'+urllib.parse.urlencode({'listingKeyword':'','sort':'latest','categories':'all','page':page})
  if not robots.can_fetch(AGENT,url):raise RuntimeError('NTU robots.txt does not permit this collection URL')
  req=urllib.request.Request(url,headers={'User-Agent':AGENT,'Accept':'text/html'})
  with urllib.request.urlopen(req,timeout=20) as resp:markup=resp.read(3_000_000).decode('utf-8','replace')
  parser=NTULinks();parser.feed(markup)
  for href,title,pos in parser.links:
   link=urllib.parse.urljoin(base,href)
   if not link.startswith(base+'/') or '/news/' not in link and '/news-events/news/' not in link and '/cceb-news/' not in link:continue
   if not any(k in (' '+title.lower()+' ') for k in TECH_TERMS):continue
   nearby=' '.join(parser.after[pos:pos+24]);match=re.search(r'(?:Published on\s*)?(\d{1,2}\s+[A-Za-z]+\s+20\d{2})',nearby)
   if not match:continue
   try:dt=datetime.datetime.strptime(match.group(1),'%d %b %Y').replace(tzinfo=datetime.timezone.utc).isoformat()
   except ValueError:
    try:dt=datetime.datetime.strptime(match.group(1),'%d %B %Y').replace(tzinfo=datetime.timezone.utc).isoformat()
    except ValueError:continue
   collected.append(dict(id=link,url=link,title=title,summary='NTU Research News. Open the original article for details.',source='NTU Research News (direct)',published=dt,domain=classify(title),geography='Singapore & SEA'))
  time.sleep(1)
 return list({x['url']:x for x in collected}.values())

now=datetime.datetime.now(datetime.timezone.utc);by_source={};errors=[]
for source,url in FEEDS.items():
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; NTU-IE-NewsTracker/1.0)'})
  with urllib.request.urlopen(req,timeout=18) as resp:blob=resp.read(3_000_000)
  items={}
  for x in parse_rss(blob,source):
   if not x['published']:continue
   pub=datetime.datetime.fromisoformat(x['published'])
   if pub<=now and (now-pub).total_seconds()<=8*86400:items[x['url']]=x
  by_source[source]=sorted(items.values(),key=lambda x:x['published'],reverse=True)
 except Exception as ex:by_source[source]=[];errors.append(f'{source}: {str(ex)[:130]}')
try:
 direct=ntu_direct()
 by_source['NTU Research News (direct)']=sorted([x for x in direct if datetime.datetime.fromisoformat(x['published'])<=now and (now-datetime.datetime.fromisoformat(x['published'])).total_seconds()<=8*86400],key=lambda x:x['published'],reverse=True)
except Exception as ex:by_source['NTU Research News (direct)']=[];errors.append('NTU direct: '+str(ex)[:160])
selected=[];seen=set();counts={s:0 for s in by_source}
def take(x):
 if x['url'] in seen or len(selected)>=MAX_ARTICLES:return
 seen.add(x['url']);selected.append(x);counts[x['source']]+=1
for source,items in by_source.items():
 for x in items[:BASE_PER_SOURCE]:take(x)
remaining=sorted((x for items in by_source.values() for x in items),key=lambda x:x['published'],reverse=True)
for x in remaining:
 if counts[x['source']]<SOFT_SOURCE_CAP:take(x)
 if len(selected)>=MAX_ARTICLES:break
for x in remaining:
 if len(selected)>=MAX_ARTICLES:break
 take(x)
selected.sort(key=lambda x:x['published'],reverse=True)
if not selected:raise RuntimeError('No recent stories retrieved; keeping previous news.json. '+str(errors))
Path('news.json').write_text(json.dumps({'updatedAt':now.isoformat(),'articles':selected},ensure_ascii=False,indent=2),encoding='utf-8')
print('Published',len(selected),'articles; counts:',counts)
print('Source errors:',errors)
