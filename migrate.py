import hashlib, json, os, pathlib, re, subprocess, tempfile
repo = 'illusion0715/EPhone-Downloads'
tag = 'installers'
def run(*args):
    return subprocess.check_output(args, text=True)
def assets():
    pages = json.loads(run('gh','api','--paginate','--slurp',f'repos/{repo}/releases/{release_id}/assets?per_page=100'))
    return {a['name']:a for page in pages for a in page}
rows = json.loads(pathlib.Path('packages.json').read_text())
assert len({r['name'] for r in rows}) == len(rows)
assert os.environ['MODE'] in ('pilot','bulk')
pilot = {'guardian-4.3.0-ephone.105-d730f96c71aa.apk','guardian-4.3.0-ephone.60-bace1155d0a4.apk'}
if os.environ['MODE']=='pilot':
    rows = [r for r in rows if r['name'] in pilot]
    assert len(rows)==2
if subprocess.run(['gh','release','view',tag,'-R',repo],stdout=subprocess.DEVNULL).returncode:
    run('gh','release','create',tag,'-R',repo,'--title','EPhone installers','--notes','Original signed EPhone installation packages.')
release_id = json.loads(run('gh','api',f'repos/{repo}/releases/tags/{tag}'))['id']
known = assets()
for row in rows:
    name, size, digest = row['name'],row['size'],row['sha256']
    assert re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*\.(apk|zip)',name) and '..' not in name
    assert re.fullmatch('[a-f0-9]{64}',digest) and 0 < size < 2**31
    if name not in known:
        with tempfile.TemporaryDirectory() as temp:
            p = pathlib.Path(temp)/name
            run('curl','-fsS','--retry','2','--proto','=https','-o',str(p),'https://www.4iniubi.cyou/downloads/guardian/'+name)
            with p.open('rb') as f:
                assert p.stat().st_size==size and hashlib.file_digest(f,'sha256').hexdigest()==digest
            run('gh','release','upload',tag,str(p),'-R',repo)
        known = assets()
    assert known[name]['size']==size and known[name]['digest']=='sha256:'+digest
    print('Verified',name,flush=True)
