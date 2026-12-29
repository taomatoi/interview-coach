"""Versioned event facts, observed attempts and portable interview state."""
import copy
import re
import unicodedata as ud

def must(ok,msg):
    if not ok:
        raise ValueError(msg)

def key(t):
    return ' '.join(ud.normalize('NFKC',t).casefold().split()) if isinstance(t,str) else ''

def text(t):
    return bool(key(t))

def natural(n):
    return type(n) is int and n>=0

def practice_count(it):
    """Count actual responses. A story choice on its own is not a response."""
    if it.get('attempts'):
        return sum(a['kind']!='select' for a in it['attempts'])
    return int(text(it.get('practice')) or any(p.get('practice') for p in it.get('probes',[])))

def progress_counts(items):
    counts=dict(prepared=0,withheld=0,selected=0,main=0,independent=0,followup=0,transfer=0,practiced=0)
    for it in items:
        trials=it.get('attempts',[])
        counts['prepared']+=int(it['status']=='ready' or it.get('withheld')=='ready')
        counts['withheld']+=int(bool(it.get('withheld')))
        counts['practiced']+=int(bool(practice_count(it)))
        counts['selected']+=int(any(t['kind']=='select' for t in trials))
        counts['main']+=int(any(t['kind']=='main' for t in trials))
        counts['followup']+=int(any(t['kind']=='probe' for t in trials) or any(p.get('practice') for p in it.get('probes',[])))
        current=trials[it.get('corrected_at',0):] if not it.get('recheck') else []
        for kind,field in [('main','independent'),('transfer','transfer')]:
            last=next((t for t in reversed(current) if t['kind']==kind),None)
            counts[field]+=int(bool(last and last['result']=='hit' and last['support']=='none'
                                    and (kind=='main' or last.get('unseen'))))
    return counts

def child_held(it,p):
    if not p.get('private_until_attempt'):return False
    return not any(t.get('probe_id')==p['id'] and t['kind']=='probe'
                   for t in it.get('attempts',[])[p.get('try_at',len(it.get('attempts',[]))):])

def protected(it):
    return held(it) or any(child_held(it,p) for p in it.get('probes',[]))

def protected_ids(items):
    blocked=set()
    refs=set()
    for it in items:
        if protected(it):
            blocked.add(it['id'])
            refs.update(references(it))
    while True:
        n=len(blocked)
        for it in items:
            if refs.intersection(references(it)):
                blocked.add(it['id'])
                refs.update(references(it))
        if len(blocked)==n:return blocked

def prompt_key(s):
    return key(s).rstrip(' ?!.。！？')

def validate_scope(d):
    items=d['items']
    known={q['id'] for i in items for q in [i]+i.get('probes',[])}
    for match in re.finditer(r'(?<![A-Za-z0-9])Q\d+(?:\.\d+)?(?![A-Za-z0-9])',d['next']):
        must(match[0] in known,'Unknown next question '+match[0])
    prompts={prompt_key(q['question']) for i in items for q in [i]+i.get('probes',[])}
    probes=set()
    past=set()
    for it in items:
        ids={p['id'] for p in it.get('probes',[])}
        for p in it.get('probes',[]):
            label=prompt_key(p['question'])
            must(label not in probes,p['id']+' duplicates another follow-up')
            probes.add(label)
            must(all(type(p.get(k,False)) is bool for k in ('private_until_attempt','safe_question','withheld')),'Invalid child flag')
            if 'try_at' in p:
                must(natural(p['try_at']) and p['try_at']<=len(it.get('attempts',[])),'Invalid child baseline')
        for t in it.get('attempts',[]):
            if 'probe_id' in t:
                must(t['kind']=='probe' and t['probe_id'] in ids,'Unknown child attempt')
            if t['kind']=='probe':
                must(t.get('probe_id') in ids,'Link the actual follow-up')
            if 'prompt' in t:
                label=prompt_key(t['prompt'])
                if t.get('unseen'):
                    must(label not in prompts and label not in past,'Not a new question')
                past.add(label)
    # Check across topics without relying on the order in which they were saved.
    for it in items:
        for t in it.get('attempts',[]):
            if t.get('unseen'):
                must(sum(prompt_key(other.get('prompt'))==prompt_key(t['prompt'])
                         for i in items for other in i.get('attempts',[]))==1,'Repeated transfer prompt')

