#!/usr/bin/env python3
"""Local preparation exports. One checked snapshot and a new directory per delivery."""
import argparse, io, json, os, re, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path
from xml.sax.saxutils import escape
from xml.etree import ElementTree as ET
from coach import protected_ids, progress_counts
from prep import LANG, check, portable, require, sheet, unique, visible

LABELS={
'en':('Full Answers','Focus','Source','Why this story','Structure','Spoken answer','Possible follow-ups','Cues','Questions prepared'),
'zh':('完整口述稿','考点','素材出处','选材理由','回答结构','参考口述稿','可能追问','记忆线索','已整理题目'),
'zh-Hant':('完整口述稿','考點','素材出處','選材理由','回答結構','參考口述稿','可能追問','記憶線索','已整理題目')}
BASE={'answers':'Interview-Full-Answers','sheet':'Interview-Cheat-Sheet','progress':'Interview_Progress'}
def content(d,cards=False):
    """Produce typed text blocks. Both sheet formats use the same authorized fields."""
    l=LABELS[d['lang']];w=LANG[d['lang']]
    yield 'Tag','INTERVIEW COACH     /     '+('CUE CARDS' if cards else 'FULL ANSWERS')
    yield 'Title',(w[0] if cards else l[0])+'  ·  '+d['role']
    blocked=protected_ids(d['items'])
    for i in d['items']:
        if not visible(i) or i['id'] in blocked:continue
        if i['status'] not in ('ready','own'):
            if not cards:
                for z in i.get('probes',[]):
                    if z.get('prepared'):
                        yield 'Heading1',z['id']+'   '+z['question']
                        yield 'Normal',z['prepared']['answer']
            continue
        yield 'Heading1',i['id']+'   '+i['question']
        if i['status']=='own':
            yield 'Label',w[4]
            yield 'Normal',i['outline']
        elif cards:
            yield 'Info',i['intent']+'   /   '+i['structure']
            yield 'Label',w[1]
            yield 'Lead',i['opening']
            for cue in i['cues']:yield 'Cue',cue
            if i.get('reminder'):yield 'Note',w[2]+'   '+i['reminder']
        else:
            for field,label in [('intent',l[1]),('evidence_ref',l[2]),('why',l[3]),('structure',l[4])]:
                if i.get(field):yield 'Info',label+'    '+i[field]
            yield 'Label',l[5]
            yield 'Normal',i['answer']
            yield 'Info',l[7]+'    '+'   /   '.join(i['cues'])
            if i.get('reminder'):yield 'Note',w[2]+'    '+i['reminder']
        if i.get('probes') and (not cards or d.get('show_probes')):
            yield 'Label',l[6]
            for z in i['probes']:
                yield 'Info',z['id']+'   '+z['question']
                if not cards and 'prepared' in z:yield 'Normal',z['prepared']['answer']
    missing=[i['id'] for i in d['items'] if visible(i) and i['status']=='pending']
    if missing:yield 'Note',w[3]+'    '+', '.join(missing)

def markdown(d):
    return '\n\n'.join({'Heading1':'## ','Title':'# ','Label':'### '}.get(tag,'')+s for tag,s in content(d))+'\n'

