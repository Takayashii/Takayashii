import json, os, math, datetime, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)  # repo root
CONFIG = json.load(open(os.path.join(HERE, 'config.json'), encoding='utf-8-sig'))

def gh_graphql(query, variables):
    token = os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN')
    if not token:
        # try gh auth token via env not available; fallback to local file cache
        raise SystemExit('GITHUB_TOKEN/GH_TOKEN required')
    req = urllib.request.Request('https://api.github.com/graphql',
        data=json.dumps({'query': query, 'variables': variables}).encode(),
        headers={'Authorization': f'bearer {token}', 'Content-Type': 'application/json', 'User-Agent': 'profile-render'})
    return json.loads(urllib.request.urlopen(req).read())['data']

def gh_rest(url):
    token = os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN')
    headers = {'User-Agent': 'profile-render', 'Accept': 'application/vnd.github+json'}
    if token: headers['Authorization'] = f'Bearer {token}'
    req = urllib.request.Request(url, headers=headers)
    return json.loads(urllib.request.urlopen(req).read())

def esc(s):
    return str(s).replace('&','&amp;').replace('<','&lt;').replace('>','&gt;').replace('"','&quot;')

def fetch_stats():
    login = CONFIG['handle']
    to = datetime.datetime.now(datetime.timezone.utc)
    frm = to - datetime.timedelta(days=365)
    q = """query($login:String!,$from:DateTime!,$to:DateTime!){
      user(login:$login){
        contributionsCollection(from:$from,to:$to){
          totalCommitContributions totalPullRequestContributions totalIssueContributions restrictedContributionsCount
          contributionCalendar{ totalContributions weeks{ contributionDays{ contributionCount date } } }
        }
        pullRequests{ totalCount }
        issues{ totalCount }
        repositories(privacy:PUBLIC, isFork:false, ownerAffiliations:OWNER, first:100){ totalCount nodes{ stargazerCount languages(first:10, orderBy:{field:SIZE,direction:DESC}){ edges{ size node{ name color } } } } }
      }
    }"""
    data = gh_graphql(q, {'login': login, 'from': frm.strftime('%Y-%m-%dT%H:%M:%SZ'), 'to': to.strftime('%Y-%m-%dT%H:%M:%SZ')})
    u = data['user']
    cal = u['contributionsCollection']['contributionCalendar']
    days = [d for w in cal['weeks'] for d in w['contributionDays']]
    # streaks
    cur = 0
    for i in range(len(days)-1, -1, -1):
        if days[i]['contributionCount'] > 0: cur += 1
        else:
            if i == len(days)-1: continue
            break
    longest = run = 0; longest_end = None
    for d in days:
        if d['contributionCount'] > 0:
            run += 1
            if run >= longest: longest = run; longest_end = d['date']
        else: run = 0
    # languages
    lang = {}
    for repo in u['repositories']['nodes']:
        for e in repo['languages']['edges']:
            n = e['node']['name']
            if n not in lang: lang[n] = {'name':n, 'color': e['node'].get('color') or '#888', 'size':0}
            lang[n]['size'] += e['size']
    langs = sorted(lang.values(), key=lambda x:-x['size'])[:6]
    total_lang = sum(l['size'] for l in langs) or 1
    stars = sum(r['stargazerCount'] for r in u['repositories']['nodes'])
    return {
        'commits': u['contributionsCollection']['totalCommitContributions'] + u['contributionsCollection']['restrictedContributionsCount'],
        'prs': u['pullRequests']['totalCount'],
        'issues': u['issues']['totalCount'],
        'stars': stars,
        'repos': u['repositories']['totalCount'],
        'totalContributions': cal['totalContributions'],
        'currentStreak': cur,
        'longestStreak': longest,
        'longestEnd': longest_end,
        'days': days,
        'langs': langs,
        'langTotal': total_lang,
    }

def shell(w,h,t,inner):
    return f"""<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<svg width=\"{w}\" height=\"{h}\" viewBox=\"0 0 {w} {h}\" fill=\"none\" xmlns=\"http://www.w3.org/2000/svg\" role=\"img\">
<defs>
  <style>
    text {{ font-family: 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, Arial, sans-serif; }}
    .label {{ font-size: 13px; font-weight: 700; fill: {t['muted']}; letter-spacing: 1.4px; }}
    .title {{ font-size: 28px; font-weight: 700; fill: {t['text']}; }}
    .sub {{ font-size: 16px; font-weight: 400; fill: {t['muted']}; }}
    .small {{ font-size: 13px; font-weight: 400; fill: {t['muted']}; }}
  </style>
</defs>
<rect x=\"0.5\" y=\"0.5\" width=\"{w-1}\" height=\"{h-1}\" rx=\"18\" fill=\"{t['card']}\" stroke=\"{t['border']}\"/>
{inner}
</svg>"""

