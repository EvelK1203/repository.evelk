"""Rebuild repository feed and versioned add-on ZIPs from source."""
import hashlib
from html import escape
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET
import zipfile
ROOT=Path(__file__).resolve().parent
feed=ROOT/"zips";feed.mkdir(exist_ok=True)
index=ET.Element("addons")
for folder in sorted((ROOT/"source").iterdir()):
    if not folder.is_dir():continue
    addon=ET.parse(folder/"addon.xml").getroot()
    ID=addon.attrib["id"];version=addon.attrib["version"];index.append(addon)
    out=feed/ID;out.mkdir(exist_ok=True)
    # Kodi may fetch the repository listing artwork outside the ZIP.
    for asset in addon.findall("./extension/assets/icon"):
        if asset.text and (folder/asset.text).is_file():
            dest=out/asset.text;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(folder/asset.text,dest)
    with zipfile.ZipFile(out/f"{ID}-{version}.zip","w",zipfile.ZIP_DEFLATED) as z:
        for p in sorted(folder.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix!=".pyc":
                z.write(p,ID+"/"+p.relative_to(folder).as_posix())
ET.indent(index)
data=ET.tostring(index,encoding="utf-8",xml_declaration=True)
(feed/"addons.xml").write_bytes(data)
(feed/"addons.xml.md5").write_text(hashlib.md5(data).hexdigest()+"\n",encoding="ascii")

# GitHub Pages source: Kodi's HTTP file browser needs an ordinary direct ZIP link.
repo=ET.parse(ROOT/"source/repository.evelk/addon.xml").getroot()
filename=f"{repo.attrib['id']}-{repo.attrib['version']}.zip"
shutil.copyfile(feed/repo.attrib["id"]/filename, ROOT/filename)
(ROOT/".nojekyll").touch()
(ROOT/"index.html").write_text(
    '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1">'
    '<title>EvelK Repository</title></head><body>\n'
    '<h1>EvelK Repository</h1>\n'
    '<a href="'+escape(filename,quote=True)+'">'+escape(filename)+'</a>\n'
    '<p>In Kodi, add this page as a File Manager source, then install the repository ZIP. '
    'Open Install from repository and choose EvelK Repository.</p>\n'
    '</body></html>\n',encoding="utf-8")
