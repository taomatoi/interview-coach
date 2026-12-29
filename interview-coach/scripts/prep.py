#!/usr/bin/env python3
"""Offline, dependency-free interview snapshot validator and renderer."""
import argparse
from coach import validate_learning, validate_record, practice_count, held, redact, correction, mastery, summary_debrief
from coach import progress_counts, gap_id, gap_totals, protected_ids, child_held
from collections import Counter
import html
import json
from pathlib import Path
import re
import sys
import unicodedata

EXAMPLE = {
    "role":"Example · Service coordinator","mode":"Quick","lang":"en",
    "policy":"normal","brief":"Fictional demonstration.","next":"Choose Q02.",
    "items":[{"id":"Q01","question":"What did you improve?","label":"JD-based",
              "priority":"High","status":"ready","story":"guide","cue_story":"guide",
              "facts":"I wrote the guide. A clerk tested it.",
              "answer":"I simplified the permit guide. A clerk tested it.",
              "intent":"Your contribution","structure":"Change → Check",
              "opening":"I simplified the permit guide.",
              "cues":["A clerk… / tested the instructions"],"reminder":"Keep roles clear."},
             {"id":"Q02","question":"How do you handle competing tasks?",
              "label":"Official","source":"Invitation","status":"open","priority":"High"}]}
SOURCES={'Official','Reported','Historical','JD-based','Resume-based','Company-based','User','Practice'}
STATES=('ready','own','pending','open','skip')
LANG={
'en':('Interview notes','Opening','Check','Unresolved','Own outline','Next','Practiced','Ready','Own','Pending','Open','Skipped','No prepared cards.'),
'zh':('考前小抄','第一句','别漏掉','待核实','自己的思路','接下来','已练习','已准备','自行准备','待核实','未处理','已跳过','暂无可用的回答。'),
'zh-Hant':('考前小抄','第一句','別漏掉','待核實','自己的想法','接下來','已練習','已準備','自行準備','待核實','未處理','已跳過','暫無可用的回答。')}
def require(flag, msg):
    if not flag:
        raise ValueError(msg)
def present(v):
    return isinstance(v,str) and bool(v.strip())
def unique(pairs):
    o={}
    for k,v in pairs:
        require(k not in o,'Duplicate key: '+k)
        o[k]=v
    return o
def normalized(v):
    return ' '.join(unicodedata.normalize('NFKC',v).casefold().split()).rstrip(' ?!.。')
def single_opener(s):
    # Check clear sentence breaks, preserving initials, decimals and common titles.
    body=s.strip().rstrip('。！？.!? ”’"\u300d\u300f')
    body=re.sub(r'\b(?:Mr|Ms|Mrs|Mx|Dr|Prof|St|Sr|Jr|vs|e\.g|i\.e|U\.S|U\.K)\.', '', body, flags=re.I)
    body=re.sub(r'\b[A-Z]\.(?=\s+[A-Z][a-z])','',body)
    return bool(body) and not re.search(r'[\n\r。！？]|[?!][”’"\x27]?\s+\S|\.[”’"\x27]?\s+\S',body)
def check_probes(it,policy,main):
    q=it['id']
    children=it.get('probes',[])
    require(isinstance(children,list),q+' probes must be a list')
    require(not children or policy=='normal',q+' restricted follow-ups')
    used=set()
    texts=set()
    for child in children:
        require(isinstance(child,dict) and set(child)<={'id','question','practice','prepared','try_at','private_until_attempt','withheld','safe_question'},q+' invalid follow-up record')
        key=child.get('id')
        require(present(key) and re.fullmatch(re.escape(q)+r'\.[1-9][0-9]*',key),q+' invalid child ID')
        require(key not in used,'Duplicate ID '+key)
        used.add(key)
        require(present(child.get('question')),key+' missing question')
        require('practice' not in child or present(child['practice']),key+' invalid practice note')
        if 'prepared' in child:
            draft=child['prepared']
            require(isinstance(draft,dict)
                    and set(draft)=={'answer','facts','parent_story'}
                    and all(present(value) for value in draft.values())
                    and draft['parent_story']==it.get('story'),key+' missing evidence or stale parent')
        norm=normalized(child['question'])
        require(norm and norm not in main,key+' repeats a main prompt')
        require(norm not in texts,key+' repeated question')
        texts.add(norm)