def render_header(cfg,t):
    w,h=1200,260
    inner=f"""
<text x=\"56\" y=\"64\" class=\"label\">PROFILE</text>
<text x=\"56\" y=\"136\" style=\"font-size:54px;font-weight:700;fill:{t['text']}\">{esc(cfg['name'])}</text>
<text x=\"56\" y=\"176\" style=\"font-size:22px;fill:{t['muted']}\">{esc(cfg['role'])}</text>
<text x=\"56\" y=\"218\" style=\"font-size:18px;fill:{t['muted']}\">“{esc(cfg['tagline'])}”</text>
<g transform=\"translate(980,48)\">
  <rect x=\"0\" y=\"0\" width=\"164\" height=\"164\" rx=\"24\" fill=\"none\" stroke=\"{t['border']}\" stroke-width=\"1.5\"/>
  <rect x=\"24\" y=\"24\" width=\"116\" height=\"116\" rx=\"18\" fill=\"none\" stroke=\"{t['border']}\" stroke-width=\"1.5\"/>
  <rect x=\"50\" y=\"50\" width=\"64\" height=\"64\" rx=\"14\" fill=\"{t['accentSoft']}\" stroke=\"{t['accent']}\" stroke-width=\"1.5\"/>
  <text x=\"82\" y=\"92\" text-anchor=\"middle\" style=\"font-size:30px;font-weight:700;fill:{t['text']}\">T</text>
</g>
<circle cx=\"930\" cy=\"208\" r=\"4\" fill=\"{t['accent']}\"/>
<circle cx=\"948\" cy=\"208\" r=\"4\" fill=\"{t['muted']}\" opacity=\"0.45\"/>
<circle cx=\"966\" cy=\"208\" r=\"4\" fill=\"{t['muted']}\" opacity=\"0.2\"/>"""
    return shell(w,h,t,inner)

def render_about(cfg,t):
    items = cfg['about']
    w=1200; row=56; top=126; h=top + len(items)*row + 34
    inner=f"""<text x=\"56\" y=\"58\" class=\"label\">ABOUT / GIT LOG</text>
<text x=\"56\" y=\"92\" class=\"sub\">A short timeline of what shaped my path.</text>
<line x1=\"88\" y1=\"{top-8}\" x2=\"88\" y2=\"{top + (len(items)-1)*row + 8}\" stroke=\"{t['border']}\" stroke-width=\"2\"/>"""
    for i,it in enumerate(items):
        y=top+i*row
        is_now = str(it['when']).lower()=='now'
        r=7 if is_now else 5
        fill=t['accent'] if is_now else t['card']
        inner += f"""
<circle cx=\"88\" cy=\"{y}\" r=\"{r}\" fill=\"{fill}\" stroke=\"{t['accent']}\" stroke-width=\"2\"/>
<text x=\"122\" y=\"{y+5}\" style=\"font-size:15px;font-weight:700;fill:{t['text']};font-family:'Consolas','Courier New',monospace\">{esc(str(it['when']))}</text>
<text x=\"190\" y=\"{y+5}\" style=\"font-size:16px;fill:{t['muted']}\">{esc(it['text'])}</text>"""
    return shell(w,h,t,inner)

def render_stats(stats,t):
    w,h=590,220
    items=[('COMMITS',stats['commits']),('PULL REQUESTS',stats['prs']),('ISSUES',stats['issues']),('STARS',stats['stars']),('PUBLIC REPOS',stats['repos'])]
    inner=f"""<text x=\"40\" y=\"52\" class=\"label\">GITHUB STATS</text>"""
    gap=(w-80)/len(items)
    for i,(label,val) in enumerate(items):
        x=40 + i*gap + gap/2
        inner += f"""\n<text x=\"{x}\" y=\"118\" text-anchor=\"middle\" style=\"font-size:32px;font-weight:700;fill:{t['text']}\">{val}</text>"""
        parts=label.split()
        inner += f"""\n<text x=\"{x}\" y=\"148\" text-anchor=\"middle\" style=\"font-size:10px;font-weight:700;fill:{t['muted']};letter-spacing:0.8px\">{esc(parts[0])}</text>"""
        if len(parts)>1:
            inner += f"""\n<text x=\"{x}\" y=\"162\" text-anchor=\"middle\" style=\"font-size:10px;font-weight:700;fill:{t['muted']};letter-spacing:0.8px\">{esc(' '.join(parts[1:]))}</text>"""
    inner += f"""\n<text x=\"40\" y=\"198\" class=\"small\">Last 12 months · {stats['totalContributions']} contributions</text>"""
    return shell(w,h,t,inner)