def held(it):
    if not (it.get('private_until_attempt') or it.get('task')=='try'
            or (it.get('task','auto')=='auto' and it.get('self_check')=='try')):
        return False
    if 'try_at' in it:
        return not any(a['kind']=='main' for a in it.get('attempts',[])[it['try_at']:])
    if it.get('private_until_attempt') or it.get('task')=='try':
        return True
    return not (any(a['kind']=='main' for a in it.get('attempts',[])) or
                (not it.get('attempts') and bool(it.get('practice'))))

def mastery(it):
    """Latest observed response overrides self-report. A selection drill never proves fluency."""
    tries=it.get('attempts',[])
    if it.get('recheck'):return 'recheck'
    if 'corrected_at' in it:
        tries=tries[it['corrected_at']:]
        if not tries:return 'reassess'
    if tries:
        a=tries[-1]
        if a['result']=='miss':return 'retry'
        if a['result']=='partial' or a['support']!='none':return 'supported'
        if a['kind']=='select':return 'selected'
        if a['kind']=='transfer':
            return 'transfer' if a.get('unseen') else 'independent'
        if a['kind']=='probe':
            if a.get('probe_id') not in {p['id'] for p in it.get('probes',[])}:return 'reassess'
            # An isolated follow-up doesn't count as answering the main prompt.
            main=next((x for x in reversed(tries[:-1]) if x['kind']=='main'),None)
            return 'followup' if main and main['result']=='hit' and main['support']=='none' else 'reassess'
        return 'independent'
    # Legacy notes only. Never turn a bare practice count into demonstrated skill.
    old=key(it.get('practice'))
    if old:
        if re.search(r'failed|could not answer|did not answer|unable to|off[ -]topic|答偏|没答上|未能回答|答不出|没能独立',old):return 'retry'
        if re.search(r'needed (?:a |full |the )?(?:hint|prompt|script)|needed help|需要提示|靠提示|看稿|依赖提示',old):return 'supported'
        if re.search(r'(?:pass\w*|answered|succeeded|complete\w*).{0,30}(?:unaided|without (?:help|hints|prompts))|unaided responses? passed|(?:独立|脱稿).{0,12}(?:答对|通过|成功|答完)',old):return 'independent'
        return 'reassess'
    return 'prepared' if it['status'] in ('ready','own') else 'unseen'

def validate_learning(it):
    q=it['id']
    tries=it.get('attempts',[])
    must(isinstance(tries,list),q+' invalid attempts')
    for a in tries:
        must(isinstance(a,dict) and set(a)<={'kind','result','support','unseen','issue','prompt','note','probe_id'},q+' invalid attempt')
        must(a.get('kind') in ('main','probe','transfer','select') and a.get('support') in ('none','cue','full')
             and a.get('result') in ('hit','partial','miss'),q+' describe actual attempt')
        must(type(a.get('unseen',False)) is bool,q+' invalid unseen')
        for n in ('issue','prompt','note','probe_id'):
            must(n not in a or text(a[n]),q+' invalid attempt '+n)
        if a.get('unseen'):
            must(a['kind'] in ('select','transfer') and text(a.get('prompt')),q+' record unfamiliar question')
            history=[it['question']]+[x['question'] for x in it.get('probes',[])]
            must(key(a['prompt']) not in map(key,history),q+' repeated prompt')
    prompts=[key(a.get('prompt')) for a in tries]
    for n,a in enumerate(tries):
        if a.get('unseen'):must(prompts[n] not in prompts[:n],q+' previously practiced question')
    if 'corrected_at' in it:must(natural(it['corrected_at']) and it['corrected_at']<=len(tries),q+' invalid correction boundary')
    if 'try_at' in it:must(natural(it['try_at']) and it['try_at']<=len(tries),q+' invalid try baseline')
    if 'recheck' in it:must(type(it['recheck']) is bool,q+' invalid correction flag')
    if 'evidence_versions' in it:
        v=it['evidence_versions']
        must(isinstance(v,dict) and all(text(k) and natural(x) and x>0 for k,x in v.items()),q+' invalid evidence links')

def validate_fact(f):
    must(isinstance(f,dict) and set(f)<={'revision','me','others','decision','result','unknown','source'},
         'Invalid event fields')
    must(natural(f.get('revision')) and f['revision']>0 and text(f.get('source')) and
         any(text(f.get(k)) for k in ('me','others','decision','result','unknown')),
         'Event needs revision, source and evidence')
    must(all(text(v) for k,v in f.items() if k!='revision'),'Invalid fact value')

def references(it):
    return set(filter(None,[key(it.get('story')),key(it.get('dig',{}).get('event'))])) | {key(x) for x in it.get('evidence_versions',{})}