def check_plan_item(it,policy):
    q=it['id']
    require(it.get('self_check','unknown') in ('unknown','solid','shape','blocked','try'),q+' invalid self-check')
    require(it.get('tier','core') in ('core','other'),q+' invalid tier')
    require(it.get('task','auto') in ('auto','draft','practice','own','try','later'),q+' invalid task')
    if 'dig' not in it:
        return
    g=it['dig']
    require(policy=='normal' and isinstance(g,dict),q+' restricted or invalid gap record')
    require(set(g)<={'state','gap','asked','note','source','event','unknowns','basis','gap_id','group_token'},q+' unknown gap field')
    require(present(g.get('gap')),q+' missing gap')
    require(g.get('state') in ('asking','proposed','confirmed','closed'),q+' invalid gap state')
    asked=g.get('asked')
    require(isinstance(asked,list) and len(asked)<=3 and all(present(x) for x in asked),q+' at most three questions per gap')
    require(len(set(normalized(x) for x in asked))==len(asked),q+' repeated gap question')
    require(all(present(v) for k,v in g.items() if k!='asked'),q+' gap fields must be text')
    if g['state'] in ('proposed','confirmed'):
        require(all(present(g.get(k)) for k in ('note','source','event')),q+' missing update evidence')
    if g['state']=='confirmed':
        require(present(g.get('basis')),q+' record user confirmation')
    else:
        require('basis' not in g,q+' confirmation only belongs on confirmed updates')

def review_plan(d):
    """Return IDs for scheduling and possible repeats. No automatic story swaps or writes."""
    require(d['policy']=='normal','Restricted: no generated plan')
    minutes=d.get('minutes')
    counts=gap_totals(d['items'])
    work=[]; later=[]; checks=[]; groups={}; gaps=[]; trials=[]
    for it in d['items']:
        if it['status']=='skip':
            continue
        q=it['id']
        if it.get('story') and it.get('behavioral',True) and it.get('include_in_study',True) and not held(it):
            groups.setdefault(it['story'].strip().casefold(),[]).append(q)
        task=it.get('task','auto')
        rating=it.get('self_check','unknown')
        if 'dig' in it:
            g=it['dig']
            gaps.append({'id':q,'state':g['state'],'asked':len(g['asked']),
                         'remaining':3-counts[gap_id(it)] if g['state']=='asking' else 0})
        if task in ('own','later') or (task=='auto' and it['status']=='own'):
            later.append(q)
            continue
        assessed=mastery(it)
        practice_requested=any(r.get('practice_id')==q and r['practice_from']==len(it.get('attempts',[])) for r in d.get('debrief',[]))
        if task=='try' and not held(it):task='auto'
        if task=='auto' and not held(it):
            if it.get('recheck') or practice_requested:rating='blocked'
            elif assessed in ('independent','followup','transfer'):rating='solid'
            elif assessed in ('retry','supported','selected','reassess'):rating='blocked'
        if task=='auto' and rating=='solid' and not held(it) and it.get('dig',{}).get('state') not in ('asking','proposed'):
            checks.append(q)
            continue
        trial=held(it)
        if trial:trials.append(q)
        if trial: need='try'
        elif it.get('recheck'):need='recheck'
        elif task=='practice':need='practice'
        elif task=='draft':need='draft'
        elif practice_requested:need='retry'
        elif it.get('dig',{}).get('state') in ('closed','proposed','confirmed'):
            need={'closed':'gap','proposed':'confirm','confirmed':'apply'}[it['dig']['state']]
        elif it.get('dig',{}).get('state')=='asking':
            need='wait' if it['dig']['asked'] else ('gap' if counts[gap_id(it)]>=3 else 'clarify')
        elif assessed in ('retry','supported','selected','reassess'):need='retry' if assessed!='reassess' else 'assess'
        else:need={'blocked':'identify_gap','shape':'structure','unknown':'assess'}[rating]
        rank=(0 if task!='auto' else 1,0 if it.get('tier','core')=='core' else 1,
              ('blocked','shape','try','unknown','solid').index(rating),
              0 if practice_requested or assessed in ('retry','supported') else 1,
              {'high':0,'medium':1,'low':2}.get(it['priority'].casefold(),1))
        work.append((rank,q,need))
    work.sort(key=lambda x:x[0])
    queue=[]; left=minutes
    for _,q,need in work:
        if left==0:
            later.append(q)
            continue
        row={'id':q,'focus':need}
        if left is not None:
            target={'retry':4,'recheck':3,'identify_gap':5,'structure':4,'try':3,'assess':1,'draft':4,'practice':4,
                    'gap':1,'confirm':1,'apply':2,'clarify':2,'wait':1}[need]
            row['minutes']=min(target,left)
            left-=row['minutes']
        queue.append(row)
    return {'mastery':{i['id']:mastery(i) for i in d['items'] if i['status']!='skip'},'original':[x['id'] for x in d['items']],'suggested':queue,'later':later,
            'optional':checks,'no_hints':trials+[p['id'] for i in d['items'] for p in i.get('probes',[]) if child_held(i,p)],'unallocated':left,'gaps':gaps,
            'repeat_candidates':[v for v in groups.values() if len(v)>1]}
