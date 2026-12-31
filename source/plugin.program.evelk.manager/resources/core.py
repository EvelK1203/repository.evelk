"""Archive catalogue and verified ZIP installation helpers. No Kodi dependencies."""
import ast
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
SITE_STATES = {"working":"Working", "partial":"Partially working", "optimization":"Needs optimization", "broken":"Broken", "offline":"Site offline", "discontinued":"Discontinued", "untested":"Untested"}
BLOCKED_STATES = {"broken","offline","discontinued"}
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

def site_status(item):
    value=item.get("site_status",{})
    if not isinstance(value,dict):raise ValueError("Invalid site status")
    state=value.get("state","untested")
    if state=="partial" and value.get("category")=="optimization":state="optimization"
    reason=value.get("reason","")
    checked=value.get("checked","")
    if state not in SITE_STATES or not isinstance(reason,str) or not isinstance(checked,str):raise ValueError("Invalid site status")
    return {"state":state,"reason":reason,"checked":checked}

def is_available(item):
    return site_status(item)["state"] not in BLOCKED_STATES

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("Unexpected GitHub API redirect")

class PublicArchive:
    BASE="https://raw.githubusercontent.com/"+REPOSITORY+"/main/"
    def __init__(self):
        self.opener=urllib.request.build_opener(NoRedirect())
    def get(self,path,limit=LIMIT):
        request=urllib.request.Request(self.BASE+path,headers={"User-Agent":"EvelK-Site-Manager/1.1.0"})
        try:
            with self.opener.open(request,timeout=30) as response:
                data=response.read(limit+1)
            if len(data)>limit:raise ValueError("Archive response exceeds size limit")
            return data
        except urllib.error.HTTPError as e:
            if e.code==404:raise ValueError("Public archive or catalog.json unavailable. The maintainer must publish the catalogue and make the archive public.") from None
            raise ValueError(f"Archive HTTP {e.code}") from None
        except urllib.error.URLError:raise ValueError("Archive network connection failed") from None
    def catalogue(self):
        d=json.loads(self.get("catalog.json",5*1024*1024))
        if d.get("format")!="evelk-kodi-catalog-v1" or not isinstance(d.get("items"),list):
            raise ValueError("Invalid archive catalogue")
        result=[];unavailable=[];seen=set()
        blocked=d.get("unavailable",[])
        if not isinstance(blocked,list):raise ValueError("Invalid unavailable catalogue")
        for i in d["items"]+blocked:
            key=(safe_id(i["author"]),safe_id(i["name"]))
            version(i["version"])
            if key in seen:raise ValueError("Duplicate identity in catalogue")
            seen.add(key)
            if not isinstance(i["title"],str) or not re.fullmatch(r"[0-9a-f]{64}",i["sha256"]):raise ValueError("Invalid catalogue package metadata")
            self.check_path(i["path"])
            st=site_status(i)
            if i in blocked and st["state"] not in BLOCKED_STATES:raise ValueError("Inconsistent unavailable catalogue")
            entry=dict(i,site_status=st)
            (result if is_available(entry) else unavailable).append(entry)
        return {"items":result,"unavailable":unavailable,"errors":d.get("errors",[])}
    @staticmethod
    def check_path(path):
        if not isinstance(path,str) or not re.fullmatch(r"sites/[a-z0-9-]+/releases/[a-z0-9.-]+\.zip",path):
            raise ValueError("Invalid package path")
        if any(part in (".","..") for part in path.split("/")):raise ValueError("Invalid package path")
    def package(self,item):
        if not is_available(item):raise ValueError("Site is marked unavailable")
        path=item["path"];self.check_path(path)
        data=self.get(path)
        if hashlib.sha256(data).hexdigest()!=item["sha256"]:raise ValueError("Package checksum mismatch")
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
        if not is_available(i):continue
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