def has_draft(it):
    return it['status'] in ('ready','own') or bool(it.get('answer') or it.get('outline')) or any(p.get('prepared') for p in it.get('probes',[]))

def check_claims(facts,sections,q):
    """Flag high-confidence literal contradictions. This is not semantic verification."""
    facts=key(facts)
    if not facts:return
    unknown=bool(re.search(r'(?:no|not|never|didn.t|did not).{0,35}(?:measur|track|quantif)|(?:no|without).{0,20}(?:metrics|error.rate data)|(?:没有|未|没做|沒有).{0,8}(?:统计|测量|追踪|衡量|量化|統計|測量|追蹤)',facts))
    manager=bool(re.search(r'(manager|lead|supervisor|director|client|board|主管|经理|上司|负责人|客户|經理|負責人).{0,15}(?:approved|signed off|authori[sz]ed|批准|审批|審批|拍板|授权|授權)|(?:approved|signed off) by (?:my |the )?(?:manager|lead|director|client)',facts))
    for section in sections:
        for sentence in re.split(r'[.!?。！？;；\n](?!\d)',key(section)):
            if manager and re.search(r'\bi (?:personally |alone )?(?:approved|signed off|authori[sz]ed|gave (?:the )?(?:final )?(?:approval|go-ahead))|我(?:亲自|本人|独自|最终|負責|负责)?(?:批准|审批|拍板|授权|審批|授權)',sentence):
                raise ValueError(q+' approval conflicts with evidence; check owner')
            if (unknown or re.search(r'\b(?:goal|target)\b|目标|目標',facts)) and re.search(
                r'\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|\d+)[ -]+per\s*cent\b|百分之[零一二三四五六七八九十百两\d]+',sentence):
                if not re.search(r'\b(?:target|goal|unverified|aimed)\b|目标|目標|未核实|未确认',sentence):
                    raise ValueError(q+' written percentage needs evidence review')
            for n in re.findall(r'\d+(?:\.\d+)?\s*%',sentence):
                if unknown and not re.search(r'goal|target|unverified|目标|目標|未核实|未确认',sentence):
                    must(False,q+' quantitative claim needs review')
                if re.search(r'goal|target|目标|目標',facts) and n in facts:
                    must(not re.search(r'fell|grew|increased|improved|decreased|reduced|下降|提高|降低|减少|提升',sentence)
                         or bool(re.search(r'goal|target|目标|目標',sentence)),q+' goal cannot substantiate an outcome')

def validate_record(d):
    events=d.get('events',{})
    must(isinstance(events,dict) and all(text(k) for k in events),'Invalid events')
    canon={key(k):v for k,v in events.items()}
    must(len(canon)==len(events),'Duplicate event ID')
    for f in events.values():validate_fact(f)
    validate_scope(d)
    gap_totals(d['items'])
    reports=d.get('debrief',[])
    must(isinstance(reports,list),'Invalid debrief')
    mains={x['id']:x for x in d['items']}
    known=set(mains)|{z['id'] for x in d['items'] for z in x.get('probes',[])}
    for r in reports:
        must(isinstance(r,dict) and set(r)<={'asked','source','match','id','difficulty','next','reported_result','round','practice_id','practice_from','premise_disputed'}
            and text(r.get('asked')) and r.get('source') in ('verbatim','recall')
            and r.get('match') in ('direct','partial','miss','unknown'),'Invalid debrief observation')
        if r['match'] in ('direct','partial'):must(text(r.get('id')) and r['id'] in known,'Link to original prompt ID')
        else:must('id' not in r,'Unmatched question cannot be a hit')
        must(all(text(v) for k,v in r.items() if k!='practice_from'),'Debrief values must be text')
        if 'practice_id' in r or 'practice_from' in r:
            must(r.get('practice_id') in mains and natural(r.get('practice_from'))
                 and r['practice_from']<=len(mains[r['practice_id']].get('attempts',[]))
                 and text(r.get('next')),'Need consent-linked main ID, next drill and baseline')
    if d['policy']!='normal':
        must(not reports and not events and all(not it.get('attempts') for it in d['items']),'Restricted coaching data')
    speech={}
    for i in d['items']:
        q=i['id'];refs=references(i)
        required=refs.intersection(canon)
        versions={key(k):x for k,x in i.get('evidence_versions',{}).items()}
        must(len(versions)==len(i.get('evidence_versions',{})) and set(versions)<=set(canon),q+' bad event binding')
        if not has_draft(i):continue
        must(not i.get('recheck'),q+' correction needs review before use')
        must(all(versions.get(k)==canon[k]['revision'] for k in required),q+' refresh changed event before use')
        sources=[i.get('facts','')]+[' '.join(str(t) for t in canon[k].values()) for k in required]
        fields=[i.get(k,'') for k in ('answer','opening','outline','reminder','why','focus','structure','intent')]+i.get('cues',[])
        for p in i.get('probes',[]):
            if p.get('prepared'):
                fields.append(p['prepared']['answer'])
                check_claims(p['prepared']['facts'],[p['prepared']['answer']],p['id'])
        check_claims(' '.join(sources),fields,q)
        if i['status']=='ready' and key(i.get('story')) and i.get('behavioral',True):
            k=(key(i['story']),key(i.get('answer')))
            if k in speech and (i.get('angle') or speech[k].get('angle')):
                raise ValueError(q+' same speech reused verbatim; change focus and ending')
            speech[k]=i