def check(d):
    require(isinstance(d,dict),'Expected an object')
    for k in ('role','mode','next','policy','lang'):
        require(present(d.get(k)), 'Missing '+k)
    require(d['lang'] in LANG,'lang: en, zh or zh-Hant')
    require(d['policy'] in ('normal','self-only','prohibited'),'Unknown policy')
    require(isinstance(d.get('items'),list),'Missing items')
    require(isinstance(d.get('show_probes',False),bool),'show_probes must be boolean')
    require(isinstance(d.get('no_hints',False),bool),'no_hints must be boolean')
    require(isinstance(d.get('logistics',{}),dict),'logistics must be an object')
    if 'minutes' in d:
        require(type(d['minutes']) is int and d['minutes']>=0,'minutes must be nonnegative integer')
    seen=set()
    main={}
    uses={}
    for it in d['items']:
        require(isinstance(it,dict) and present(it.get('question')),'Missing main prompt')
        q=normalized(it['question'])
        require(q,'Empty main prompt')
        if q in main:
            require(it.get('label') in ('Official','Historical') and main[q] in ('Official','Historical'),
                    'Repeated main prompt')
        main[q]=it.get('label')
    for it in d['items']:
        require(isinstance(it,dict),'Invalid record')
        q=it.get('id')
        require(present(q) and re.fullmatch(r'Q[0-9]{2,4}',q) and int(q[1:])>0,'Use IDs like Q01')
        number=int(q[1:])
        require(number not in seen,'Duplicate ID '+q)
        seen.add(number)
        for k in ('question','label','status','priority'):
            require(present(it.get(k)),q+' missing '+k)
        require(it['status'] in STATES,q+' invalid status')
        require(it['label'] in SOURCES,q+' invalid source label')
        if it['label'] in ('Official','Reported','Historical'):
            require(present(it.get('source')),q+' missing attribution')
        if 'withheld' in it:
            require(it['withheld'] in ('ready','own') and it['status'] not in ('ready','own'),q+' reconcile withheld draft before restoring')
        check_probes(it,d['policy'],main)
        check_plan_item(it,d['policy'])
        validate_learning(it)
        for k,v in it.items():
            if k in ('probes','dig','attempts','evidence_versions','try_at','recheck','corrected_at'):
                continue
            if k in ('behavioral','include_in_study','private_until_attempt','safe_question'):
                require(type(v) is bool,q+' '+k+' must be boolean')
                continue
            if k=='cues':
                require(isinstance(v,list) and all(present(x) for x in v),q+' invalid cues')
            else:
                require(isinstance(v,str),q+' use plain text for '+k)
        if d['policy']!='normal':
            require(it['status'] not in ('ready','own') and not any(it.get(k) for k in
                ('answer','outline','opening','cues','reminder','story','cue_story','structure')),q+' restricted content')
        if it['status']=='own':
            require(present(it.get('outline')),q+' needs user outline')
        if it['status']=='ready':
            for k in (('story','cue_story') if it.get('behavioral',True) or it.get('story') else ())+('intent','structure','answer','opening','facts'):
                require(present(it.get(k)),q+' missing '+k)
            require(single_opener(it['opening']),q+' give one opening sentence')
            if it.get('story') and any(k in it for k in ('evidence_ref','angle','focus')):
                require(all(present(it.get(k)) for k in ('evidence_ref','angle','focus')),
                        q+' incomplete story map')
                for prev in uses.setdefault(it['story'],[]):
                    if normalized(prev['angle'])!=normalized(it['angle']):
                        require(normalized(prev['answer'])!=normalized(it['answer']),
                                q+' identical speech for another angle of '+prev['id'])
                        require(normalized(prev['focus'])!=normalized(it['focus']),
                                q+' choose distinct evidence from '+prev['id'])
                uses[it['story']].append(it)
            require(it.get('story')==it.get('cue_story'),q+' stale story in cues')
            require(it.get('cues'),q+' missing cue list')
            require(it['answer'].strip().startswith(it['opening'].strip()),q+' opening differs from answer')
            require(it['opening'].strip().endswith(('.','。','?','？','!','！','”','"')),q+' incomplete opening')
            require(all(normalized(x)!=normalized(it['answer']) for x in it['cues']),q+' full answer in cue')
    validate_record(d)
    return d