def render_languages(stats,t,mode):
    w,h=590,220
    palette_dark = ['#F5F5F5','#CFCFCF','#A8A8A8','#7E7E7E','#5A5A5A','#3D3D3D']
    palette_light= ['#111111','#444444','#6A6A6A','#8E8E8E','#B0B0B0','#D0D0D0']
    palette = palette_dark if mode=='dark' else palette_light
    langs = stats['langs'] if stats['langs'] else [{'name':'JavaScript','size':2},{'name':'Python','size':1}]
    total = sum(l['size'] for l in langs) or 1
    inner=f"""<text x=\"40\" y=\"52\" class=\"label\">MOST USED LANGUAGES</text>"""
    bx,by,bw,bh=40,86,w-80,14
    inner += f"""\n<defs><clipPath id=\"langbar\"><rect x=\"{bx}\" y=\"{by}\" width=\"{bw}\" height=\"{bh}\" rx=\"7\"/></clipPath></defs><g clip-path=\"url(#langbar)\">"""
    cx=bx
    for i,l in enumerate(langs):
        ww = max(4, (l['size']/total)*bw)
        inner += f"""<rect x=\"{cx:.1f}\" y=\"{by}\" width=\"{ww:.1f}\" height=\"{bh}\" fill=\"{palette[i%len(palette)]}\"/>"""
        cx += ww
    inner += """</g>"""
    for i,l in enumerate(langs[:6]):
        col=i%2; row=i//2
        x=40+col*((w-80)/2); y=136+row*28
        pct=round((l['size']/total)*100)
        inner += f"""\n<circle cx=\"{x+6}\" cy=\"{y-4}\" r=\"5\" fill=\"{palette[i%len(palette)]}\"/>"""
        inner += f"""\n<text x=\"{x+20}\" y=\"{y}\" style=\"font-size:14px;fill:{t['text']}\">{esc(l['name'])}</text>"""
        inner += f"""\n<text x=\"{x+150}\" y=\"{y}\" style=\"font-size:14px;fill:{t['muted']}\">{pct}%</text>"""
    return shell(w,h,t,inner)

