import copy, json, subprocess, sys, zipfile, tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
W=Path(__file__).resolve().parent
from build import materials
package=W.parent/'dist'/('interview-coach-v'+materials()[0]+'.zip')
t=tempfile.TemporaryDirectory()
P=Path(t.name)
with zipfile.ZipFile(package) as z:
 for n in z.namelist():
  src=W.parent/n
  if not n.startswith('interview-coach/') or '..' in Path(n).parts or not src.is_file() or src.read_bytes()!=z.read(n):
   raise ValueError('Bundled skill differs from repository source')
 z.extractall(P)
S=P/'interview-coach/scripts'
sys.path.insert(0,str(S))
from prep import check, review_plan, portable, portable_state, sheet, EXAMPLE,summary
from coach import correction,mastery,validate_record,held,summary_debrief
from export import deliver,content
checks=[]
def ok(t,expr):
 if not expr:raise ValueError('FAILED '+t)
 checks.append(t)
def no(t,fn):
 try:fn()
 except ValueError:ok(t,True);return
 raise AssertionError('accepted '+t)
def row(n,**kw):
 return dict(dict(id=f'Q{n:02d}',label='User',question=f'Skill for {n}?',status='open',priority='High'),**kw)
def ready(n,**kw):
 x=dict(EXAMPLE['items'][0],id=f'Q{n:02d}',question=f'What was your role in step {n}?',angle='use '+str(n),focus='issue '+str(n),evidence_ref='E03 + S'+str(n),story='E03',cue_story='E03',opening='I collected feedback.',answer=f'I collected feedback. I checked item {n}.',facts='I collected feedback. My manager approved. We never measured error rates.',cues=['Five feedback forms'])
 return dict(x,**kw)
def snap(*rows,**kw):
 return dict(dict(EXAMPLE,brief='15 minute panel. A demo is required.',logistics={'minutes':15,'panel':True,'demo':True},next='Q02.1' if any(z['id']=='Q02.1' for i in rows for z in i.get('probes',[])) else rows[0]['id'],items=list(rows),minutes=4),**kw)
def trial(kind='main',result='hit',support='none',**kw):return dict(kind=kind,result=result,support=support,**kw)
def rev(d):return review_plan(check(d))
a=ready(1,self_check='blocked',priority='Low',practice='Passed twice without hints')
b=ready(2,self_check='solid',practice='Needed full prompt; failed both attempts.')
v=rev(snap(a,b))
ok('原失败用例，旧版英文记录中两次独立通过让位给两次失败',v['suggested']==[dict(id='Q02',focus='retry',minutes=4)] and v['optional']==['Q01'])
v=rev(snap(dict(a,practice='连续两次独立回答成功'),dict(b,practice='两次都需要提示')))
ok('旧版中文记录也会影响排序',v['suggested'][0]['id']=='Q02')
a.update(attempts=[trial(),trial()]);b.update(attempts=[trial(result='miss'),trial(support='full')])
v=rev(snap(a,b))
ok('结构化观察覆盖相反的初评',v['suggested'][0]['id']=='Q02' and v['mastery']=={'Q01':'independent','Q02':'supported'})
ok('不会篡改预测题序',v['original']==['Q01','Q02'])
ok('不超出剩余时间',sum(i['minutes'] for i in v['suggested'])<=4)
ok('跳过始终优先',not rev(snap(a,dict(b,status='skip')))['suggested'])
ok('明确选择写稿覆盖自动调整',rev(snap(dict(a,task='draft'),b))['suggested'][0]['id']=='Q01')
ok('新回答跑题会重新进入队列',mastery(dict(a,attempts=[trial(),trial(result='miss')]))=='retry')
ok('凭草稿不能算练过',mastery(ready(1))=='prepared')
ok('未准备不冒充已准备',mastery(row(2))=='unseen')
ok('选故事不是迁移成功',mastery(dict(a,attempts=[trial(kind='select')]))=='selected')
ok('旧题换说法不自动算迁移',mastery(dict(a,attempts=[trial(kind='transfer')]))=='independent')
ok('有提示的陌生题不能升级',mastery(dict(a,attempts=[trial(kind='transfer',unseen=True,prompt='New?',support='cue')]))=='supported')
ok('脱稿新题命中记录迁移',rev(snap(dict(a,attempts=[trial(kind='transfer',unseen=True,prompt='New?')])))['mastery']['Q01']=='transfer')
ok('追问表现单独可见',mastery(dict(a,probes=[dict(id='Q01.1',question='Who checked?')],attempts=[trial(),trial(kind='probe',probe_id='Q01.1')]))=='followup')
ok('只有练习文本无可靠信号时建议再次检查',mastery(ready(1,practice='Played once.'))=='reassess')
for name,attempts in [('不给新题内容',[trial('transfer',unseen=True)]),('原主问冒充陌生题',[trial('transfer',unseen=True,prompt=a['question'])]),('复用迁移题',[trial('transfer',unseen=True,prompt='New?')]*2),('非法评分',[trial(result='good')]),('虚假提示状态',[trial(support='unknown')])]:
 no(name,lambda:check(snap(dict(a,attempts=attempts))))