def word(blocks):
    # Native Word paragraphs; no HTML import, macros, private metadata or networked resources.
    ns='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
    ct='application/vnd.openxmlformats-officedocument.wordprocessingml.'
    def link(typ,target):
        return '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="'+rel+typ+'" Target="'+target+'"/></Relationships>'
    tags={'Normal':(24,0,145,'192C30',False),'Title':(36,70,180,'102C31',True),
          'Heading1':(30,250,120,'133E41',True),'Tag':(19,0,50,'176358',True),
          'Label':(22,90,60,'146559',True),'Lead':(26,25,120,'133E41',True),
          'Info':(22,0,80,'284347',False),'Note':(21,50,115,'42585C',False),
          'Cue':(23,0,65,'192C30',False)}
    styles=[]
    for key,(sz,before,after,ink,bold) in tags.items():
        name='heading 1' if key=='Heading1' else key
        base='' if key=='Normal' else '<w:basedOn w:val="Normal"/>'
        keep='<w:keepNext/>' if key in ('Heading1','Title','Label','Tag') else ''
        outline='<w:outlineLvl w:val="0"/>' if key=='Heading1' else ''
        font='Times New Roman' if key in ('Normal','Lead','Title') else 'Arial'
        styles.append(f'<w:style w:type="paragraph" w:styleId="{key}"><w:name w:val="{name}"/>{base}<w:qFormat/><w:pPr>{keep}<w:widowControl/><w:spacing w:before="{before}" w:after="{after}" w:line="276" w:lineRule="auto"/>{outline}</w:pPr><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="Heiti SC"/>'+('<w:b/>' if bold else '')+f'<w:color w:val="{ink}"/><w:sz w:val="{sz}"/></w:rPr></w:style>')
    para=[];seen=False
    blocks=list(blocks)
    study=blocks[0][1].endswith('FULL ANSWERS')
    for index,(tag,s) in enumerate(blocks):
        separate=study and seen and tag=='Heading1' and sum(len(t) for k,t in blocks[index:index+7])>500
        if tag=='Heading1':seen=True
        page='<w:pageBreakBefore/>' if separate else '' 
        val='</w:t><w:br/><w:t xml:space="preserve">'.join(escape(x) for x in s.split('\n'))
        para.append(f'<w:p><w:pPr><w:pStyle w:val="{tag}"/>{page}</w:pPr><w:r><w:t xml:space="preserve">{val}</w:t></w:r></w:p>')
    section='<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1220" w:bottom="1220" w:left="1440" w:right="1440" w:header="600" w:footer="600" w:gutter="0"/></w:sectPr>'
    parts={'[Content_Types].xml':f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="{ct}document.main+xml"/><Override PartName="/word/styles.xml" ContentType="{ct}styles+xml"/></Types>',
           '_rels/.rels':link('officeDocument','word/document.xml'),'word/_rels/document.xml.rels':link('styles','styles.xml'),
           'word/styles.xml':f'<w:styles xmlns:w="{ns}">' + ''.join(styles)+'</w:styles>',
           'word/document.xml':f'<w:document xmlns:w="{ns}"><w:body>'+''.join(para)+section+'</w:body></w:document>'}
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        for path,xml in parts.items():
            ET.fromstring(xml)
            z.writestr(path,xml.encode('utf-8'))
    return buf.getvalue()

def report_pdf(blocks):
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.colors import HexColor
    from reportlab.platypus import SimpleDocTemplate,Paragraph,KeepTogether
    import reportlab
    fonts=['/System/Library/Fonts/STHeiti Light.ttc','/System/Library/Fonts/Supplemental/Arial Unicode.ttf',
           'C:/Windows/Fonts/msyh.ttc','C:/Windows/Fonts/simhei.ttf','/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
           '/usr/share/fonts/truetype/arphic/uming.ttc','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
           '/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf',str(Path(reportlab.__file__).parent/'fonts/Vera.ttf')]
    chars={ord(c) for _,s in blocks for c in s if not c.isspace()}
    face=None
    for f in fonts:
        if not Path(f).is_file():continue
        try:
            candidate=TTFont('CueBody',f)
            if chars.issubset(candidate.face.charWidths):
                pdfmetrics.registerFont(candidate);face='CueBody';break
        except Exception:continue
    require(face is not None,'No local font covers the card text')
    buffer=io.BytesIO()
    document=SimpleDocTemplate(buffer,pagesize=(612,792),leftMargin=42,rightMargin=42,topMargin=36,bottomMargin=46,title='Interview Coach',author='Interview Coach')
    settings={'Tag':(9,0,3,'#17675C'),'Title':(17,0,10,'#172F38'),'Heading1':(14,22,5,'#0D514C'),
              'Info':(11,0,7,'#465B5C'),'Label':(10,2,1,'#166357'),'Lead':(13,0,8,'#0B493F'),
              'Normal':(12,0,6,'#152B33'),'Cue':(11,0,4,'#233639'),'Note':(10,3,6,'#475D61')}
    def footer(c,doc):
        c.setFont('Helvetica',9);c.setFillColor(HexColor('#3B6463'))
        c.drawString(48,25,'INTERVIEW COACH     /     CUE CARDS')
        c.drawRightString(564,25,str(doc.page))
    flow=[];card=[]
    for kind,value in blocks:
        if kind=='Heading1' and card:
            flow.append(KeepTogether(card));card=[]
        size,before,after,color=settings[kind]
        style=ParagraphStyle(kind,fontName=face,fontSize=size,leading=size*1.36,spaceBefore=before,spaceAfter=after,
            leftIndent=12 if kind=='Cue' else 0,textColor=HexColor(color),keepWithNext=kind in ('Heading1','Label','Title','Tag'),
            wordWrap='CJK' if re.search('[一-鿿]',value) and not re.search('[a-zA-Z]{4,}',value) else None)
        line=Paragraph(escape(value).replace('\n','<br/>'),style)
        if kind in ('Tag','Title'):flow.append(line)
        else:card.append(line)
    if card:flow.append(KeepTogether(card))
    document.build(flow,onFirstPage=footer,onLaterPages=footer)
    return buffer.getvalue()

