"""Kodi front-end for the EvelK package manager."""
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlencode

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs
from resources import core

ADDON=xbmcaddon.Addon()
DIALOG=xbmcgui.Dialog()
# Clear old development credentials locally; public distribution never uses them.
if ADDON.getSetting("github_token"):
    ADDON.setSetting("github_token","")
BASE=sys.argv[0]
HANDLE=int(sys.argv[1])
PARAMS={k:v[0] for k,v in parse_qs(sys.argv[2][1:]).items()}
TITLE="EvelK Custom Site Manager v"+ADDON.getAddonInfo("version")
PROFILE=Path(xbmcvfs.translatePath(ADDON.getAddonInfo("profile")))
PROFILE.mkdir(parents=True,exist_ok=True)

def context():
    try: target=xbmcaddon.Addon("plugin.video.cumination")
    except RuntimeError:raise ValueError("Install CuMination first")
    profile=Path(xbmcvfs.translatePath(target.getAddonInfo("profile")))
    fav=target.getSetting("favorites_path") if target.getSetting("custom_favorites")=="true" else ""
    if fav and "://" in fav and not fav.startswith("special://"):raise ValueError("Remote/non-local favorites databases are not supported")
    db=Path(xbmcvfs.translatePath(fav))/"favorites.db" if fav else profile/"favorites.db"
    return target,db,profile/"custom_sites"

def client():
    return core.PublicArchive()

def catalog():
    # Token is never logged or placed in a plugin URL.
    progress=xbmcgui.DialogProgress()
    progress.create(TITLE,"Checking public archive catalogue…")
    try:return client().catalogue()
    finally:progress.close()

def item(label, action, folder=True, **params):
    li=xbmcgui.ListItem(label=label)
    url=BASE+"?"+urlencode(dict(action=action,**params))
    xbmcplugin.addDirectoryItem(HANDLE,url,li,isFolder=folder)

def done(success=True):
    xbmcplugin.endOfDirectory(HANDLE,succeeded=success,cacheToDisc=False)

def main():
    item("Available sites & updates","available")
    item("Install all new sites","bulk",False,kind="New")
    item("Update all installed sites","bulk",False,kind="Update")
    item("Installed sites","installed")
    item("Site status (all sites)","status",scope="all")
    item("Unavailable sites","status",scope="unavailable")
    done()

def get_available():
    target,db,folder=context()
    cat=catalog()
    if cat.get("errors"):
        DIALOG.ok(TITLE,f"{len(cat['errors'])} catalogue entries were skipped. The others remain available.")
    return target,db,folder,core.available(cat["items"],core.installed(db))

def display():
    _,_,_,available=get_available()
    if not available:
        item("No available new sites or updates","noop",False)
    else:
        item("Select multiple packages…","bulk",False,kind="Select")
        for p in available:
            suffix=f"Update {p['installed']} → {p['version']}" if p["status"]=="Update" else f"New {p['version']}"
            item(f"{p['title']}  [COLOR gray]{suffix}[/COLOR]"+status_label(p,available=True),"install",False,author=p["author"],name=p["name"])
    done()

def status_label(p,available=False):
    st=core.site_status(p)
    if available and st["state"]=="working":return ""
    color={"working":"green","partial":"orange","optimization":"orange","broken":"red","offline":"red","discontinued":"gray","untested":"gray"}[st["state"]]
    return f" [COLOR {color}][{core.SITE_STATES[st['state']]}][/COLOR]"

def show_status():
    cat=catalog()
    entries=cat["unavailable"] if PARAMS.get("scope")=="unavailable" else cat["items"]+cat["unavailable"]
    if not entries:item("No unavailable sites","noop",False)
    for p in sorted(entries,key=lambda p:p["title"].casefold()):
        item(f"{p['title']} v{p['version']}"+status_label(p),"status_detail",False,author=p["author"],name=p["name"])
    done()

def status_detail():
    cat=catalog()
    p=next((p for p in cat["items"]+cat["unavailable"] if (p["author"],p["name"])==(PARAMS.get("author"),PARAMS.get("name"))),None)
    if p is None:raise ValueError("Site no longer present in catalogue")
    st=core.site_status(p)
    DIALOG.textviewer(p["title"],f"Status: {core.SITE_STATES[st['state']]}\nLatest archive version: {p['version']}\nLast checked: {st['checked'] or 'Not yet checked'}\n\n{st['reason'] or 'No additional information.'}")
    done(False)

