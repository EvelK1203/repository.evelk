"""Archive catalogue and verified ZIP installation helpers. No Kodi dependencies."""
import ast
import base64
import concurrent.futures
import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import tempfile
import urllib.request
import urllib.error
import zipfile

REPOSITORY = "EvelK1203/Cumination-Custom-Sites"
LIMIT = 50 * 1024 * 1024
DB_COLUMNS = {
    "custom_sites": {"author","name","title","url","image","about","version","installed_at","enabled","module_file"},
    "custom_lists": {"name"},
    "custom_listitems": {"name","url","mode","image","list_id"},
}

def version(v):
    if not isinstance(v,str) or not re.fullmatch(r"\d+(?:\.\d+){1,5}",v):
        raise ValueError("Unsupported version format")
    nums=tuple(map(int,v.split(".")))
    return nums+(0,)*(6-len(nums))

def safe_id(value):
    if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",value):
        raise ValueError("Unsupported package identity")
    return value

def safe_file(value):
    if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,150}",value) or value in (".","..") or value.endswith("."):
        raise ValueError("Unsafe package filename")
    if value.split(".")[0].lower() in {"con","prn","aux","nul",*(f"com{i}" for i in range(1,10)),*(f"lpt{i}" for i in range(1,10))}:
        raise ValueError("Reserved filename")
    return value

def clean_title(s):
    return re.sub(r"\[/?(?:COLOR|B|I)[^\]]*\]","",s,flags=re.I).strip()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("Unexpected GitHub API redirect")

class GitHub:
    def __init__(self,token):
        if not token or any(x.isspace() for x in token):raise ValueError("Enter a read-only GitHub token in Settings")
        self.token=token
        self.opener=urllib.request.build_opener(NoRedirect())
    def get(self,path):
        req=urllib.request.Request("https://api.github.com/repos/"+REPOSITORY+"/"+path,headers={
            "Authorization":"Bearer "+self.token,
            "Accept":"application/vnd.github+json",
            "X-GitHub-Api-Version":"2022-11-28",
            "User-Agent":"EvelK-Site-Manager/1.0.0"})
        try:
            with self.opener.open(req,timeout=30) as response:
                data=response.read(LIMIT*2+1)
            if len(data)>LIMIT*2:raise ValueError("GitHub response too large")
            return json.loads(data)
        except urllib.error.HTTPError as e:
            if e.code in (401,403,404):raise ValueError(f"GitHub HTTP {e.code}: verify token, repository access or rate limit") from None
            raise ValueError(f"GitHub HTTP {e.code}") from None
        except urllib.error.URLError:
            raise ValueError("GitHub network connection failed") from None
    def tree(self):
        data=self.get("git/trees/main?recursive=1")
        if data.get("truncated"):raise ValueError("Archive tree truncated; catalogue unavailable")
        return data
    def blob(self,sha):
        if not re.fullmatch(r"[0-9a-f]{40}",sha):raise ValueError("Invalid Git blob identifier")
        data=self.get("git/blobs/"+sha)
        if data.get("encoding")!="base64":raise ValueError("Unsupported Git blob encoding")
        raw=base64.b64decode(data["content"])
        if len(raw)>LIMIT:raise ValueError("Archive file too large")
        if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()!=sha:
            raise ValueError("Git blob integrity mismatch")
        return raw

def build_catalog(client,tree):
    """Catalogue is pinned to one Git tree, not mutable per-file branch URLs."""
    paths={e["path"]:e["sha"] for e in tree["tree"] if e.get("type")=="blob"}
    groups=sorted(p[:-len("/metadata.json")] for p in paths if re.fullmatch(r"sites/[^/]+/metadata\.json",p))
    def one(group):
        archived=json.loads(client.blob(paths[group+"/metadata.json"]))
        meta=json.loads(client.blob(paths[group+"/source/meta.json"]))
        if archived.get("managed_by")!="EvelK Archive Utility":raise ValueError("Unmanaged archive")
        author=safe_id(meta["author"]);name=safe_id(meta["name"])
        latest=archived["latest"];version(latest)
        if meta["version"]!=latest:raise ValueError("Archive metadata mismatch")
        release=next(r for r in archived["releases"] if r["version"]==latest)
        file=safe_file(release["file"]); sha=release["sha256"]
        if not re.fullmatch(r"[0-9a-f]{64}",sha):raise ValueError("Missing SHA256")
        return {"author":author,"name":name,"title":clean_title(meta["title"]),"version":latest,
                "sha256":sha,"blob":paths[group+"/releases/"+file],"path":group+"/releases/"+file}
    items=[];errors=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        jobs={pool.submit(one,group):group for group in groups}
        for f in concurrent.futures.as_completed(jobs):
            try:items.append(f.result())
            except Exception as e:errors.append(jobs[f]+": "+str(e))
    counts={}
    for item in items:
        key=(item["author"],item["name"]);counts[key]=counts.get(key,0)+1
    conflicts=[i for i in items if counts[(i["author"],i["name"])]>1]
    if conflicts:errors.extend("Duplicate package identity: "+i["name"] for i in conflicts)
    return {"tree":tree["sha"],"items":sorted([i for i in items if counts[(i["author"],i["name"])]==1],key=lambda x:x["title"].casefold()),"errors":errors}