def pdf(d):
    blocks=list(content(d,True))
    try:
        data=report_pdf(blocks)
    except Exception:
        exe=shutil.which('soffice') or shutil.which('libreoffice')
        require(exe,'No usable PDF renderer or font')
        with tempfile.TemporaryDirectory() as tmp:
            t=Path(tmp).resolve()
            src=t/'cards.docx';src.write_bytes(word(blocks))
            subprocess.run([exe,'-env:UserInstallation='+(t/'profile').as_uri(),'--headless','--convert-to','pdf','--outdir',str(t),str(src)],cwd=t,timeout=50,capture_output=True,check=True)
            data=(t/'cards.pdf').read_bytes()
    require(data.startswith(b'%PDF-') and b'%%EOF' in data[-1024:],'Bad PDF')
    return data

def deliver(d,out,only='answers,sheet,progress',ids=None,no_hints=False):
    check(d)
    require(d['policy']!='prohibited','No AI preparation permitted')
    modes={x.strip() for x in only.split(',')}
    require(modes and modes <= {'answers','sheet','html','pdf','progress'},'Unknown document')
    if 'sheet' in modes:modes=(modes-{'sheet'})|{'html','pdf'}
    blocked=protected_ids(d['items'])
    all_ids={x['id'] for i in d['items'] for x in [i]+i.get('probes',[])}
    if ids is not None:
        require(ids and ids<=all_ids,'Unknown question ID')
    if no_hints or d.get('no_hints'):
        modes &= {'progress'}
    selected=[]
    for i in d['items']:
        if not visible(i) or i['id'] in blocked:continue
        if ids is None or i['id'] in ids:
            selected.append(i)
        else:
            children=[p for p in i.get('probes',[]) if p['id'] in ids and p.get('prepared')]
            if children:selected.append(dict(i,status='open',probes=children))
    study=dict(d,items=selected)
    allowed=d['policy']=='normal'
    ready=[i['id'] for i in study['items'] if i['status'] in ('ready','own')] if allowed else []
    pending=[i['id'] for i in study['items'] if i['status']=='pending'] if allowed else []
    notes=[];made=[]
    if blocked:notes.append('Protected or linked branches omitted from study files: '+', '.join(sorted(blocked)))
    if no_hints or d.get('no_hints'):notes.append('Neutral progress only. Reload withheld sources before drafting.')
    children=[z['id'] for i in study['items'] for z in i.get('probes',[]) if z.get('prepared')] if allowed else []
    if not ready and children:
        modes-={'html','pdf'}
        notes.append('No main answer yet; prepared follow-ups only')
    elif not ready and modes-{'progress'}:
        notes.append('No eligible prepared answers or outlines' if allowed else 'Policy permits neutral progress only')
        modes &= {'progress'}
    if modes:out.mkdir(mode=0o700,parents=False,exist_ok=False)
    def emit(name,raw):
        data=raw if isinstance(raw,bytes) else raw.encode('utf-8')
        require(data,'No content')
        to=out/name
        with to.open('xb') as fp:fp.write(data)
        require(to.read_bytes()==data,'Write verification failed')
        made.append(name)
    def attempt(key,ext,fn):
        try:emit(BASE[key]+ext,fn());return True
        except Exception as error:
            notes.append(ext+' unavailable ('+type(error).__name__+')')
            return False
    if 'progress' in modes:attempt('progress','.md',lambda:portable(d,no_hints))
    if 'answers' in modes:
        if not attempt('answers','.docx',lambda:word(content(study))):
            attempt('answers','.md',lambda:markdown(study))
    if 'html' in modes:attempt('sheet','.html',lambda:sheet(study))
    if 'pdf' in modes:
        if not attempt('sheet','.pdf',lambda:pdf(study)) and 'html' not in modes:
            attempt('sheet','.html',lambda:sheet(study))
    return {'delivered':made,'child_answers':children if 'answers' in modes else [],'study_ids':ready if modes-{'progress'} else [],'pending':pending,
            **progress_counts(d['items']),'warnings':notes}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('snapshot',type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--only',default='answers,sheet,progress')
    p.add_argument('--ids')
    p.add_argument('--no-hints',action='store_true',help='Only export neutral progress')
    a=p.parse_args()
    try:
        d=json.loads(a.snapshot.read_text(encoding='utf-8-sig'),object_pairs_hook=unique)
        ids={k.strip() for k in a.ids.split(',')} if a.ids is not None else None
        report=deliver(d,a.out,a.only,ids,a.no_hints)
        print(json.dumps(report,ensure_ascii=False))
        return 0 if report['delivered'] else 1
    except (OSError,ValueError) as exc:
        print('Export failed: '+str(exc),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