def summary(d):
    w=LANG[d['lang']]
    c=Counter(i.get('withheld',i['status']) for i in d['items'])
    counts=progress_counts(d['items'])
    labels={'en':['Withheld','Story selection','Main attempted','Independent','Follow-ups','Transfer'],
           'zh':['已隐藏','已选材','主问已答','独立答对','练过追问','新题迁移'],
           'zh-Hant':['已隱藏','已選材','主問已答','獨立答對','練過追問','新題遷移']}[d['lang']]
    return ' · '.join([f'{k} {c[state]}' for k,state in zip(w[7:12],STATES)]
        +[f"{w[6]} {counts['practiced']}"]
        +[f'{k} {counts[name]}' for k,name in zip(labels,('withheld','selected','main','independent','followup','transfer'))])

def visible(item):
    return item.get('include_in_study',True) and not held(item) and item['status']!='skip'

def portable_state(d,no_hints=False):
    # A visible transfer file is part of the conversation. Do not reveal a blind attempt.
    require(d['policy']!='prohibited','No AI preparation permitted')
    return check(redact(d,no_hints))

def portable(d,no_hints=False):
    d=portable_state(d,no_hints)
    w=LANG[d['lang']]
    s=json.dumps(d,indent=2,ensure_ascii=False).replace('<',r'\u003c').replace(chr(96),r'\u0060')
    title,mode,remaining,transfer={
        'en':('Interview progress','Mode','Minutes left','Resume data for a new chat'),
        'zh':('面试准备进度','模式','剩余分钟','换对话时直接上传这份文件'),
        'zh-Hant':('面試準備進度','模式','剩餘分鐘','換對話時直接上傳這份檔案')
    }[d['lang']]
    def line(t):
        return html.escape(' '.join(t.split()),quote=False).replace('[','&#91;').replace(chr(96),'&#96;')
    head=['# '+title+' · '+line(d['role']),mode+' · '+line(d['mode'])+
          ('    /    '+remaining+' · '+str(d['minutes']) if 'minutes' in d else ''),summary(d),w[5]+' — '+line(d['next'])]
    for tag,state in zip(w[7:12],('ready','own','pending','open','skip')):
        ids=[i['id'] for i in d['items'] if i.get('withheld',i['status'])==state]
        if ids:head.append('**'+tag+'**　'+', '.join(ids))
    hidden=[x['id'] for i in d['items'] for x in [i]+i.get('probes',[]) if x.get('withheld')]
    if hidden:
        head.append({'en':'Hidden drafts to reload','zh':'已隐藏，需重新提供原稿','zh-Hant':'已隱藏，需重新提供原稿'}[d['lang']]+' · '+', '.join(hidden))
    head.extend(['## '+transfer,'```json\n'+s+'\n```'])
    return '\n\n'.join(head)+'\n'
