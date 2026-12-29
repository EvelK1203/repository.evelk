"""Rebuild repository feed and versioned add-on ZIPs from source."""
import hashlib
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
    with zipfile.ZipFile(out/f"{ID}-{version}.zip","w",zipfile.ZIP_DEFLATED) as z:
        for p in sorted(folder.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix!=".pyc":
                z.write(p,ID+"/"+p.relative_to(folder).as_posix())
ET.indent(index)
data=ET.tostring(index,encoding="utf-8",xml_declaration=True)
(feed/"addons.xml").write_bytes(data)
(feed/"addons.xml.md5").write_text(hashlib.md5(data).hexdigest()+"\n",encoding="ascii")
