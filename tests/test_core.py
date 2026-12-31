import hashlib, io, json, sqlite3, sys, tempfile, unittest, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"source/plugin.program.evelk.manager"))
from resources import core

def package(v="1.0.0",extra=None,code=None):
    meta={"author":"EvelK","name":"sample","version":v,"title":"Sample","url":"https://example.invalid","module_name":"sample.py","image":"logo.png","about":"about.txt"}
    code=code or "site=CustomSite('EvelK','sample')\n@site.register(default_mode=True)\ndef index(url): pass\n"
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w") as z:
        for k,value in {"meta.json":json.dumps(meta),"sample.py":code,"logo.png":b"img","about.txt":"notes",**(extra or {})}.items():z.writestr(k,value)
    data=b.getvalue()
    return data,{"author":"EvelK","name":"sample","title":"Sample","version":v,"sha256":hashlib.sha256(data).hexdigest()}

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.db=self.root/"favorites.db";self.folder=self.root/"custom_sites"
        con=sqlite3.connect(self.db)
        con.executescript("CREATE TABLE custom_sites(author,name,title,url,image,about,version,installed_at,enabled,module_file); CREATE TABLE custom_lists(name); CREATE TABLE custom_listitems(name,url,mode,image,list_id); CREATE TABLE favorites(name,url,mode,image,duration,quality);")
        con.close()
    def tearDown(self):self.tmp.cleanup()
    def install(self,v="1.0.0",**kwargs):
        data,item=package(v,**kwargs);return core.install(self.db,self.folder,item,data)
    def test_new_site_approved(self):
        e=self.install();self.assertEqual(e["mode"],"custom_sample_by_EvelK.index")
        self.assertTrue(core.installed(self.db)[("EvelK","sample")]["enabled"])
        self.assertTrue((self.folder/"custom_1.py").exists())
    def test_current_hidden_and_no_downgrades(self):
        self.install("1.0.10")
        _,a=package("1.0.9");_,b=package("1.0.10");_,c=package("1.0.11")
        self.assertEqual([i["version"] for i in core.available([a,b,c],core.installed(self.db))],["1.0.11"])
        with self.assertRaises(ValueError):self.install("1.0.9")
    def test_custom_list_deduplication_and_update(self):
        e=self.install();core.add_to_list(self.db,"EvelK",[e]);core.add_to_list(self.db,"evelk",[e])
        con=sqlite3.connect(self.db);con.execute("INSERT INTO favorites VALUES ('saved','url','custom_sample_by_EvelK.play','','','')");con.commit();con.close()
        self.install("1.0.1")
        con=sqlite3.connect(self.db)
        self.assertEqual(con.execute("SELECT count(*) FROM custom_lists").fetchone()[0],1)
        self.assertEqual(con.execute("SELECT count(*) FROM custom_listitems").fetchone()[0],1)
        self.assertEqual(con.execute("SELECT count(*) FROM favorites").fetchone()[0],1)
        self.assertEqual(con.execute("SELECT module_file FROM custom_sites").fetchone()[0],"custom_1")
        con.close()
    def test_bad_hash_and_traversal(self):
        data,item=package();item["sha256"]="0"*64
        with self.assertRaises(ValueError):core.install(self.db,self.folder,item,data)
        data,item=package(extra={"../escape.py":"bad"})
        with self.assertRaises(ValueError):core.install(self.db,self.folder,item,data)
        self.assertEqual(core.installed(self.db),{})
    def test_schema_fail_closed(self):
        db=self.root/"wrong.db";sqlite3.connect(db).close()
        with self.assertRaises(ValueError):core.installed(db)
    def test_rollback_ordinary_failure(self):
        self.install()
        orig=(self.folder/"custom_1.py").read_bytes()
        con=sqlite3.connect(self.db);con.execute("CREATE TRIGGER block_update BEFORE UPDATE ON custom_sites BEGIN SELECT RAISE(ABORT,'test'); END");con.close()
        with self.assertRaises(sqlite3.IntegrityError):self.install("1.0.1",code="x=1")
        self.assertEqual((self.folder/"custom_1.py").read_bytes(),orig)
        self.assertEqual(core.installed(self.db)[("EvelK","sample")]["version"],"1.0.0")
    def test_public_catalog_and_package(self):
        data,item=package("1.0.10")
        item["path"]="sites/sample/releases/sample-1.0.10.zip"
        class Fake(core.PublicArchive):
            def __init__(self):pass
            def get(self,path,limit=core.LIMIT):
                if path=="catalog.json":return json.dumps({"format":"evelk-kodi-catalog-v1","items":[item],"errors":[]}).encode()
                return data
        gh=Fake(); result=gh.catalogue()
        self.assertEqual(result["items"][0]["name"],"sample")
        self.assertEqual(gh.package(item),data)
        with self.assertRaises(ValueError):gh.package(dict(item,sha256="0"*64))
        with self.assertRaises(ValueError):gh.package(dict(item,path="https://example.invalid/x.zip"))
    def test_site_status_filtering_and_legacy(self):
        data,item=package()
        item["path"]="sites/sample/releases/sample-1.0.0.zip"
        blocked=dict(item,site_status={"state":"broken","reason":"Host unavailable","checked":"2026-12-31"})
        class Fake(core.PublicArchive):
            def __init__(self):pass
            def get(self,path,limit=core.LIMIT):
                if path=="catalog.json":return json.dumps({"format":"evelk-kodi-catalog-v1","items":[],"unavailable":[blocked]}).encode()
                return data
        gh=Fake();cat=gh.catalogue()
        self.assertEqual(cat["items"],[])
        self.assertEqual(cat["unavailable"][0]["site_status"]["state"],"broken")
        self.assertEqual(core.available([blocked],{}),[])
        with self.assertRaises(ValueError):gh.package(blocked)
        self.assertEqual(core.site_status(item)["state"],"untested")
        self.assertEqual(len(core.available([dict(item,site_status={"state":"partial"})],{})),1)
    def test_optimization_status_remains_available(self):
        data,item=package()
        item["path"]="sites/sample/releases/sample-1.0.0.zip"
        item["site_status"]={"state":"partial","category":"optimization","reason":"Slow menu","checked":"2026-12-31"}
        class Fake(core.PublicArchive):
            def __init__(self):pass
            def get(self,path,limit=core.LIMIT):
                if path=="catalog.json":return json.dumps({"format":"evelk-kodi-catalog-v1","items":[item],"unavailable":[]}).encode()
                return data
        gh=Fake();cat=gh.catalogue()
        p=cat["items"][0]
        self.assertEqual(core.site_status(p)["state"],"optimization")
        self.assertEqual(core.SITE_STATES[core.site_status(p)["state"]],"Needs optimization")
        self.assertEqual(len(core.available([p],{})),1)
        self.assertEqual(gh.package(p),data)
    def test_invalid_catalog(self):
        _,item=package();item["path"]="sites/sample/releases/sample-1.0.0.zip"
        class Fake(core.PublicArchive):
            def __init__(self):pass
            def get(self,path,limit=core.LIMIT):
                return json.dumps({"format":"evelk-kodi-catalog-v1","items":[item,item]}).encode()
        with self.assertRaises(ValueError):Fake().catalogue()
    def test_unrecognized_route_not_guessed(self):
        e=self.install(code="x=1")
        self.assertIsNone(e["mode"])
        self.assertEqual(core.add_to_list(self.db,"EvelK",[e]),0)
if __name__=="__main__":unittest.main()