CSS="""
*{box-sizing:border-box}body{margin:0 auto;max-width:820px;padding:36px 24px;color:#192b31;
background:#fcfcf9;font:16px/1.55 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;overflow-wrap:anywhere}
header{border-bottom:2px solid #173c43;padding-bottom:12px}small,b{color:#136159;font-weight:600}
small{font-size:12px;letter-spacing:.09em}h1{font:normal 32px/1.2 Georgia,serif;margin:12px 0}
article{padding:20px 0;border-bottom:1px solid #adbfba;break-inside:avoid}
h2{font-size:19px;line-height:1.35;margin:6px 0}p,ul{margin:8px 0}li{margin:3px 0}
blockquote{border-left:3px solid #217365;margin:12px 0;padding:4px 0 4px 16px;font-size:18px}
footer{margin-top:16px} @media(max-width:520px){body{padding:22px 16px}h1{font-size:25px}h2{font-size:18px}ul{padding-left:19px}blockquote{font-size:17px}} @page{margin:14mm} @media print{body{background:white;font-size:11pt;padding:0}
header{break-after:avoid}h1{font-size:20pt}h2,blockquote{font-size:13pt}article{padding:12px 0}}
"""
def sheet(d):
    require(d['policy']=='normal','Restricted: no filled sheet')
    w=LANG[d['lang']]
    e=html.escape
    blocked=protected_ids(d['items'])
    cards=[i for i in d['items'] if visible(i) and i['id'] not in blocked and i['status'] in ('ready','own')]
    pending=[i['id'] for i in d['items'] if visible(i) and i['id'] not in blocked and i['status']=='pending']
    title=w[0]+' · '+e(d['role'])
    body=[f'<!doctype html><html lang="{d["lang"]}"><meta charset="utf-8">',
          '<meta name="viewport" content="width=device-width,initial-scale=1">',
          '<meta http-equiv="Content-Security-Policy" content="default-src '+chr(39)+'none'+chr(39)+'; style-src '+chr(39)+'unsafe-inline'+chr(39)+'">',
          f'<title>{title}</title><style>{CSS}</style><body><header><small>INTERVIEW COACH · {len(cards)} / {len(d["items"])}</small><h1>{title}</h1></header><main>']
    if not cards:
        body.append('<p>'+w[-1]+'</p>')
    for i in cards:
        body.append('<article><small>'+i['id']+' · '+e(i['label'])+'</small><h2>'+e(i['question'])+'</h2>')
        if i['status']=='own':
            body.append('<p><b>'+w[4]+'</b> · '+e(i['outline'])+'</p>')
        else:
            body.extend(['<p>'+e(i['intent'])+' · <b>'+e(i['structure'])+'</b></p>',
                '<blockquote><small>'+w[1]+'</small><br>'+e(i['opening'])+'</blockquote>',
                '<ul>'+''.join('<li>'+e(line)+'</li>' for line in i['cues'])+'</ul>'])
            if i.get('reminder'):
                body.append('<p><b>'+w[2]+'</b> · '+e(i['reminder'])+'</p>')
        if d.get('show_probes') and i.get('probes'):
            title_probes={'en':'Possible follow-ups','zh':'可能的追问','zh-Hant':'可能的追問'}[d['lang']]
            body.append('<b>'+title_probes+'</b><ul>'+''.join(
                '<li>'+e(x['id'])+' · '+e(x['question'])+'</li>' for x in i['probes'])+'</ul>')
        body.append('</article>')
    body.append('</main>')
    if pending:
        body.append('<footer>'+w[3]+' · '+', '.join(pending)+'</footer>')
    return '\n'.join(body+['</body></html>'])
