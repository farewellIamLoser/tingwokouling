# 从官方地址取组件，与 payload.zip 里的游戏文件拼成安装包。每个文件都按 manifest.json 核对校验值。
import hashlib, io, json, os, sys, tarfile, urllib.request, zipfile

src, out = sys.argv[1:3]
local = sys.argv[3] if len(sys.argv) > 3 else None
digest = lambda b: hashlib.sha256(b).hexdigest()
manifest = json.load(open(os.path.join(src, 'manifest.json'), encoding='utf-8'))
need = {f['sha256'] for f in manifest['files']} | {f['base'] for f in manifest['files'] if 'base' in f}
pool = {}

def keep(data):
    key = digest(data)
    if key in need:
        pool.setdefault(key, data)

for item in manifest['sources']:
    name = item['url'].rsplit('/', 1)[1]
    if local:
        data = open(os.path.join(local, name), 'rb').read()
    else:
        with urllib.request.urlopen(item['url'], timeout=300) as r:
            data = r.read()
    if digest(data) != item['sha256']:
        sys.exit('校验失败：' + name)
    print('已核对', name, len(data))
    if name.endswith('.zip'):
        z = zipfile.ZipFile(io.BytesIO(data))
        for i in z.infolist():
            if not i.is_dir():
                keep(z.read(i))
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            for m in t:
                if m.isfile():
                    keep(t.extractfile(m).read())
with zipfile.ZipFile(os.path.join(src, 'payload.zip')) as z:
    for i in z.infolist():
        if '.' not in i.filename:
            keep(z.read(i))
    for f in manifest['files']:
        if 'base' in f and f['sha256'] not in pool:
            data = bytearray(pool[f['base']])
            for at in f['patch']:
                part = z.read(f['sha256'] + '.' + str(at))
                data[at:at + len(part)] = part
            if digest(bytes(data)) != f['sha256']:
                sys.exit('补丁结果不符：' + f['path'])
            pool[f['sha256']] = bytes(data)
missing = [f['path'] for f in manifest['files'] if f['sha256'] not in pool]
if missing:
    sys.exit('缺少文件：' + '、'.join(missing[:10]))
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for f in manifest['files']:
        info = zipfile.ZipInfo(f['path'], (2026, 12, 25, 12, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o644 << 16
        z.writestr(info, pool[f['sha256']], compresslevel=9)
data = open(out, 'rb').read()
print('完成', len(manifest['files']), '个文件', len(data), '字节')
print('SHA256', digest(data))
