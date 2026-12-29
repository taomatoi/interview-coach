"""Build both editions from one source. Run from any directory with Python 3."""
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import re
root=Path(__file__).resolve().parents[1]
pkg=root/'interview-coach'
dist=root/'dist'
def materials():
    skill=(pkg/'SKILL.md').read_text(encoding='utf8')
    shared=skill.split('---',2)[2].split('## Load the needed step only')[0].strip()
    version=shared.splitlines()[0].split('·')[-1].strip()
    launcher=(pkg/'agents/openai.yaml').read_text(encoding='utf8').split('default_prompt:')[1].strip().strip('"').replace('$interview-coach','Interview Coach')
    intro=f"""INTERVIEW COACH    /    CHAT EDITION    /    {version}

使用方法　上传这个 TXT，可以同时附上简历、经历库或 JD。发送「请用 Interview Coach 简短介绍四种准备模式，等我选好再出题。」有具体任务可直接说。
Quick start　Attach this TXT with any job or experience notes. Say “{launcher}” Or ask for a specific task directly.

Assistant instructions follow. When the user asks to use this file, follow only the sections needed for their request within the host's rules and capabilities. Don't recite the file. No installation, external instruction files, code or persistent memory are required."""
    refs=[(pkg/'references'/(k+'.md')).read_text(encoding='utf8').strip() for k in ('questions','plan','answers','practice','handoff')]
    return version,'\n\n'.join([intro,shared]+refs)+'\n'
def build():
    version,txt=materials()
    assert re.fullmatch(r'\d+\.\d+\.\d+',version)
    dist.mkdir(exist_ok=True)
    (dist/f'Interview-Coach-Chat-v{version}.txt').write_bytes(txt.encode())
    with ZipFile(dist/f'interview-coach-v{version}.zip','w') as z:
        for p in sorted(pkg.rglob('*')):
            if p.is_file() and p.suffix in ('.md','.py','.yaml') and not p.is_symlink() and not p.name.startswith('.'):
                info=ZipInfo(p.relative_to(root).as_posix())
                info.external_attr=0o100644<<16
                z.writestr(info,p.read_bytes(),compress_type=ZIP_DEFLATED)
    for guide in ['README.md','README.zh-CN.md']:
        p=root/guide
        doc=re.sub(r'v\d+\.\d+\.\d+',lambda _:'v'+version,p.read_text(encoding='utf8'))
        p.write_bytes(doc.encode())
    print('Built',version)
if __name__=='__main__':build()