def index_text(s):
    """Locate authored IDs, not evidence, in a supplied Markdown or text file."""
    lines=s.splitlines()
    headers=[]
    for n,line in enumerate(lines,1):
        row=re.sub(r'^\s*(?:#{1,6}|[-*+])?\s*','',line).strip().strip('*[] ')
        m=re.match(r'(?i)^([ES]\d+)(?=$|[\s|｜:：.·\]\-])',row)
        if m:
            key=m.group(1).upper()
            refs=list(dict.fromkeys(v.upper() for v in re.findall(r'(?i)\b[ES]\d+\b',row[m.end():])))
            headers.append({'id':key,'line':n,'header_refs':refs})
    for i,h in enumerate(headers):
        h['through']=headers[i+1]['line']-1 if i+1<len(headers) else len(lines)
    counts=Counter(h['id'] for h in headers)
    markers=[int(x) for x in re.findall(r'(?im)^\s*end\s*:\s*experience\s*[|｜]\s*(\d+)\s*$',s)]
    ne=sum(k.startswith('E') for k in counts)
    warnings=[]
    if not headers:
        warnings.append('No standard IDs detected. Review source sections directly.')
    if any(i!=ne for i in markers):
        warnings.append('Count mismatch. Check scope or missing pages.')
    if any(v>1 for v in counts.values()):
        warnings.append('Repeated IDs. Compare sources before linking.')
    return {'records':headers,'unique_E':ne,'unique_S':len(counts)-ne,'declared':markers,
            'repeated':[k for k in counts if counts[k]>1],'warnings':warnings}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('example','check','progress','sheet','index','review','correct','debrief'))
    p.add_argument('file',nargs='?',type=Path)
    p.add_argument('--out',type=Path)
    p.add_argument('--patch',type=Path)
    p.add_argument('--no-hints',action='store_true')
    a=p.parse_args()
    if a.no_hints and a.action!='progress':p.error('--no-hints is for progress')
    if a.patch and a.action!='correct':p.error('Patch only applies to correct')
    if a.action=='example':
        print(json.dumps(EXAMPLE,ensure_ascii=False,indent=2))
        return
    if not a.file:
        p.error('input file required')
    try:
        if a.action=='index':
            require(not a.out,'Index prints to stdout only')
            print(json.dumps(index_text(a.file.read_text(encoding='utf-8-sig')),ensure_ascii=False))
            return
        raw=a.file.read_text(encoding='utf-8-sig')
        if raw.lstrip().startswith('#') and '```json' in raw:
            raw=raw.split('```json',1)[1].split('```',1)[0]
        candidate=json.loads(raw,object_pairs_hook=unique)
        if a.action=='correct':
            require(a.patch and a.out and a.out.suffix=='.json','Need --patch and new --out .json')
            updated,ids=correction(candidate,json.loads(a.patch.read_text(encoding='utf-8-sig'),object_pairs_hook=unique))
            check(updated)
            with a.out.open('x',encoding='utf-8') as f:json.dump(updated,f,ensure_ascii=False,indent=2)
            print(json.dumps({'recheck':ids}));return
        d=check(candidate)
        if a.action=='debrief':
            print(json.dumps(summary_debrief(d),ensure_ascii=False));return
        if a.action=='review':
            require(not a.out,'Review prints to stdout only')
            print(json.dumps(review_plan(d),ensure_ascii=False,indent=2))
            return
        if a.action!='check':
            require(d['policy']!='prohibited','No AI preparation permitted')
            ext='.html' if a.action=='sheet' else '.md'
            require(a.out and a.out.suffix.lower()==ext,'Choose a new --out file with extension '+ext)
            content=sheet(d) if a.action=='sheet' else portable(d,a.no_hints)
            with a.out.open('x',encoding='utf-8') as out:
                out.write(content)
        print(summary(d))
    except (ValueError,OSError,KeyError,TypeError,AttributeError) as err:
        print('Check failed: '+str(err),file=sys.stderr)
        return 2
if __name__=='__main__':
    sys.exit(main())