def correction(d,patch):
    """Replace one confirmed factual record and quarantine all its dependent drafts."""
    must(isinstance(d,dict) and d.get('policy')=='normal' and isinstance(patch,dict),'Corrections require normal mode')
    must(set(patch)<={'event','expected_revision','facts','also','confirmed'} and patch.get('confirmed') is True,
         'Use a confirmed replacement')
    event=patch.get('event')
    must(text(event) and isinstance(patch.get('facts'),dict) and natural(patch.get('expected_revision')),'Incomplete correction')
    out=copy.deepcopy(d)
    bank=out.setdefault('events',{})
    event=next((k for k in bank if key(k)==key(event)),event)
    previous=bank.get(event,{}).get('revision',0)
    must(patch['expected_revision']==previous,'Revision changed; read current facts')
    extra=patch.get('also',[])
    must(isinstance(extra,list) and all(text(x) and x in {i['id'] for i in d['items']} for x in extra),'Bad related ID')
    record=dict(patch['facts'],revision=previous+1)
    validate_fact(record)
    changed=[]
    for it in out['items']:
        if not (key(event) in references(it) or it['id'] in extra):continue
        changed.append(it['id'])
        # Save user text only in the private working snapshot. Never expose a retired outline.
        if it.get('outline'):
            out.setdefault('_private_outlines',{}).setdefault(it['id'],[]).append(it['outline'])
        it.pop('withheld',None)
        it.pop('safe_question',None)
        if it['label'] in ('JD-based','Resume-based','Company-based','Practice'):
            if re.search(r'[%％]|per\s*cent|百分之|approv|sign.ed off|批准|审批|降低|下降',it['question'],re.I):
                it['question']='Recheck premise '+it['id']
        # Keep the original question, neutral drill history, gap count and event links.
        for name in ('answer','opening','outline','why','facts','cues','cue_story','reminder','structure','intent','focus','angle','evidence_ref','practice'):
            if name in it:
                if name=='practice':
                    it[name]='Prior attempt; reassess after correction.'
                else:it.pop(name)
        for p in it.get('probes',[]):
            p.pop('prepared',None);p.pop('practice',None)
            p.pop('withheld',None)
            p['question']='Recheck premise '+p['id']
            p.pop('safe_question',None)
        for j,t in enumerate(it.get('attempts',[])):
            t.pop('note',None)
            t.pop('issue',None)
            if 'prompt' in t:
                t['prompt']='Retired drill '+it['id']+'-'+str(j+1)
        if 'dig' in it:
            g=it['dig']
            it['dig']={'gap':'Recheck evidence','state':'closed','event':event,'group_token':gap_id(it),'asked':['Step '+str(j+1) for j in range(len(g['asked']))]}
        if it['status']!='skip':it['status']='pending'
        it['recheck']=True
        it['corrected_at']=len(it.get('attempts',[]))
        v=it.setdefault('evidence_versions',{})
        for old in list(v):
            if key(old)==key(event):del v[old]
        v[event]=record['revision']
    must(changed,'No item linked to this event')
    if any(x in out.get('next','') for x in changed) or re.search(r'%|百分之|per\s*cent',out.get('next',''),re.I):
        match=re.search(r'Q\d+(?:\.\d+)?',out['next'])
        out['next']=match[0] if match else changed[0]
    for r in out.get('debrief',[]):
        if any(r.get(k,'').split('.')[0] in changed for k in ('id','practice_id')):
            for field in ('difficulty','reported_result'):r.pop(field,None)
            r['next']='Recheck corrected premise before practice'
            r['premise_disputed']='yes'
    bank[event]=record
    return out,changed