def get_catalog(client,cache):
    t=client.tree()
    try:
        old=json.loads(cache.read_text(encoding="utf-8"))
        if old.get("tree")==t["sha"] and not old.get("errors"):return old
    except (OSError,ValueError):pass
    data=build_catalog(client,t)
    tmp=cache.with_suffix(".tmp");tmp.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8");os.replace(tmp,cache)
    return data

def connect_db(db):
    if not db.is_file():raise ValueError("Open CuMination once to initialize its database")
    con=sqlite3.connect(str(db),timeout=10)
    try:
        for table,required in DB_COLUMNS.items():
            names={r[1] for r in con.execute("PRAGMA table_info("+table+")")}
            if not required.issubset(names):raise ValueError("Unsupported CuMination database schema: "+table)
        return con
    except Exception:
        con.close();raise

def installed(db):
    con=connect_db(db)
    try:return {(a,n):{"version":str(v),"enabled":bool(e),"title":t} for a,n,v,e,t in con.execute("SELECT author,name,version,enabled,title FROM custom_sites")}
    finally:con.close()

def available(items,existing):
    results=[]
    for i in items:
        entry=existing.get((i["author"],i["name"]))
        if entry is None:results.append(dict(i,status="New",installed=""))
        else:
            try:
                if version(i["version"])>version(entry["version"]):results.append(dict(i,status="Update",installed=entry["version"]))
            except ValueError:pass
    return results

