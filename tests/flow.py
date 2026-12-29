"""Run after building. Documents intentional exceptions for private outlines and cue cards."""
from pathlib import Path
import sys, tempfile, json, copy, zipfile, re, html
from xml.etree import ElementTree as ET
sys.dont_write_bytecode=True
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'tests'))
from build import materials
version,canonical=materials()
with tempfile.TemporaryDirectory() as work:
    tmp=Path(work)
    with zipfile.ZipFile(base/f'dist/interview-coach-v{version}.zip') as z:
        files={n for n in z.namelist() if not n.endswith('/')}
        for n in files:
            assert n.startswith('interview-coach/') and '..' not in Path(n).parts and z.read(n)==(base/n).read_bytes()
        z.extractall(tmp)
    pkg=tmp/'interview-coach'
    sys.path.insert(0,str(pkg/'scripts'))
    from prep import EXAMPLE, check, portable, review_plan, summary
    from coach import correction, held, mastery
    from export import deliver, content
    res=[]
    def test(name,ok,observed):
        res.append([name, 'PASS' if ok else 'FAIL', observed])
    def accepts(x):
        try:check(x)
        except (ValueError,KeyError,TypeError):return False
        return True
    def snapshot(*it,**kw):
        return dict(dict(EXAMPLE,items=list(it),next=it[0]['id'],minutes=10),**kw)
    def ready(**kw):return dict(copy.deepcopy(EXAMPLE['items'][0]),**kw)
    def blank(**kw):return dict(copy.deepcopy(EXAMPLE['items'][1]),**kw)
    def attempt(kind='main',result='hit',**kw):return dict(kind=kind,result=result,support='none',**kw)
    def doc(out):
        with zipfile.ZipFile(out/'Interview-Full-Answers.docx') as a:
            return ' '.join(ET.fromstring(a.read('word/document.xml')).itertext())
    def md(out):return (out/'Interview_Progress.md').read_text(encoding='utf8')
    def page(out):return re.sub('<[^>]*>',' ',html.unescape((out/'Interview-Cheat-Sheet.html').read_text(encoding='utf8')))
    def change(d):
        return correction(d,{'event':'guide','expected_revision':0,'confirmed':True,'facts':{'source':'user update','me':'I only gathered feedback.','decision':'The manager approved the pilot.','unknown':'No effect measured.'}})[0]
    def held_item(**kw):return ready(private_until_attempt=True,try_at=0,task='try',**kw)
    chat=(base/f'dist/Interview-Coach-Chat-v{version}.txt').read_text(encoding='utf8')
    shared=[p for p in (pkg/'references').glob('*.md') if p.name!='render.md']
    test('C1',all(chat.count(p.read_text(encoding='utf8').strip())==1 for p in shared),sorted(x.name for x in shared))
    en,zh=[(base/path).read_text(encoding='utf8') for path in ['README.md','README.zh-CN.md']]
    common=(pkg/'SKILL.md').read_text(encoding='utf8').split('---',2)[2].split('## Load the needed step only')[0].strip()
    test('C2',all(all(n in s for n in ('5–8','12–18','20–30')) for s in (en,zh,common,chat)) and chat.count(common)==1,'Quick, Standard, Deep')
    sample=json.loads((base/'examples/Interview_Progress.md').read_text(encoding='utf8').split(chr(96)*3+'json')[1].split(chr(96)*3)[0])
    plan=review_plan(check(sample))
    test('C3',plan['suggested'][0]['id']=='Q02' and plan['optional']==['Q01'],plan['suggested'])
    only=tmp/'one'
    deliver(snapshot(held_item()),only,'progress')
    test('C4',all(x not in md(only) for x in ('permit guide','clerk tested','Keep roles clear.')),'single hidden main')
    # The same incident as the README example, with one question to try cold.
    shared=copy.deepcopy(sample)
    q1,q2=shared['items']
    q2.update(try_at=len(q2['attempts']),private_until_attempt=True,task='try')
    shared['next']='Q02'
    out=tmp/'shared'
    deliver(shared,out,'progress')
    doc1=md(out)
    state=json.loads(doc1.split(chr(96)*3+'json')[1].split(chr(96)*3)[0])
    test('A1',q2['answer'] not in doc1 and 'screenshot' not in doc1.lower() and '截图' not in doc1,{'hidden_answer_absent':q2['answer'] not in doc1,'Q01_still_contains_detail':'screenshot' in state['items'][0].get('facts','').lower(),'event_reveals_detail':'截图' in str(state.get('events'))})
    # Blind attempts protect the whole progress record.
    out=tmp/'global'
    d=snapshot(ready(include_in_study=False),held_item(id='Q02',question='Which action was yours?',story='different',cue_story='different'))
    deliver(d,out,'progress')
    test('C9',ready()['answer'] not in md(out) and ready()['answer'] in portable(snapshot(ready(include_in_study=False))), 'protected progress takes precedence over study-only settings')
    out=tmp/'child'
    pr={'id':'Q01.1','question':'Who reviewed the guide?','prepared':{'parent_story':'guide','answer':'A clerk reviewed it.','facts':'A clerk reviewed the guide.'}}
    raw=snapshot(ready(probes=[pr]))
    try:
        c=deliver(raw,out,'answers',{'Q01.1'})
        verdict='A clerk reviewed it.' in doc(out) and ready()['answer'] not in doc(out)
    except ValueError as e:
        c=str(e);verdict=False
    test('A3',verdict,c)
    out=tmp/'childonly'
    c=deliver(snapshot(blank(id='Q01',story='guide',probes=[pr])),out,'answers,html')
    test('C5','A clerk reviewed it.' in doc(out) and c['prepared']==0 and len(c['delivered'])==1,c['delivered'])
    # Retired result in a prior follow-up and practice history.
    old='How did you reduce errors by 30%?'
    oldd=snapshot(ready(probes=[{'id':'Q01.1','question':old}],attempts=[attempt('probe',probe_id='Q01.1',prompt=old)]))
    fixed=check(change(oldd))
    out=tmp/'patch'
    deliver(fixed,out,'progress')
    test('A4',old not in md(out),{'obsolete_prompt_copies':md(out).count(old),'status':fixed['items'][0]['status']})
    out=tmp/'patch2'
    manual=snapshot(ready(status='own',outline='I collected feedback. Check which team used it.'))
    manual['items'][0]={k:v for k,v in manual['items'][0].items() if k in ('id','question','label','priority','status','story','outline')}
    m=change(check(manual))
    deliver(m,out,'progress')
    test('A5',m['_private_outlines']['Q01']==[manual['items'][0]['outline']] and manual['items'][0]['outline'] not in md(out),'original kept privately until reviewed')
    # Hidden trial redaction losing prior performance.
    d=snapshot(held_item(attempts=[attempt('probe',probe_id='Q01.1')],probes=[pr]))
    test('C10',held(check(d)['items'][0]),{'main_hold_after_child_only':held(d['items'][0])})
    # Previously practiced elsewhere must not count as a new question.
    d=snapshot(ready(attempts=[attempt('transfer',unseen=True,prompt=blank()['question'])]),blank())
    test('A7',not accepts(d),{'accepted':accepts(d),'mastery':mastery(d['items'][0])})
    d=snapshot(ready(probes=[{'id':'Q01.1','question':'What was the cost?'}]),blank(probes=[{'id':'Q02.1','question':'What was the cost?'}]))
    test('A8',not accepts(d),{'repeated_probe_accepted':accepts(d)})
    d=snapshot(ready(attempts=[attempt(),attempt('probe',probe_id='Q99.7')],probes=[pr]))
    test('A9',not accepts(d),{'accepted_phantom_child':accepts(d),'mastery':mastery(d['items'][0])})
    d=snapshot(ready(attempts=[attempt('select',unseen=True,prompt='What tradeoff did you make?')]))
    out=tmp/'selection'
    c=deliver(d,out,'progress')
    test('A10',c['practiced']==0 and c['selected']==1 and c['main']==0,{'practice_count':c['practiced'],'mastery':mastery(d['items'][0]),'header':summary(d)})
    # A real correction can be presented in plain language.
    x=ready(facts='My supervisor approved the launch. I collected feedback.',opening='I authorized the launch.',answer='I authorized the launch. I collected feedback.')
    test('A11',not accepts(snapshot(x)),{'ownership_paraphrase_accepted':accepts(snapshot(x))})
    x=ready(facts='The goal was a 30% reduction. We never measured it.',opening='I cut errors by thirty percent.',answer='I cut errors by thirty percent. I wrote the guide.')
    test('A12',not accepts(snapshot(x)),{'goal_as_words_accepted':accepts(snapshot(x))})
    d=snapshot(ready(),blank(status='pending'),minutes=7)
    out=tmp/'pending'
    deliver(d,out,'answers,html',{'Q02'})
    c=deliver(d,tmp/'pending2','answers,html',{'Q01','Q02'})
    test('C6','Q02' in page(tmp/'pending2') and blank()['question'] not in page(tmp/'pending2') and c['pending']==['Q02'],'pending IDs only when ready card also present')
    # A no-hints attempt with a saved, realistic transfer prompt.
    d=snapshot(held_item(attempts=[attempt('transfer',unseen=True,prompt='How did a clerk verify that your rewritten permit guide worked?')]))
    out=tmp/'prompt'
    deliver(d,out,'progress')
    test('A13','rewritten permit guide' not in md(out),{'transfer_prompt_reveals_story':'rewritten permit guide' in md(out)})
    # Main versus custom outlines
    d=snapshot(blank(status='own',outline='Deadline → urgent cases first → check in'))
    out=tmp/'own'
    c=deliver(d,out,'html,answers')
    test('A14',d['items'][0]['outline'] in page(out) and d['items'][0]['outline'] in doc(out) and 'Opening' not in page(out) and 'Spoken answer' not in doc(out) and 'An outline stays' in en and '只有本人提纲' in zh,{'verbatim_outline':d['items'][0]['outline'] in page(out),'has_opening':'Opening' in page(out),'has_spoken_answer':'Spoken answer' in doc(out)})
    # A prepared study packet includes a non-behavioral motivation question.
    x=ready(behavioral=False,question='Why this role?',answer='I want to teach. I enjoy training.',opening='I want to teach.',facts='I enjoy training.',intent='Fit',cues=['Training'],structure='Interest → job')
    del x['story'],x['cue_story']
    out=tmp/'nonstory'
    deliver(snapshot(x),out,'answers,html,progress')
    test('C7',x['opening'] in page(out) and x['answer'] in doc(out),'non-behavioral main included')
    # Only requested IDs in the downloaded files, although totals use the full session.
    out=tmp/'scope'
    c=deliver(sample,out,'answers,html',{'Q01'})
    test('C8',c['study_ids']==['Q01'] and 'Q02' not in page(out) and 'Q02' not in doc(out),{'included':c['study_ids'],'prepared_for_whole_job':c['prepared']})
    d=snapshot(ready(probes=[dict(pr,private_until_attempt=True)]))
    test('A6',accepts(d),{'child_flag_accepted':accepts(d)})
    d=snapshot(held_item(),next='Q01')
    out=tmp/'count'
    c=deliver(d,out,'progress')
    test('A2','Ready 1' in md(out) or 'Withheld 1' in md(out),{'before':summary(d),'export':md(out).splitlines()[4]})
    # Two independent parent branches point to one underlying event and gap.
    g=dict(state='asking',gap='Who used the guide?',asked=['Which role checked the guide?','Who did the test?','Who ran the form?'])
    other=dict(state='asking',gap=g['gap'],asked=['Was there a tester?'])
    x=blank(status='pending',story='guide',dig=other)
    d=snapshot(ready(dig=g),x)
    test('A15',not accepts(d) or sum(gap['remaining'] for gap in review_plan(d)['gaps'])==0,{'remaining':review_plan(d)['gaps'] if accepts(d) else None})
    # With explicit timing, stale Q01.1 should not become the next prompt if it was never created.
    d=snapshot(ready(),next='Q97.8')
    test('A16',not accepts(d),{'unresolvable_next_passes':accepts(d)})
    # Count and preserve unresolved, unselected and mature as distinct categories.
    c=deliver(snapshot(ready(status='skip'),blank(status='pending')),tmp/'nostudy','answers,html,progress')
    test('C11',c['delivered']==['Interview_Progress.md'] and not c['study_ids'],c['delivered'])
    # If an external employer permits self-practice only, the user must not see any prepared content.
    d=snapshot(blank(status='open'),policy='self-only')
    c=deliver(d,tmp/'selfonly','answers,html,progress')
    test('C12',c['delivered']==['Interview_Progress.md'] and not c['study_ids'],c['delivered'])
    # Check the difference between a composed answer and an attempted answer.
    q=ready(attempts=[attempt('main',result='miss'),attempt('select')])
    test('C13',mastery(q)=='selected' and review_plan(check(snapshot(q)))['suggested'][0]['focus']=='retry',mastery(q))
    test('R01',canonical==chat,'entire chat mirrors the source and launcher')
    neutral=snapshot(ready(),brief='Name of my secret project',next='Q01 use the secret project')
    out=tmp/'nohints'
    receipt=deliver(neutral,out,no_hints=True)
    test('R02',receipt['delivered']==['Interview_Progress.md'] and 'secret project' not in md(out) and ready()['answer'] not in md(out),'explicit neutral progress')
    test('R03',receipt['prepared']==1 and 'Ready 1' in md(out) and 'Withheld 1' in md(out),'counts retained')
    test('R04',not accepts(snapshot(ready(probes=[pr],attempts=[attempt('probe',probe_id='Q02.1')]),blank(probes=[dict(pr,id='Q02.1',question='Who else reviewed?',prepared={'answer':'B','facts':'B','parent_story':'x'})],story='x'))),'cross-parent child ID')
    d=snapshot(ready(probes=[dict(pr,private_until_attempt=True,try_at=0)]),next='Q01.1')
    r=deliver(d,tmp/'lockedchild','answers,html,progress')
    test('R05',len(r['delivered'])==1 and 'A clerk reviewed' not in md(tmp/'lockedchild') and 'Q01.1' in md(tmp/'lockedchild'),'child blocked')
    d['items'][0]['attempts']=[attempt()]
    test('R06',review_plan(check(d))['no_hints']==['Q01.1'],'main cannot unlock child')
    d['items'][0]['attempts'].append(attempt('probe',probe_id='Q01.1'))
    test('R07',not review_plan(check(d))['no_hints'] and 'A clerk reviewed' in portable(d),'matching attempt unlocks')
    r=deliver(shared,tmp/'blindbundle','answers,html,progress')
    test('R08',r['delivered']==['Interview_Progress.md'],'shared evidence suppresses sibling cards')
    s=copy.deepcopy(sample)
    s['items'][0]['dig']=g
    s['items'][1]['dig']=dict(other,asked=[])
    test('R09',sum(x['remaining'] for x in review_plan(check(s))['gaps'])==0,'one budget for all aliases')
    test('R10',sum(x['remaining'] for x in review_plan(check(json.loads(portable(s,True).split(chr(96)*3+'json')[1].split(chr(96)*3)[0])))['gaps'])==0,'portable gap counter')
    test('R11',not accepts(snapshot(ready(attempts=[attempt('transfer',unseen=True,prompt='What would change?')]),blank(attempts=[attempt('transfer',unseen=True,prompt='WHAT would change ?')]))),'global reuse of an unseen prompt')
    test('R12',not accepts(snapshot(ready(facts='主管批准上线。没有测量效果。',answer='我授权上线。',opening='我授权上线。'))),'Chinese delegation')
    test('R13',not accepts(snapshot(ready(facts='没有测量效果。',answer='下降百分之三十。',opening='下降百分之三十。'))),'Chinese quantity')
    test('R14',accepts(snapshot(ready(facts='No impact measured.',answer='Our target was thirty percent.',opening='Our target was thirty percent.'))),'marked targets are permitted')
    test('R15',all('v'+version in s and 'Q02.1' in s and '12–18' in s for s in (zh,en)) and 'mapped to candidate evidence or gaps' not in chat,'guide parity')
    test('R16',ready()['answer'] not in portable(snapshot(held_item())) and 'guide' not in portable(snapshot(held_item())),'neutral state')
    test('R17',not accepts(snapshot(ready(attempts=[attempt('probe')]))),'probe needs an ID')
    test('R18',not accepts(snapshot(ready(attempts=[attempt('probe',probe_id='Q01.4')]))),'unattached probe')
    neutral_cli=tmp/'cli.json'
    neutral_cli.write_text(json.dumps(neutral),encoding='utf8')
    import subprocess
    cmd=[sys.executable,'-S',str(pkg/'scripts/export.py'),str(neutral_cli),'--out',str(tmp/'cli'),'--only','progress','--no-hints']
    response=subprocess.run(cmd,capture_output=True,text=True,check=True)
    test('R19',json.loads(response.stdout)['delivered']==['Interview_Progress.md'] and 'secret project' not in md(tmp/'cli'),'no-hints CLI')
    for p in (base/'README.md',base/'README.zh-CN.md'):
        import re
        document=p.read_text(encoding='utf8')
        links=re.findall(r'\]\(([^)]+)\)',document)
        def resolved(s):
            if s.startswith('#'):return 'name="'+s[1:]+'"' in document
            if '/raw/refs/heads/main/' in s:s=s.split('/raw/refs/heads/main/')[-1]
            if s.startswith('https://'):return True
            return (base/s).is_file() and (not s.startswith('dist/') or 'v'+version in s)
        test('links '+p.name,all(resolved(s) for s in links),'all current links')
    print('Flow checks',len(res),'passed',sum(x[1]=='PASS' for x in res))
    for x in res:
        if x[1]=='FAIL':print(x)
    sys.path.pop(0)
    if any(v[1]=='FAIL' for v in res):sys.exit(1)