z=ready(2,cues=['I approved the launch → saved 30%'])
no('旧主稿和新版提示卡审批人不一致被拦截',lambda:check(snap(z)))
no('提示卡加入未测量的结果被拦截',lambda:check(snap(dict(z,cues=['Errors fell by 30%']))))
child={'id':'Q02.1','question':'How much was saved?','prepared':dict(parent_story='E03',facts='30% was the target only.',answer='Errors fell by 30%.')}
no('目标数字不能在子题冒充实绩',lambda:check(snap(ready(2,probes=[child]))))
no('中文角色冲突',lambda:check(snap(ready(1,facts='主管批准了发布',cues=['我批准上线']))))
no('中文未量化结果',lambda:check(snap(ready(1,facts='没有统计效果',cues=['提升30%']))))
no('同角度同故事改题号照搬全文',lambda:check(snap(ready(1),dict(ready(1),question='Different prompt?',id='Q02'))))
non=ready(3,behavioral=False);del non['story'];del non['cue_story']
ok('动机等非故事问题不再强制伪造事件编号',bool(check(snap(non))))
facts={'me':'Compiled five forms','decision':'Approved by manager','unknown':'No effect measured','source':'User correction'}
patch=dict(event='E03',expected_revision=0,confirmed=True,facts=facts,also=['Q03'])
d=snap(a,dict(b,probes=[child]),ready(3,story='alias',cue_story='alias'),ready(4,story='E99',cue_story='E99'),ready(5,status='skip'))
corrected,ids=correction(d,patch);check(corrected)
old=P/'before.json'; diff=P/'patch.json'; new=P/'corrected.json'
old_input=copy.deepcopy(d)
old_input['items'][0]['attempts'][0].update(issue='Expired trial claim',note='Superseded review')
old.write_text(json.dumps(old_input),encoding='utf8')
diff.write_text(json.dumps(patch),encoding='utf8')
cmd=[sys.executable,str(S/'prep.py'),'correct',str(old),'--patch',str(diff),'--out',str(new)]
receipt=subprocess.run(cmd,capture_output=True,text=True)
ok('更正命令返回全部受影响的编号和更新后的进度',receipt.returncode==0 and json.loads(receipt.stdout)['recheck']==ids and json.loads(new.read_text())==corrected)
ok('旧反馈中的失效事实一同撤回，原始记录保留',all(v not in new.read_text() and v in old.read_text() for v in ('Expired trial claim','Superseded review')))
ok('更正命令拒绝覆盖已有文件',subprocess.run(cmd,capture_output=True).returncode!=0 and json.loads(new.read_text())==corrected)
ok('同一事件与用户确认的别名同时失效',ids==['Q01','Q02','Q03','Q05'])
ok('未关联分支完整保留',d['items'][3]==corrected['items'][3])
ok('跳过分支未被重开',corrected['items'][4]['status']=='skip')
ok('已撤回的追问、旧结果和卡片文字不进入新进度','Errors fell by 30%' not in portable(corrected) and 'prepared' not in corrected['items'][1]['probes'][0])
ok('原始快照未被修改','events' not in d and 'prepared' in d['items'][1]['probes'][0])
ok('职权分离的事实记录可用',corrected['events']['E03']==dict(facts,revision=1))
no('旧版本更正不能覆盖新事实',lambda:correction(corrected,patch))
no('用户未确认的推测不可更新',lambda:correction(d,dict(patch,confirmed=False)))
no('缺原始依据时拒绝更新',lambda:correction(d,dict(patch,facts={'me':'Won'})))
no('缺少关联题拒绝空更新',lambda:correction(d,dict(patch,event='E77',also=[])))
r=deliver(corrected,P/'after','answers,html,progress')
ok('未重审题只以待确认给出',r['study_ids']==['Q04'] and r['pending']==['Q01','Q02','Q03'])
bad=copy.deepcopy(corrected);bad['items'][0]=a
no('旧稿绕过重审被拦截',lambda:check(bad))
bad['items'][0]=dict(a,evidence_versions={'E03':1})
ok('核查过的稿件可以只恢复一题',bool(check(bad)))
bad['events']['E03']['revision']=2
no('事实记录变更后旧版本不能直接使用',lambda:check(bad))
p=ready(2,task='try',private_until_attempt=True,try_at=1,attempts=[trial(result='miss')],probes=[dict(child,prepared=dict(child['prepared'],answer='No measured result.'))],dig={'gap':'Individual use','state':'asking','asked':['Who tried it?','Who checked?']})
d=snap(p,minutes=6)
s=portable(d);res=json.loads(s.split('```json')[1].split('```')[0]);u=res['items'][0]
ok('隐藏稿件不删除面试形式和演示要求',res['logistics']==d['logistics'] and 'brief' not in res)
ok('保留时间与追问停点',res['minutes']==6 and res['next']==u['probes'][0]['id'])
ok('盲答保留补问状态和已用次数，隐藏原文',u['dig']['state']==p['dig']['state'] and len(u['dig']['asked'])==2 and 'Who tried it?' not in s and rev(res)['gaps'][0]['remaining']==1)
ok('曾经练过的事实保留，不能泄露答案',u['attempts']==p['attempts'] and all(t not in s for t in [p['answer'],p['cues'][0],p['facts'],'No measured result.']))
ok('重复暂停不清空状态',portable_state(res)==res)
ok('旧尝试不解除新一轮试答保护',held(p))
p['attempts'].append(trial())
ok('新独立尝试之后自动解除保护',not held(p) and rev(d)['no_hints']==[] and rev(d)['suggested'][0]['focus']=='wait')
p2=copy.deepcopy(p);p2.pop('dig')
ok('已完成独立尝试且无待补项时变为选练',rev(snap(p2))['optional']==['Q02'])
ok('旧版实际试答优先于最初的试答标记',not held(ready(2,self_check='try',practice='Answered once.')))
p=ready(2,status='open',probes=[dict(child,prepared=dict(child['prepared'],answer='No measured result.'))])
for k in ['answer','facts','opening','cues','cue_story']:del p[k]
r=deliver(snap(p),P/'child','answers,html')
ok('只写好追问时允许导出，不充当主问',r['delivered']==['Interview-Full-Answers.docx'] and r['child_answers']==['Q02.1'] and r['prepared']==0)
report=[{'asked':'What did you do?','source':'verbatim','match':'direct','id':'Q01'}, {'asked':'How did you assess?','source':'recall','match':'partial','id':'Q02','next':'Measure a task.'}, {'asked':'What about budget?','source':'recall','match':'miss'}, {'asked':'Forgot exact question','source':'recall','match':'unknown'}]
d=snap(a,b,debrief=report)
m=summary_debrief(check(d))
ok('复盘区分直接命中、部分、漏题和未知',m['coverage']==dict(direct=1,partial=1,miss=1,unknown=1))
ok('复盘沉淀下一步，题单未被改写',m['practice_next']==['Measure a task.'] and [i['id'] for i in d['items']]==['Q01','Q02'])
ok('导出后保留复盘来源',portable_state(d)['debrief']==report)
no('事后补造预测编号会被拒绝',lambda:check(dict(d,debrief=[dict(report[0],id='Q99')])))
no('漏题不可伪装成命中',lambda:check(dict(d,debrief=[dict(report[-2],id='Q01')])))
no('推测冒充原话会被拒绝',lambda:check(dict(d,debrief=[dict(report[0],source='inference')])))
no('自练限制不会输出评价记录',lambda:check(snap(row(1),policy='self-only',debrief=report[:1])))
f=P/'saved.md';f.write_text(portable(d),encoding='utf8')
for action in ('check','review','debrief'):
 r=subprocess.run([sys.executable,str(S/'prep.py'),action,str(f)],capture_output=True,text=True)
 ok('直接读取 Markdown 续练文件 '+action,r.returncode==0)