def validate_zip(data,item):
    if len(data)>LIMIT or hashlib.sha256(data).hexdigest()!=item["sha256"]:raise ValueError("ZIP checksum mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        seen=set(); total=0
        for i in z.infolist():
            safe_file(i.filename)
            key=i.filename.casefold()
            if key in seen or i.is_dir() or stat.S_ISLNK(i.external_attr>>16) or i.flag_bits&1:raise ValueError("Unsafe ZIP entry")
            seen.add(key);total+=i.file_size
            if i.file_size>LIMIT or total>LIMIT:raise ValueError("ZIP too large")
        m=json.loads(z.read("meta.json"))
        for k in ("author","name","version"):
            if m[k]!=item[k]:raise ValueError("ZIP identity/version differs from catalogue")
        safe_id(m["author"]);safe_id(m["name"]);version(m["version"])
        if not isinstance(m.get("title"),str) or not isinstance(m.get("url"),str):raise ValueError("Missing manifest metadata")
        mod=safe_file(m["module_name"])
        if not mod.endswith(".py"):raise ValueError("Invalid Python module")
        files={"module":z.read(mod)}
        for key,ext in [("image",(".png",".jpg",".jpeg",".webp",".gif")),("about",(".txt",))]:
            if m.get(key):
                filename=safe_file(m[key])
                if not filename.lower().endswith(ext):raise ValueError("Invalid asset extension")
                files[key]=z.read(filename)
        return m,files

def entry_mode(m,source):
    """Find a declared default registration statically; never import package code."""
    tree=ast.parse(source)
    instances=set()
    for n in ast.walk(tree):
        if isinstance(n,ast.Assign) and isinstance(n.value,ast.Call):
            fn=n.value.func
            if (isinstance(fn,ast.Name) and fn.id=="CustomSite") or (isinstance(fn,ast.Attribute) and fn.attr=="CustomSite"):
                if len(n.value.args)>=2 and all(isinstance(x,ast.Constant) for x in n.value.args[:2]) and [x.value for x in n.value.args[:2]]==[m["author"],m["name"]]:
                    instances.update(t.id for t in n.targets if isinstance(t,ast.Name))
    defaults=[]
    for node in tree.body:
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
            for dec in node.decorator_list:
                if isinstance(dec,ast.Call) and isinstance(dec.func,ast.Attribute) and dec.func.attr=="register" and isinstance(dec.func.value,ast.Name) and dec.func.value.id in instances:
                    flag=any(k.arg=="default_mode" and isinstance(k.value,ast.Constant) and k.value.value is True for k in dec.keywords)
                    if dec.args and isinstance(dec.args[0],ast.Constant) and dec.args[0].value is True:flag=True
                    if flag:defaults.append(node.name)
    if len(defaults)!=1:return None
    return "custom_"+m["name"]+"_by_"+m["author"]+"."+defaults[0]

def atomic_write(path,data):
    fd,tmp=tempfile.mkstemp(prefix=".evelk-",dir=str(path.parent))
    try:
        with os.fdopen(fd,"wb") as f:f.write(data)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def install(db,folder,item,data):
    m,files=validate_zip(data,item)
    mode=entry_mode(m,files["module"])
    folder.mkdir(parents=True,exist_ok=True)
    connection=connect_db(db)
    backups={}
    def setfile(filename,value):
        p=folder/safe_file(filename)
        if p.is_symlink():raise ValueError("Unexpected symbolic link in custom site folder")
        if p not in backups:backups[p]=p.read_bytes() if p.exists() else None
        if value is None:
            if p.exists():p.unlink()
        else:atomic_write(p,value)
    try:
        connection.execute("BEGIN IMMEDIATE")
        old=connection.execute("SELECT version, module_file, image, about, url FROM custom_sites WHERE author=? AND name=?",(m["author"],m["name"])).fetchall()
        if len(old)>1:raise ValueError("Duplicate existing CuMination records")
        if old and version(m["version"])<=version(str(old[0][0])):raise ValueError("Already current or newer")
        if old:
            module=safe_file(old[0][1])
            if not re.fullmatch(r"custom_\d+",module):raise ValueError("Unsupported installed module naming")
        else:
            maximum=connection.execute("SELECT coalesce(max(rowid),0) FROM custom_sites").fetchone()[0]
            used=[int(p.stem.split("_")[-1]) for p in folder.glob("custom_*.py") if re.fullmatch(r"custom_\d+",p.stem)]
            module="custom_"+str(max([maximum]+used)+1)
        stem=m["author"]+"_"+m["name"]
        image=stem+"_img"+Path(m["image"]).suffix if "image" in files else None
        about=stem+"_about" if "about" in files else None
        setfile(module+".py",files["module"])
        if image:setfile(image,files["image"])
        if about:setfile(about+".txt",files["about"])
        if old:
            old_image,old_about=old[0][2:4]
            if old_image and old_image!=image:setfile(old_image,None)
            if old_about and old_about!=about:setfile(old_about+".txt",None)
            connection.execute("UPDATE custom_sites SET title=?,url=?,image=?,about=?,version=?,installed_at=?,enabled=1 WHERE author=? AND name=?",
                               (m["title"],m["url"],image,about,m["version"],datetime.datetime.now().isoformat(),m["author"],m["name"]))
            if mode:
                prefix="custom_"+m["name"]+"_by_"+m["author"]+"."
                connection.execute("UPDATE custom_listitems SET name=?,url=?,mode=?,image=? WHERE substr(mode,1,?)=? AND url=?",
                    (m["title"],m["url"],mode,str(folder/image) if image else "",len(prefix),prefix,old[0][4]))
        else:
            connection.execute("INSERT INTO custom_sites(author,name,title,url,image,about,version,installed_at,enabled,module_file) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (m["author"],m["name"],m["title"],m["url"],image,about,m["version"],datetime.datetime.now().isoformat(),1,module))
        connection.commit()
    except Exception:
        connection.rollback()
        for p,oldbytes in backups.items():
            if oldbytes is None:
                if p.exists():p.unlink()
            else:atomic_write(p,oldbytes)
        raise
    finally:connection.close()
    # Cache can otherwise reuse compiled old code if timestamp and file size match.
    cache=folder/"__pycache__"
    if cache.is_dir():
        for p in cache.glob(module+".*.pyc"):
            try:p.unlink()
            except OSError:pass
    return {"title":m["title"],"url":m["url"],"mode":mode,"image":str(folder/image) if image else ""}

def lists(db):
    connection=connect_db(db)
    try:return connection.execute("SELECT rowid,name FROM custom_lists ORDER BY name COLLATE NOCASE").fetchall()
    finally:connection.close()

def add_to_list(db,name,entries):
    name=name.strip()
    if not name or len(name)>100:raise ValueError("Invalid list name")
    valid=[e for e in entries if e["mode"]]
    if not valid:return 0
    connection=connect_db(db)
    try:
        connection.execute("BEGIN IMMEDIATE")
        existing=connection.execute("SELECT rowid FROM custom_lists WHERE name=? COLLATE NOCASE",(name,)).fetchall()
        if len(existing)>1:raise ValueError("Duplicate list names in CuMination")
        list_id=str(existing[0][0]) if existing else str(connection.execute("INSERT INTO custom_lists(name) VALUES (?)",(name,)).lastrowid)
        for e in valid:
            row=connection.execute("SELECT rowid FROM custom_listitems WHERE cast(list_id AS TEXT)=? AND mode=? AND url=?",(list_id,e["mode"],e["url"])).fetchone()
            if row:connection.execute("UPDATE custom_listitems SET name=?,url=?,image=? WHERE rowid=?",(e["title"],e["url"],e["image"],row[0]))
            else:connection.execute("INSERT INTO custom_listitems(name,url,mode,image,list_id) VALUES (?,?,?,?,?)",(e["title"],e["url"],e["mode"],e["image"],list_id))
        connection.commit();return len(valid)
    finally:connection.close()
