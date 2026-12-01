"""F5 integrity checks."""
import hashlib
import json
from pathlib import Path
import subprocess

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def source_state(repo):
    status=subprocess.check_output(['git','status','--porcelain','--untracked-files=no'],cwd=repo,text=True)
    names=set(subprocess.check_output(['git','diff','--name-only','HEAD'],cwd=repo,text=True).splitlines())
    names.update(str(p.relative_to(repo)) for p in (repo/'m2a/data').glob('*.py'))
    return dict(dirty=bool(status),git_status=status,tracked_diff_sha256=hashlib.sha256(subprocess.check_output(['git','diff','HEAD','--binary'],cwd=repo)).hexdigest(),source_sha256={n:sha(repo/n) for n in sorted(names) if (repo/n).is_file()})

def absolute_manifest(root,parts,count=100):
    rows=[]
    for part in parts:
        paths=sorted((root/'absolute'/part).glob('*.npz'))
        if len(paths)!=count:raise RuntimeError(f'{part}: expected {count} absolute files')
        for p in paths:
            if p.is_symlink() or not p.is_file():raise RuntimeError(f'invalid absolute file: {p}')
            st=p.stat();rows.append(dict(path=str(p.relative_to(root)),size=st.st_size,mtime_ns=st.st_mtime_ns))
    return dict(files=rows,sha256=hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest())

def check_spool(root,manifest):
    expected={Path(r['path']).name:(root/r['path']).resolve() for r in manifest['files']}
    paths=list((root/'spool').glob('*.npz'))
    if len(expected)!=len(manifest['files']) or len(paths)!=len(expected):raise RuntimeError('spool count/collision mismatch')
    for p in paths:
        if not p.exists() or not p.is_symlink() or p.resolve()!=expected.get(p.name):raise RuntimeError(f'broken/unexpected spool symlink: {p}')

def gate_state(root,parts,count=100):
    marker=root/'gate.json';s=json.loads(marker.read_text());m=absolute_manifest(root,parts,count)
    if s.get('absolute_sha256')!=m['sha256']:raise RuntimeError('absolute data changed after gate')
    check_spool(root,m)
    for part in parts:
        p=root/f'gate_{part}.summary.json';d=json.loads(p.read_text());r=d['parts'][part]
        if not d['passed'] or r['total']!=10 or r['success']<8:raise RuntimeError(f'gate failed: {part}')
        if s['summary_sha256'].get(part)!=sha(p):raise RuntimeError('gate summary changed')
    return dict(marker_sha256=sha(marker),mtime_ns=marker.stat().st_mtime_ns)

def complete(root,policy,config,gate):
    p=root/policy/'policy/m2a_run.json'
    if not p.exists():return False
    d=json.loads(p.read_text());b,c,n=config[policy]
    return (d.get('steps'),d.get('batch'),d.get('chunk'),d.get('completed'),d.get('gate_sha256'))==(n,b,c,True,gate['marker_sha256']) and p.stat().st_mtime_ns>gate['mtime_ns']