def render_streak(stats,t,mode):
    w,h=1200,240
    days = stats['days']
    # take last 52 weeks (364 days) aligned
    weeks = []
    # build columns of 7 (Sun-Sat) by date
    # pad start so first column starts on Sunday
    from collections import defaultdict
    # simple: chunk into weeks of 7 from start
    # our days list is already in order; group into weeks by 7
    # better: use the calendar weeks structure from API, but we flattened; rebuild
    # days are consecutive; find first Sunday
    # easier: just chunk by 7 in order as they came (they are week-aligned from API)
    # Actually we flattened weeks->days in order so they are already week columns in sequence of 7
    # but we lost week boundaries; reconstruct by stepping 7
    # Rebuild from dates: assume API gave Sun-Sat weeks
    # We'll just use chunks of 7
    cells = days[-371:] if len(days)>371 else days[:]
    # align to weeks starting Sunday
    # find index of first Sunday
    first = 0
    for idx,d in enumerate(cells):
        # 2025-12-21 is Sunday? check
        dt=datetime.date.fromisoformat(d['date'])
        if dt.weekday()==6: # python Sunday=6
            first=idx; break
    cells=cells[first:]
    cols=[]
    for i in range(0,len(cells),7):
        week=cells[i:i+7]
        if week: cols.append(week)
    cols = cols[-53:]
    # levels
    def level(c):
        if c<=0: return 0
        if c==1: return 1
        if c<=3: return 2
        if c<=6: return 3
        return 4
    if mode=='dark':
        colors=['#1E1E1E','#555555','#888888','#CFCFCF','#FFFFFF']
    else:
        colors=['#EBEBEB','#C6C6C6','#8F8F8F','#4E4E4E','#111111']

    cell=13; gap=3; gridW=len(cols)*(cell+gap); gridH=7*(cell+gap)
    left=56; top=92
    inner=f"""<text x=\"56\" y=\"52\" class=\"label\">CONTRIBUTIONS</text>
<text x=\"56\" y=\"78\" class=\"sub\">Last 12 months · {stats['totalContributions']} total</text>"""
    # month labels
    months=[]
    last_month=None
    for ci,col in enumerate(cols):
        dt=datetime.date.fromisoformat(col[0]['date'])
        m=dt.strftime('%b')
        if m!=last_month:
            months.append((ci,m)); last_month=m
    for ci,m in months:
        x=left+ci*(cell+gap)
        inner += f"""\n<text x=\"{x}\" y=\"{top-10}\" style=\"font-size:11px;fill:{t['muted']}\">{m}</text>"""
    # day labels
    for i,lab in enumerate(['','Mon','','Wed','','Fri','']):
        if lab:
            inner += f"""\n<text x=\"{left-30}\" y=\"{top + i*(cell+gap) + 11}\" style=\"font-size:11px;fill:{t['muted']}\">{lab}</text>"""
    # grid
    for ci,col in enumerate(cols):
        for ri,d in enumerate(col[:7]):
            # map python weekday to row (Sun=0)
            dt=datetime.date.fromisoformat(d['date'])
            row = (dt.weekday()+1)%7  # Sun->0
            x=left+ci*(cell+gap); y=top+row*(cell+gap)
            c=colors[level(d['contributionCount'])]
            inner += f"""\n<rect x=\"{x}\" y=\"{y}\" width=\"{cell}\" height=\"{cell}\" rx=\"3\" fill=\"{c}\"/>"""
    # legend
    lx = left + gridW - 160
    ly = top + gridH + 18
    inner += f"""\n<text x=\"{lx-30}\" y=\"{ly+10}\" style=\"font-size:11px;fill:{t['muted']}\">Less</text>"""
    for i,c in enumerate(colors):
        inner += f"""\n<rect x=\"{lx + i*(cell+4)}\" y=\"{ly}\" width=\"{cell}\" height=\"{cell}\" rx=\"3\" fill=\"{c}\"/>"""
    inner += f"""\n<text x=\"{lx + 5*(cell+4)+4}\" y=\"{ly+10}\" style=\"font-size:11px;fill:{t['muted']}\">More</text>"""
    # streak box
    sx = left + gridW + 50
    if sx + 260 < w:
        inner += f"""\n<rect x=\"{sx}\" y=\"{top}\" width=\"240\" height=\"{gridH}\" rx=\"12\" fill=\"{t['cardAlt']}\" stroke=\"{t['border']}\"/>"""
        inner += f"""\n<text x=\"{sx+24}\" y=\"{top+36}\" class=\"label\">CURRENT STREAK</text>"""
        inner += f"""\n<text x=\"{sx+24}\" y=\"{top+76}\" style=\"font-size:36px;font-weight:700;fill:{t['text']}\">{stats['currentStreak']} days</text>"""
        inner += f"""\n<text x=\"{sx+24}\" y=\"{top+108}\" style=\"font-size:14px;fill:{t['muted']}\">Longest: {stats['longestStreak']} days</text>"""
    return shell(w,h,t,inner)

def render_projects_header(t):
    w,h=1200,90
    inner=f"""<text x=\"56\" y=\"56\" class=\"label\">FEATURED PROJECTS</text>"""
    return shell(w,h,t,inner)

