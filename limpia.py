import urllib.request, urllib.error, urllib.parse, re, unicodedata, collections, concurrent.futures, json, time
SRC='https://raw.githubusercontent.com/JMigue85/IPTV-SV/refs/heads/main/IPTVSV.m3u'
req=urllib.request.Request(SRC,headers={'User-Agent':'Mozilla/5.0'})
text=urllib.request.urlopen(req,timeout=60).read().decode('utf-8','ignore')
def norm(x):
    return ''.join(c for c in unicodedata.normalize('NFKD',x.lower()) if not unicodedata.combining(c))
entries=[]; cur=None
for line in text.splitlines():
    line=line.strip()
    if line.startswith('#EXTINF'):
        cur={'ext':line,'opts':[],'url':''}; entries.append(cur)
    elif cur is not None and line.startswith('#'):
        cur['opts'].append(line)
    elif cur is not None and line and not cur['url']:
        cur['url']=line
entries=[e for e in entries if e['url']]
for e in entries:
    m=re.search(r'group-title="([^"]*)"',e['ext'])
    e['group']=m.group(1) if m else ''
    e['name']=e['ext'].rsplit(',',1)[-1].strip()
country={norm(x) for x in ['El Salvador','El Salvador - TCS','Guatemala','Honduras','Costa Rica','Colombia','Ecuador','Perú','Chile','Argentina','Paraguay','República Dominicana','Venezuela','Bolivia','España','TV Chichicasteca']}
pgroups={norm(x) for x in ['Cine / Películas Premium','Entretenimiento Premium','Sky Sports','DSports','FOX Sports','Win Sports','Movistar Deportes','ESPN','FOX','Sony Channels']}
pats=[r'premium',r'\bhbo\b',r'cinemax',r'warner',r'\btnt\b',r'studio universal',r'universal\+',r'universal channel',r'^universal\b',r'\bgolden\b',r'\bspace\b',r'star channel',r'star\+',r'\bfx\b',r'univision',r'unimas',r'\bamc\b',r'\baxn\b',r'disney',r'cartoon network',r'nickelodeon',r'discovery',r'a&e',r'bein',r'\btudn\b',r'dazn',r'\bf1\b',r'formula 1',r'\bufc\b',r'\bsky\b',r'dsports',r'fox sports',r'fox deportes',r'fox channel',r'fox life',r'win sports',r'movistar',r'espn',r'\bsony\b',r'paramount',r'showtime',r'starz',r'cinecanal',r'syfy',r'lifetime',r'hallmark',r'food network',r'\bhgtv\b',r'animal planet',r'nat geo',r'national geographic',r'\bhistory\b',r'\btlc\b',r'\bmtv\b',r'vh1',r'comedy central',r'\bcnn\b',r'babytv',r'baby tv',r'ducktv',r'garage tv',r'tyc sports',r'directv',r'gol tv',r'sportv',r'boomerang',r'netflix',r'\bhulu\b',r'peacock',r'crimen e investigacion',r'investigation discovery']
prem=re.compile('|'.join(pats))
def is_ip(host):
    return bool(re.fullmatch(r'\d{1,3}(\.\d{1,3}){3}',host or ''))
stats=collections.Counter(); cand=[]
for e in entries:
    if norm(e['group']) in country or 'tv chichicasteca' in norm(e['name']):
        stats['pais']+=1; continue
    u=urllib.parse.urlparse(e['url'])
    if norm(e['group']) in pgroups or prem.search(norm(e['name'])) or u.scheme!='https' or is_ip(u.hostname) or '.' not in (u.hostname or ''):
        stats['premium_restream']+=1; continue
    cand.append(e)
seen=set(); uniq=[]
for e in cand:
    if e['url'] in seen:
        stats['duplicados']+=1
    else:
        seen.add(e['url']); uniq.append(e)
mex=re.compile(r'mexico|mexican|las estrellas|imagen tv|canal once|azteca|adn40|canal catorce|justicia tv|teleritmo|n\+')
def test(e):
    code=0; body=b''
    for attempt in range(3):
        if attempt: time.sleep(8)
        try:
            r=urllib.request.Request(e['url'],headers={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64)','Accept':'*/*'})
            with urllib.request.urlopen(r,timeout=10) as resp:
                code=resp.status; body=resp.read(4096)
            break
        except urllib.error.HTTPError as ex:
            code=ex.code
            try: body=ex.read(1024)
            except Exception: pass
            if code<500 and code!=429: break
        except Exception:
            code=0
    ok=200<=code<400 if isinstance(code,int) else False
    if ok and body:
        low=body[:512].lower()
        if (b'<html' in low or b'<!doctype' in low) and b'#extm3u' not in body.lower() and b'<mpd' not in low:
            ok=False; code='html'
    if code==403 and (norm(e['group'])=='mexico' or mex.search(norm(e['name']))):
        ok=True; e['keep403']=True
    e['code']=code; e['ok']=ok
    return e
with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
    list(ex.map(test,uniq))
def base(e):
    n=norm(e['name'])
    n=re.sub(r'\[opc\.?\s*\d+\]','',n)
    n=re.sub(r'\[(no|not) 24/7\]','',n)
    n=re.sub(r'\[\d+p\]','',n)
    n=re.sub(r'\b(hd|sd|fhd|uhd|4k|auto)\b','',n)
    return re.sub(r'[^a-z0-9]+',' ',n).strip()
def opc(e):
    m=re.search(r'\[opc\.?\s*(\d+)\]',norm(e['name']))
    return int(m.group(1)) if m else 0
groups=collections.defaultdict(list)
for i,e in enumerate(uniq):
    e['idx']=i; groups[base(e)].append(e)
final=[]
for k,sub in groups.items():
    good=[e for e in sub if e['ok']]
    stats['no_responden']+=len(sub)-len(good)
    if good:
        good.sort(key=lambda e:(opc(e),e['idx']))
        final.append(good[0]); stats['duplicados']+=len(good)-1
final.sort(key=lambda e:e['idx'])
with open('Listalimpia.m3u','w',encoding='utf-8',newline='\n') as f:
    f.write('#EXTM3U\n')
    for e in final:
        f.write(e['ext']+'\n')
        for o in e['opts']: f.write(o+'\n')
        f.write(e['url']+'\n')
print('STATS total',len(entries),'pais',stats['pais'],'premium_restream',stats['premium_restream'],'duplicados',stats['duplicados'],'no_responden',stats['no_responden'],'final',len(final),flush=True)
print('GRUPOS',json.dumps(collections.Counter(e['group'] for e in final),ensure_ascii=False),flush=True)
print('KEEP403',json.dumps([e['group']+': '+e['name'] for e in final if e.get('keep403')],ensure_ascii=False),flush=True)
print('CODIGOS_FALLO',json.dumps(collections.Counter(str(e['code']) for e in uniq if not e['ok'])),flush=True)
