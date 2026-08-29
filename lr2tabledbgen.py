import sqlite3
import os
import urllib.request
import re
import json
import hashlib
import shutil
import traceback
import datetime

# Defaults. GUI overrides these via Settings (config.json)
# Leave empty unless you need a proxy
PROXY = {}

# Table list. One entry contains one url
TABLE_LIST = [
    "https://stellabms.xyz/st/table_rec.html",
    
]

# LR2 Path. The script will modify song.db inside this installation
LR2PATH = "E:\\LR2HD_K"

# Local cache dir for downloaded table data
CACHE_DIR = "tablecache"

####################################################

def cachePath(url: str):
    return os.path.join(CACHE_DIR, hashlib.md5(url.encode()).hexdigest() + ".json")

def saveTableCache(table: dict):
    """Persist a downloaded table so single-table updates don't lose others."""
    if len(table) == 0:
        return
    if not os.path.exists(CACHE_DIR):
        os.makedirs(CACHE_DIR)
    with open(cachePath(table["url"]), mode='w', encoding="utf-8") as f:
        json.dump(table, f, ensure_ascii=False)

def loadTableCache(url: str) -> dict:
    try:
        with open(cachePath(url), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def loadAllCache() -> list:
    tables = []
    if not os.path.exists(CACHE_DIR):
        return tables
    for fn in os.listdir(CACHE_DIR):
        if fn.endswith(".json"):
            try:
                with open(os.path.join(CACHE_DIR, fn), encoding="utf-8") as f:
                    t = json.load(f)
                    if len(t) > 0:
                        tables.append(t)
            except Exception:
                pass
    return tables

def countEntries(table: dict) -> int:
    return sum(len(v) for v in table.get("bms", {}).values())

def httpRequest(url: str, proxy: dict = None):
    if proxy is None:
        proxy = PROXY
    req = urllib.request.Request(url)
    req.method = "GET"
    req.add_header("User-Agent", "Mozilla/5.0")
    if len(proxy) > 0:
        proxy_handler = urllib.request.ProxyHandler(proxy)
        opener = urllib.request.build_opener(proxy_handler)
        resp = opener.open(req, timeout=10)
    else:
        resp = urllib.request.urlopen(req, timeout=10)
    # print(resp.status, resp.reason, resp.version)
    # print(resp.msg)
    # print(resp.read().decode())
    if resp.status != 200:
        return ""
    else:
        respbodybytes = resp.read()
        respbody = ""
        try:
            respbody = respbodybytes.decode("utf-8")
        except UnicodeDecodeError:
            respbody = respbodybytes.decode("shift-jis", errors='ignore')
        resp.close()
        if len(respbody) >= 2 and respbody[0] == '\ufeff':
            return respbody[1:]
        return respbody

def normalizeUrl(url: str, descUrl: str):
    if url[0:4] != "http":
        if url.rfind("./") >= 0:
            url = url[url.rfind("./") + 2:] 
        if url == ".":
            url = ""
        url = descUrl[0:descUrl.rfind('/') + 1] + url
    return url
    
def getTable(descUrl: str, proxy: dict = None, onProgress=None):
    table = {}
    try:
        # get header.json
        if descUrl[-5:] == ".json":
            headerUrl = descUrl
        else:
            # access web
            if onProgress: onProgress(f"Downloading {descUrl}")
            descHttpResp = httpRequest(descUrl, proxy)
            if len(descHttpResp) == 0:
                if onProgress: onProgress(f"{descUrl}: access website error")
                return {}
            reHeader = re.compile('<meta +name="bmstable" +content="(.+?)"')
            headers = reHeader.findall(descHttpResp)
            if len(headers) == 0:
                if onProgress: onProgress(f"{descUrl}: not a bmstable")
                return {}
            headerUrl = normalizeUrl(str(headers[-1]), descUrl)
        if onProgress: onProgress(f"Downloading Header {headerUrl}")
        headerHttpResp = httpRequest(headerUrl, proxy)
        if len(headerHttpResp) == 0:
            if onProgress: onProgress(f"{descUrl}: download header error")
            return {}
        # handle header.json
        header = json.loads(headerHttpResp)
        if len(header["data_url"]) == 0:
            if onProgress: onProgress(f"{descUrl}: header does not contain data_url")
            return {}
        hash = hashlib.md5(descUrl.encode()).hexdigest()[0:8]
        table["url"] = descUrl
        table["name"] = header["name"] if "name" in header else hash
        table["hash"] = hash
        table["symbol"] = header["tag"] if "tag" in header else header["symbol"] if "symbol" in header else "LEVEL "
        table["level"] = []
        table["bms"] = {}
        if "level_order" in header:
            for lv in header["level_order"]:
                level = str(lv)
                table["level"].append(level)
                table["bms"][level] = []
        # get data.json
        dataUrl = normalizeUrl(header["data_url"], descUrl)
        if onProgress: onProgress(f"Downloading Data {dataUrl}")
        dataHttpResp = httpRequest(dataUrl, proxy)
        if len(dataHttpResp) == 0:
            if onProgress: onProgress(f"{descUrl}: download data error")
            return {}
        #handle data.json
        data = json.loads(dataHttpResp)
        count = 0
        for bms in data:
            if "md5" not in bms:
                continue
            md5 = bms["md5"]
            if md5 is None:
                continue
            level = str(bms["level"])
            if len(md5)>0 and len(level)>0:
                if level not in table["level"]:
                    table["level"].append(level)
                    table["bms"][level] = []
                table["bms"][level].append(md5)
                count += 1
        if onProgress: onProgress(f"{descUrl}: {table['name']} | {len(table['level'])} dirs, {count} entries")
        # timestamp of when this table was actually updated (download finished)
        table["time"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    except Exception as ex:
        table = {}
        if onProgress: onProgress(f"{descUrl}: download failed")
        traceback.print_exc()

    return table

def walkTable(urls: list = None, proxy: dict = None, onProgress=None):
    if urls is None:
        urls = TABLE_LIST
    tables = []
    for url in urls:
        table = getTable(url, proxy, onProgress)
        if len(table) > 0:
            tables.append(table)
    return tables

def _ensureTablesTable(db):
    """Create lr2tabledbgen_tables (subscribed tables + their metadata) if missing.
    Adds the enabled column to pre-existing tables for backward compat."""
    db.execute("CREATE TABLE IF NOT EXISTS lr2tabledbgen_tables("
               "url TEXT PRIMARY KEY, name TEXT, symbol TEXT, count INTEGER, hash TEXT, time TEXT, enabled INTEGER)")
    cols = [r[1] for r in db.execute("PRAGMA table_info(lr2tabledbgen_tables)")]
    if "enabled" not in cols:
        db.execute("ALTER TABLE lr2tabledbgen_tables ADD COLUMN enabled INTEGER")

def readTableList(databasePath: str) -> list:
    """Read the subscribed table list from song.db (enabled=1, in add order)."""
    if not os.path.exists(databasePath):
        return []
    urls = []
    try:
        db = sqlite3.connect(databasePath)
        _ensureTablesTable(db)
        for (url,) in db.execute(
                "SELECT url FROM lr2tabledbgen_tables WHERE COALESCE(enabled,1)=1 ORDER BY rowid"):
            urls.append(url)
        db.close()
    except Exception:
        pass
    return urls

def addTable(databasePath: str, url: str):
    """Subscribe a table url in song.db, keeping any existing metadata."""
    db = sqlite3.connect(databasePath)
    _ensureTablesTable(db)
    db.execute("INSERT INTO lr2tabledbgen_tables(url, enabled) VALUES(?,1) "
               "ON CONFLICT(url) DO UPDATE SET enabled=1", (url,))
    db.commit()
    db.close()

def removeTable(databasePath: str, url: str):
    """Unsubscribe a table (removes its row entirely)."""
    db = sqlite3.connect(databasePath)
    _ensureTablesTable(db)
    db.execute("DELETE FROM lr2tabledbgen_tables WHERE url=?", (url,))
    db.commit()
    db.close()

def clearTables(databasePath: str):
    """Unsubscribe all tables."""
    db = sqlite3.connect(databasePath)
    _ensureTablesTable(db)
    db.execute("DELETE FROM lr2tabledbgen_tables WHERE COALESCE(enabled,1)=1")
    db.commit()
    db.close()

def migrateLegacyTableList(databasePath: str, legacyUrls: list) -> list:
    """Import a legacy table list (from old config.json) into song.db.
    Returns the subscribed list afterwards."""
    if legacyUrls and os.path.exists(databasePath):
        db = sqlite3.connect(databasePath)
        _ensureTablesTable(db)
        for url in legacyUrls:
            db.execute("INSERT INTO lr2tabledbgen_tables(url, enabled) VALUES(?,1) "
                       "ON CONFLICT(url) DO UPDATE SET enabled=1", (url,))
        db.commit()
        db.close()
    return readTableList(databasePath)
def writeDatabase(tables: list, databasePath: str, dirRoot: str, onProgress=None):
    """Write tables into song.db and generate BMSTABLE folders under dirRoot.
    Table metadata (name/symbol/count/time) is persisted in the
    lr2tabledbgen_tables table inside song.db (subscription + metadata).
    Returns number of tables written, or 0 on failure."""
    if len(tables) == 0:
        return 0
    if onProgress: onProgress("Writing database...")
    db = sqlite3.connect(databasePath)
    db.execute("DROP TABLE IF EXISTS lr2tabledbgen_entries")
    db.execute("CREATE TABLE lr2tabledbgen_entries(md5 TEXT, tablehash TEXT)")
    _ensureTablesTable(db)
    if os.path.exists(dirRoot):
        shutil.rmtree(dirRoot)
    os.makedirs(dirRoot)
    index = 0
    for table in tables:
        index += 1
        url = table["url"]
        name = table["name"]
        hash = table["hash"]
        symbol = table["symbol"]
        dirname = "%02d_%s" % (index, hash)
        os.makedirs(os.path.join(dirRoot, dirname))
        with open(os.path.join(dirRoot, dirname, "folderinfo.txt"), mode='w', encoding="shift-jis", errors='ignore') as folderinfo:
            lines = []
            lines.append(f"#CUSTOMFOLDER \n")
            lines.append(f"#CATEGORY \n")
            lines.append(f"#TITLE {name}\n")
            lines.append(f"#INFORMATION_A {url}\n")
            lines.append(f"#INFORMATION_B \n")
            folderinfo.writelines(lines)
        lr2folderCount = 0
        for level in table["level"]:
            subhash = hashlib.md5(f"{hash}{level}".encode()).hexdigest()[0:8]
            with open(os.path.join(dirRoot, dirname, "%04d.lr2folder" % lr2folderCount), mode='w', encoding="shift-jis", errors='ignore') as lr2folder:
                lines = []
                lines.append(f"#COMMAND song.hash in (SELECT md5 FROM lr2tabledbgen_entries WHERE tablehash='{subhash}')\n")
                lines.append(f"#MAXTRACKS 0\n")
                lines.append(f"#CATEGORY {name}\n")
                lines.append(f"#TITLE {symbol}{level}\n")
                lines.append(f"#INFORMATION_A \n")
                lines.append(f"#INFORMATION_B \n")
                lr2folder.writelines(lines)
            lr2folderCount += 1
            entriesData = []
            for md5 in table["bms"][level]:
                entriesData.append((md5, subhash))
            db.executemany("INSERT INTO lr2tabledbgen_entries(md5,tablehash) VALUES (?,?)", entriesData)
            db.commit()
        # upsert table metadata, preserving the enabled (subscription) flag.
        # time is the table's own update timestamp (set at download finish),
        # falling back to now for tables without one.
        update_time = table.get("time") or datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        db.execute("INSERT INTO lr2tabledbgen_tables(url,name,symbol,count,hash,time,enabled) "
                   "VALUES (?,?,?,?,?,?,1) "
                   "ON CONFLICT(url) DO UPDATE SET name=excluded.name, symbol=excluded.symbol, "
                   "count=excluded.count, hash=excluded.hash, time=excluded.time",
                   (url, name, symbol, countEntries(table), hash, update_time))
    db.commit()
    db.close()
    if onProgress: onProgress(f"Done. Added {index} table(s).")
    return index

def readTableMeta(databasePath: str) -> dict:
    """Read table metadata from song.db. Returns {url: {name, symbol, count, hash, time}}."""
    meta = {}
    if not os.path.exists(databasePath):
        return meta
    try:
        db = sqlite3.connect(databasePath)
        _ensureTablesTable(db)
        for url, name, symbol, count, hash, time in db.execute(
                "SELECT url,name,symbol,count,hash,time FROM lr2tabledbgen_tables"):
            meta[url] = {"name": name, "symbol": symbol, "count": count, "hash": hash, "time": time}
        db.close()
    except Exception:
        pass
    return meta

if __name__ == "__main__":
    from settings import Settings
    s = Settings()
    s.load()

    proxy = {}
    if len(s.proxyHttp) > 0 or len(s.proxyHttps) > 0:
        proxy['http'] = s.proxyHttp
        proxy['https'] = s.proxyHttps
    lr2path = s.lr2path if len(s.lr2path) > 0 else LR2PATH

    databasePath = os.path.join(lr2path, "LR2files", "Database", "song.db")
    if not os.path.exists(databasePath):
        print(f"{lr2path}: song.db not found. Run LR2 and load songs first")
        os.system("pause")
        exit(1)
    # subscribed table list lives in song.db; migrate legacy config once, then fall back to defaults
    urls = readTableList(databasePath)
    if len(urls) == 0:
        urls = migrateLegacyTableList(databasePath, s.tableList)
    if len(urls) == 0:
        urls = TABLE_LIST
    print("Downloading tables...")
    tables = walkTable(urls, proxy, onProgress=print)
    if len(tables) == 0:
        print(f"No valid table downloaded. Exiting")
        os.system("pause")
        exit(1)
    dirRoot = os.path.join(lr2path, "LR2files", "CustomFolder", "BMSTABLE")
    writeDatabase(tables, databasePath, dirRoot, onProgress=print)
    # register the BMSTABLE folder in LR2's jukebox automatically
    import lr2folder
    lr2folder.writeFolderRecords(databasePath, dirRoot, lr2path, onProgress=print)
    configXml = os.path.join(lr2path, "LR2files", "Config", "config.xml")
    rel = os.path.relpath(dirRoot, lr2path).replace("/", "\\") + "\\"
    if lr2folder.updateJukeboxXml(configXml, rel):
        print(f"Added {rel} to jukebox config ({configXml})")
    print(f"\nAll done. No manual jukebox step needed.")
    os.system("pause")