def render_project(cfg_proj, idx, t, mode):
    w,h=590,170
    name = cfg_proj['name']
    desc = cfg_proj['description']
    meta = cfg_proj.get('meta','')
    url = cfg_proj.get('url','')
    # wrap desc
    words = desc.split()
    lines=[]; line=''
    for wd in words:
        test=(line+' '+wd).strip()
        if len(test) > 52:
            if line: lines.append(line)
            line=wd
        else: line=test
    if line: lines.append(line)
    lines=lines[:3]
    inner=f"""<text x=\"36\" y=\"46\" style=\"font-size:22px;font-weight:700;fill:{t['text']}\">{esc(name)}</text>"""
    inner += f"""\n<text x=\"{w-36}\" y=\"46\" text-anchor=\"end\" style=\"font-size:13px;fill:{t['muted']}\">{esc(meta)}</text>"""
    y=78
    for ln in lines:
        inner += f"""\n<text x=\"36\" y=\"{y}\" style=\"font-size:14px;fill:{t['muted']}\">{esc(ln)}</text>"""
        y+=22
    inner += f"""\n<text x=\"36\" y=\"{h-26}\" style=\"font-size:12px;fill:{t['muted']};font-family:'Consolas','Courier New',monospace\">{esc(url.replace('https://',''))}</text>"""
    # arrow
    inner += f"""\n<g transform=\"translate({w-56},{h-48})\" stroke=\"{t['muted']}\" stroke-width=\"1.5\"><line x1=\"0\" y1=\"16\" x2=\"16\" y2=\"0\"/><polyline points=\"4,0 16,0 16,12\" fill=\"none\"/></g>"""
    return shell(w,h,t,inner)

def render_link(link, t):
    w,h=390,90
    inner=f"""<text x=\"30\" y=\"38\" style=\"font-size:13px;font-weight:700;fill:{t['muted']};letter-spacing:1px\">{esc(link['label'].upper())}</text>"""
    inner += f"""\n<text x=\"30\" y=\"66\" style=\"font-size:16px;fill:{t['text']}\">{esc(link['handle'])}</text>"""
    inner += f"""\n<g transform=\"translate({w-46},34)\" stroke=\"{t['muted']}\" stroke-width=\"1.5\"><line x1=\"0\" y1=\"16\" x2=\"16\" y2=\"0\"/><polyline points=\"4,0 16,0 16,12\" fill=\"none\"/></g>"""
    return shell(w,h,t,inner)

def render_footer(cfg,t):
    w,h=1200,90
    inner=f"""<text x=\"56\" y=\"40\" style=\"font-size:15px;fill:{t['muted']};font-family:'Consolas','Courier New',monospace\">$ git push origin main</text>"""
    inner += f"""\n<text x=\"56\" y=\"66\" style=\"font-size:14px;fill:{t['text']};font-family:'Consolas','Courier New',monospace\">Everything up-to-date.</text>"""
    inner += f"""\n<text x=\"{w-56}\" y=\"56\" text-anchor=\"end\" style=\"font-size:13px;fill:{t['muted']}\">© {datetime.datetime.now().year} {esc(cfg['name'])}</text>"""
    return shell(w,h,t,inner)

def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path,'w',encoding='utf-8',newline='\n') as f: f.write(content)
    print('wrote', os.path.relpath(path, os.path.dirname(ROOT)))

def main():
    token = os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN')
    if not token:
        # try to read from gh cli
        import subprocess
        try:
            r=subprocess.run(['gh','auth','token'], capture_output=True, text=True)
            if r.returncode==0 and r.stdout.strip():
                os.environ['GITHUB_TOKEN']=r.stdout.strip()
                token=os.environ['GITHUB_TOKEN']
        except Exception:
            pass
    if not token:
        raise SystemExit('No GitHub token found. Set GITHUB_TOKEN or login with gh.')
    stats = fetch_stats()
    # cache stats for reference
    cache = {k:v for k,v in stats.items() if k!='days'}
    cache['days_count']=len(stats['days'])
    write(os.path.join(ROOT,'profile','stats-cache.json'), json.dumps(cache, indent=2, ensure_ascii=False))

    for mode in ['dark','light']:
        t = CONFIG['theme'][mode]
        out = os.path.join(ROOT,'profile','cards',mode)
        write(os.path.join(out,'header.svg'), render_header(CONFIG,t))
        write(os.path.join(out,'about.svg'), render_about(CONFIG,t))
        write(os.path.join(out,'stats.svg'), render_stats(stats,t))
        write(os.path.join(out,'languages.svg'), render_languages(stats,t,mode))
        write(os.path.join(out,'streak.svg'), render_streak(stats,t,mode))
        write(os.path.join(out,'projects.svg'), render_projects_header(t))
        for i,p in enumerate(CONFIG['projects'], start=1):
            write(os.path.join(out,f'project-{i}.svg'), render_project(p,i,t,mode))
        for i,l in enumerate(CONFIG['links'], start=1):
            write(os.path.join(out,f'link-{i}.svg'), render_link(l,t))
        write(os.path.join(out,'footer.svg'), render_footer(CONFIG,t))
    print('done')

if __name__=='__main__':
    main()