ok('孤立的追问答对不等于主问题已过',mastery(ready(1,attempts=[trial('probe')]))=='reassess')
ok('更正发生后不使用旧成绩判断新稿',mastery(corrected['items'][0])=='recheck')
restored=dict(corrected['items'][0],recheck=False)
ok('核对事实不能代替重新作答',mastery(restored)=='reassess')
guided=snap(a,debrief=[dict(report[0],practice_id='Q01',practice_from=2,next='Check the rollout result')])
ok('同意复练后真实弱点可进入下一次安排',rev(guided)['suggested'][0]['focus']=='retry')
guided['items'][0]=dict(a,attempts=a['attempts']+[trial()])
ok('练过一次后不反复强加复盘任务',rev(guided)['optional']==['Q01'])
ok('未指定练习关联时复盘不改旧成绩',rev(snap(a,debrief=report[:1]))['optional']==['Q01'])
no('不允许用不存在的尝试次数挂复盘',lambda:check(snap(a,debrief=[dict(report[0],practice_id='Q01',practice_from=20,next='Retry')])))
# Entrypoints must ship the same instructions and point at the active release.
project=W.parent
version=package.stem.split('-v')[-1]
chat_path=project/'dist'/('Interview-Coach-Chat-v'+version+'.txt')
chat=chat_path.read_text(encoding='utf8')
skill=(P/'interview-coach/SKILL.md').read_text(encoding='utf8')
common=skill.split('---',2)[2].split('## Load the needed step only')[0].strip()
ok('两版共用同一开场与模式选择流程',bool(common) and chat.count(common)==1)
ok('两个入口共用完整出题规则',chat.count((P/'interview-coach/references/questions.md').read_text(encoding='utf8').strip())==1)
for guide in ('README.md','README.zh-CN.md'):
 doc=(project/guide).read_text(encoding='utf8')
 ok(guide+' 下载入口指向受测版本',chat_path.name in doc and package.name in doc)
 launch=doc.split(chr(96)*3+'text',1)[1].split(chr(96)*3,1)[0].split('[',1)[0]
 ok(guide+' 启动示例不指定题数',not any(v.isdigit() for v in launch) and not any(w in launch.lower() for w in ('six main','six questions','六道','六个')))
print('PASS',len(checks),flush=True)
subprocess.run([sys.executable,'-S',str(W/'flow.py')],check=True)