def gap_token(it):
    # Opaque ID preserves the shared limit in a neutral record without saving story text.
    import hashlib
    g=it['dig']
    incident=key(g.get('event') or it.get('story') or it['id'])
    return hashlib.sha256((incident+'\n'+prompt_key(g['gap'])).encode()).hexdigest()[:20]

def gap_id(it):
    g=it['dig']
    if g.get('group_token'):
        must(re.fullmatch('[a-f0-9]{20}',g['group_token']),'Invalid gap token')
        return g['group_token']
    if g.get('gap_id'):
        return gap_token(dict(it,dig=dict(g,gap=g['gap_id'])))
    return gap_token(it)

def gap_totals(items):
    counts={}
    for it in items:
        if 'dig' not in it:continue
        ident=gap_id(it)
        counts[ident]=counts.get(ident,0)+len(it['dig']['asked'])
        must(counts[ident]<=3,'More than three questions for the same event and gap')
    return counts

def redact(d,no_hints=False):
    """A neutral export is allow-listed, including all shared stories and previous attempts."""
    out=copy.deepcopy(d)
    for k in list(out):
        if k.startswith('_'):out.pop(k)
    restricted=d['policy']!='normal'
    explicit=no_hints or bool(d.get('no_hints'))
    if not (explicit or restricted or any(protected(it) for it in d['items'])):return out
    out={k:v for k,v in out.items() if k in ('role','mode','lang','policy','minutes','items')}
    out['no_hints']=True
    # Free-text context stays private. Keep only structured logistics.
    if not restricted and d.get('logistics'):
        x=d['logistics']
        out['logistics']={k:v for k,v in x.items() if k in ('panel','demo','minutes','round') and type(v) in (int,bool)}
    pointer=re.search(r'Q\d+(?:\.\d+)?',d.get('next',''))
    out['next']=pointer[0] if pointer and not restricted else {'en':'Resume permitted self-practice','zh':'按允许范围自行练习','zh-Hant':'按允許範圍自行練習'}[d['lang']]
    for n,it in enumerate(d['items']):
        row={k:v for k,v in it.items() if k in ('id','label','status','task','self_check','tier','private_until_attempt','include_in_study','behavioral','try_at','recheck','corrected_at','withheld')}
        row['priority']=it['priority'] if key(it['priority']) in ('high','medium','low','高','中','低') else '—'
        if row['status'] in ('ready','own'):
            row['withheld']=row['status']
            row['status']='open'
        if row['label'] in ('Official','Historical','Reported'):row['source']=it['id']
        row['question']=it['id']+' · …'
        if it.get('safe_question') is True and not restricted:
            row['safe_question']=True
            row['question']=it['question']
        if not restricted:
            if 'attempts' in it:
                row['attempts']=[]
                for j,a in enumerate(it['attempts']):
                    b={k:v for k,v in a.items() if k in ('kind','result','support','unseen','probe_id')}
                    if b.get('unseen'):b['prompt']='Withheld '+it['id']+'-'+str(j+1)
                    row['attempts'].append(b)
            if it.get('practice'):row['practice']='Attempt recorded; notes withheld.'
            if 'dig' in it:
                g=it['dig']
                row['dig']={'gap':'…','state':g['state'] if g['state'] in ('asking','closed') else 'closed',
                            'group_token':gap_id(it),'asked':['#'+str(j+1) for j in range(len(g['asked']))]}
                if g['state'] not in ('asking','closed'):row['held_update']=g['state']
            if it.get('held_update'):row['held_update']=it['held_update']
            if it.get('probes'):
                row['probes']=[]
                for p in it['probes']:
                    z={k:p[k] for k in ('id','try_at','private_until_attempt','withheld') if k in p}
                    z['question']=p['id']+' · …'
                    if p.get('safe_question') is True:
                        z['safe_question']=True
                        z['question']=p['question']
                    if p.get('prepared'):z['withheld']=True
                    if p.get('practice'):z['practice']='Attempt recorded.'
                    row['probes'].append(z)
        else:row.pop('try_at',None);row.pop('corrected_at',None)
        out['items'][n]=row
    return out

def summary_debrief(d):
    must(d['policy']=='normal','Restricted')
    real=d.get('debrief',[])
    return {'recalled':len(real),'coverage':{k:sum(x['match']==k for x in real) for k in ('direct','partial','miss','unknown')},
            'practice_next':[x['next'] for x in real if x.get('next')]}
