"""Versioned, authenticated encrypted backups. Recovery never overwrites live data."""
import hashlib,json,os,sqlite3,struct,tempfile,zipfile,shutil,uuid
from contextlib import closing
from pathlib import Path,PurePosixPath
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from . import db

MAGIC=b'VIGILBAK1'
CHUNK=1024*1024

def key(password,salt):
    if len(password)<12:raise ValueError('Use a backup password of at least 12 characters')
    return AESGCM(Scrypt(salt=salt,length=32,n=32768,r=8,p=1).derive(password.encode('utf-8')))

def encrypt(source,target,password):
    salt=os.urandom(16);prefix=os.urandom(4);header=MAGIC+salt+prefix;cipher=key(password,salt)
    with open(source,'rb') as inp,open(target,'xb') as out:
        out.write(header);counter=0
        while True:
            block=inp.read(CHUNK);nonce=prefix+counter.to_bytes(8,'big')
            encrypted=cipher.encrypt(nonce,block,header+counter.to_bytes(8,'big'))
            out.write(struct.pack('>I',len(encrypted)));out.write(encrypted);counter+=1
            if not block:break

def decrypt(source,target,password):
    with open(source,'rb') as inp,open(target,'xb') as out:
        header=inp.read(len(MAGIC)+20)
        if len(header)!=len(MAGIC)+20 or not header.startswith(MAGIC):raise ValueError('Unsupported backup format')
        cipher=key(password,header[len(MAGIC):len(MAGIC)+16]);prefix=header[-4:];counter=0
        while True:
            raw=inp.read(4)
            if len(raw)!=4:raise ValueError('Incomplete encrypted backup')
            size=struct.unpack('>I',raw)[0]
            if not 16<=size<=CHUNK+16:raise ValueError('Invalid encrypted block')
            block=inp.read(size)
            if len(block)!=size:raise ValueError('Incomplete encrypted block')
            decoded=cipher.decrypt(prefix+counter.to_bytes(8,'big'),block,header+counter.to_bytes(8,'big'));counter+=1
            if not decoded:
                if inp.read(1):raise ValueError('Unexpected backup trailer')
                break
            out.write(decoded)

def digest(path):
    with open(path,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def create(password,destination):
    destination=Path(destination)
    if destination.resolve().is_relative_to(db.DATA.resolve()):raise ValueError('Store backups outside the active data directory')
    # Validate before copying a potentially large corpus.
    if len(password)<12:raise ValueError('Use a backup password of at least 12 characters')
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='vigil-backup-') as tmp:
        tmp=Path(tmp);snapshot=tmp/'vigilai.sqlite3'
        with db.connect() as source,closing(sqlite3.connect(snapshot)) as target:source.backup(target)
        manifest={'format':1,'created_at':db.now(),'files':{}}
        archive=tmp/'archive.zip'
        with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as z:
            paths=[('vigilai.sqlite3',snapshot)]
            for path in db.DATA.rglob('*'):
                if path.is_symlink() or not path.is_file():continue
                relative=path.relative_to(db.DATA).as_posix()
                if relative.startswith('vigilai.sqlite3') or path.suffix in ('.lock','.log'):continue
                if path.resolve()==destination.resolve():continue
                paths.append((relative,path))
            for name,path in paths:
                # Hash the archived bytes, including files written during backup.
                h=hashlib.sha256();size=0
                with open(path,'rb') as inp,z.open(name,'w',force_zip64=True) as out:
                    while block:=inp.read(CHUNK):out.write(block);h.update(block);size+=len(block)
                manifest['files'][name]={'sha256':h.hexdigest(),'bytes':size}
            z.writestr('backup-manifest.json',json.dumps(manifest))
        encrypt(archive,destination,password)
    return {'file':destination.name,'bytes':destination.stat().st_size,'files':len(manifest['files']),'created_at':manifest['created_at']}

def restore(source,password,destination):
    destination=Path(destination)
    if destination.exists():raise ValueError('Recovery requires a new, empty destination path')
    with tempfile.TemporaryDirectory(prefix='vigil-recovery-') as tmp:
        tmp=Path(tmp);archive=tmp/'archive.zip';staging=tmp/'data';staging.mkdir()
        decrypt(source,archive,password)
        with zipfile.ZipFile(archive) as z:
            names=z.namelist()
            if len(names)!=len(set(names)) or len(names)>1000000:raise ValueError('Invalid duplicate or excessive archive entries')
            manifest=json.loads(z.read('backup-manifest.json'))
            if manifest.get('format')!=1 or set(names)!=set(manifest['files'])|{'backup-manifest.json'}:raise ValueError('Archive manifest mismatch')
            if sum(i.file_size for i in z.infolist())>100*1024**3:raise ValueError('Recovery exceeds 100 GB limit')
            for name,record in manifest['files'].items():
                parts=PurePosixPath(name)
                if parts.is_absolute() or '..' in parts.parts or '\\' in name or ':' in name:raise ValueError('Unsafe archive path')
                target=(staging/name).resolve()
                if not target.is_relative_to(staging.resolve()):raise ValueError('Unsafe archive path')
                target.parent.mkdir(parents=True,exist_ok=True)
                with z.open(name) as inp,open(target,'xb') as out:shutil.copyfileobj(inp,out,CHUNK)
                if target.stat().st_size!=record['bytes'] or digest(target)!=record['sha256']:raise ValueError('Restored file integrity check failed')
        with closing(sqlite3.connect(staging/'vigilai.sqlite3')) as c:
            c.execute('PRAGMA mmap_size=2147483648')
            if c.execute('PRAGMA quick_check').fetchone()[0]!='ok' or c.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('Recovered database failed integrity checks')
            # Every database-referenced original must exist and match its recorded hash.
            for table in ('documents','files'):
                for relative,sha in c.execute(f'SELECT path,sha256 FROM {table}'):
                    p=(staging/relative).resolve()
                    if not p.is_relative_to(staging.resolve()) or not p.is_file() or digest(p)!=sha:raise ValueError('Recovered original is missing or altered')
        destination.parent.mkdir(parents=True,exist_ok=True)
        # A new random staging destination avoids overwriting a user's records.
        shutil.copytree(staging,destination)
    return {'destination':str(destination),'files':len(manifest['files']),'status':'verified_recovery_copy','active_database_changed':False}
