"""Windows DPAPI user-scoped encryption. No plaintext fallback."""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import json, os, tempfile

class Blob(c.Structure):
    _fields_ = [('size', w.DWORD), ('data', c.c_void_p)]

try:
    lib = c.WinDLL('crypt32', use_last_error=True)
    free = c.WinDLL('kernel32').LocalFree
    free.argtypes = [c.c_void_p]
    free.restype = c.c_void_p
except (AttributeError, OSError):
    # Cloud runtimes are Linux-based.  The desktop vault remains DPAPI-backed;
    # cloud deployments use environment/Streamlit secrets instead.
    lib = None
    free = None
P = c.POINTER(Blob)
if lib is not None:
    for fn in (lib.CryptProtectData, lib.CryptUnprotectData):
        fn.argtypes = [P,c.c_void_p,P,c.c_void_p,c.c_void_p,w.DWORD,P]
        fn.restype = w.BOOL
path = Path(os.environ.get('LOCALAPPDATA', str(Path.home() / '.local' / 'share'))) / 'AI Squad' / 'desktop.dpapi'
PROVIDERS = {'Gemini', 'Groq', 'NVIDIA'}

def validate(keys, enabled):
    if not isinstance(keys,dict) or not set(enabled) <= keys.keys() <= PROVIDERS or not all(isinstance(v,str) and v for v in keys.values()):
        raise ValueError('Invalid settings')

def crypt(raw,protect):
    if lib is None:
        raise OSError('Windows DPAPI is unavailable in this runtime')
    buf = c.create_string_buffer(raw)
    source = Blob(len(raw),c.addressof(buf))
    output = Blob()
    fn = lib.CryptProtectData if protect else lib.CryptUnprotectData
    try:
        if not fn(c.byref(source),None,None,None,None,1,c.byref(output)):
            raise c.WinError(c.get_last_error())
        return c.string_at(output.data,output.size)
    finally:
        c.memset(buf,0,len(buf))
        if output.data:
            c.memset(output.data,0,output.size)
            free(output.data)

def _data():
    try:
        encrypted = path.read_bytes()
    except FileNotFoundError:
        return {}
    data = json.loads(crypt(encrypted,False))
    return data

def read():
    data = _data()
    if not data:
        return {},set()
    keys,enabled = data['keys'],set(data['enabled'])
    keys.pop('Mistral',None)
    keys.pop('OmniRoute',None)
    enabled.discard('Mistral')
    enabled.discard('OmniRoute')
    validate(keys,enabled)
    return keys,enabled

def save(keys,enabled):
    validate(keys,enabled)
    data = _data()
    data.update(keys=keys,enabled=sorted(enabled))
    _write(data)

def memory():
    data = _data()
    note,scope = data.get('note',''),data.get('scope','All models')
    if not isinstance(note,str) or len(note)>1200 or scope not in ('Off','Qwen only','All models'):
        raise ValueError('Invalid memory')
    return note,scope

def automatic():
    data = _data()
    return data.get('automatic', 'scope' not in data) is True

def remember(note,scope,automatic=None):
    data = _data()
    if automatic is not None:
        data['automatic']=automatic
    data.update(note=note,scope=scope,keys=data.get('keys',{}),enabled=data.get('enabled',[]))
    _write(data)

def _write(data):
    raw = json.dumps(data).encode()
    encrypted = crypt(raw,True)
    if crypt(encrypted,False)!=raw:
        raise ValueError('Verification failed')
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        f.write(encrypted)
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)

def forget():
    if 'scope' in _data():
        save({},set())
    else:
        path.unlink(missing_ok=True)