def show_installed():
    _,db,_=context()
    cat=catalog()
    by_id={(p["author"],p["name"]):p for p in cat["items"]+cat["unavailable"]}
    for key,v in sorted(core.installed(db).items(),key=lambda kv:core.clean_title(kv[1]["title"]).casefold()):
        p=by_id.get(key)
        label=f"{core.clean_title(v['title'])} v{v['version']}"+("" if v["enabled"] else " (disabled)")
        if p:item(label+status_label(p),"status_detail",False,author=key[0],name=key[1])
        else:item(label,"noop",False)
    done()

def select_list(db,entries):
    if not entries:return
    if not DIALOG.yesno(TITLE,"Add successfully installed sites to a CuMination custom list?"):return
    names=[name for _,name in core.lists(db)]
    if names:
        choice=DIALOG.select("Choose custom list",["Create a new list…"]+names)
        if choice<0:return
        name=names[choice-1] if choice else DIALOG.input("New list name",defaultt="EvelK")
    else:name=DIALOG.input("New list name",defaultt="EvelK")
    if not name.strip():return
    count=core.add_to_list(db,name,entries)
    skipped=len(entries)-count
    DIALOG.notification(TITLE,f"{count} added to {name}"+(f"; {skipped} entry routes not detected" if skipped else ""))

def install_batch(action):
    target,db,folder,available=get_available()
    if action=="install":
        picked=[p for p in available if p["author"]==PARAMS.get("author") and p["name"]==PARAMS.get("name")]
    else:
        kind=PARAMS.get("kind")
        if kind=="Select":
            selected=DIALOG.multiselect("Select packages",[f"{p['title']} — {p['status']} {p['version']}" + status_label(p,available=True) for p in available])
            if not selected:done(False);return
            picked=[available[i] for i in selected]
        else:picked=[p for p in available if p["status"]==kind]
    if not picked:
        DIALOG.notification(TITLE,"No matching new sites or updates")
        done(False);return
    if not DIALOG.yesno(TITLE,f"Install and enable {len(picked)} selected package(s) from the EvelK archive? Only trusted Python packages should be installed. Close CuMination before updating."):
        done(False);return
    partial=[p for p in picked if core.site_status(p)["state"] in {"partial","optimization"}]
    if partial:
        DIALOG.textviewer("Known issues","\n\n".join(p["title"]+" — "+core.SITE_STATES[core.site_status(p)["state"]]+": "+(core.site_status(p)["reason"] or "No additional information.") for p in partial))
        if not DIALOG.yesno(TITLE,"Continue with sites that have known issues or need optimization?"):
            done(False);return
    if target.getSetting("custom_sites")!="true":
        if not DIALOG.yesno(TITLE,"Custom sites are disabled globally in CuMination. Enable this feature? Previously enabled custom sites may also load."):
            done(False);return
        target.setSetting("custom_sites","true")
    gh=client();progress=xbmcgui.DialogProgress()
    progress.create(TITLE,"Downloading verified packages")
    installed=[];failed=[]
    try:
        for i,p in enumerate(picked):
            if progress.iscanceled():break
            progress.update(int(i*100/len(picked)),p["title"])
            try:
                data=gh.package(p)
                installed.append(core.install(db,folder,p,data))
            except Exception as e:
                failed.append(p["title"]+": "+str(e))
        progress.update(100,"Finished")
    finally:progress.close()
    try:select_list(db,installed)
    except Exception as e:failed.append("Custom list: "+str(e))
    message=f"Installed or updated: {len(installed)}. Failed: {len(failed)}."
    if failed:DIALOG.textviewer(TITLE,message+"\n\n"+"\n".join(failed))
    else:DIALOG.ok(TITLE,message+" Reopen CuMination to load the changes.")
    done(False)
    xbmc.executebuiltin("Container.Refresh")

try:
    action=PARAMS.get("action","main")
    if action=="main":main()
    elif action=="available":display()
    elif action=="installed":show_installed()
    elif action=="status":show_status()
    elif action=="status_detail":status_detail()
    elif action in ("install","bulk"):install_batch(action)
    else:done(False)
except Exception as e:
    DIALOG.ok(TITLE,str(e))
    done(False)
