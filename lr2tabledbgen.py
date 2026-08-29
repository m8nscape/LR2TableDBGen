import sqlite3
import os
import urllib.request
import re
import json
import hashlib
import shutil
import traceback

# Uncomment and fill your own proxy url if you need 
PROXY = {
    'http': 'http://127.0.0.1:10820',
    'https': 'http://127.0.0.1:10820'
}

# Table list. One entry contains one url
TABLE_LIST = [
    "https://stellabms.xyz/st/table_rec.html",
    
]

# LR2 Path. The script will modify song.db inside this installation
LR2PATH = "E:\\LR2HD_K"

####################################################

def httpRequest(url: str):
    req = urllib.request.Request(url)
    req.method = "GET"
    req.add_header("User-Agent", "Mozilla/5.0")
    if len(PROXY) > 0:
        proxy_handler = urllib.request.ProxyHandler(PROXY)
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
    
def getTable(descUrl: str):
    table = {}
    try:
        # get header.json
        if descUrl[-5:] == ".json":
            headerUrl = descUrl
        else:
            # access web
            print(f"Downloading {descUrl}")
            descHttpResp = httpRequest(descUrl)
            if len(descHttpResp) == 0:
                print(f"{descUrl}: access website error")
                return {}
            reHeader = re.compile('<meta +name="bmstable" +content="(.+?)"')
            headers = reHeader.findall(descHttpResp)
            if len(headers) == 0:
                print(f"{descUrl}: not a bmstable")
                return {}
            headerUrl = normalizeUrl(str(headers[-1]), descUrl)
        print(f"Downloading Header {headerUrl}")
        headerHttpResp = httpRequest(headerUrl)
        if len(headerHttpResp) == 0:
            print(f"{descUrl}: download header error")
            return {}
        # handle header.json
        header = json.loads(headerHttpResp)
        if len(header["data_url"]) == 0:
            print(f"{descUrl}: header does not contain data_url")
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
        print(f"Downloading Data {dataUrl}")
        dataHttpResp = httpRequest(dataUrl)
        if len(dataHttpResp) == 0:
            print(f"{descUrl}: download data error")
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
        print(f"{descUrl}: {table['name']} | {len(table['level'])} dirs, {count} entries")
    except Exception as ex:
        table = {}
        print(f"{descUrl}: download failed")
        traceback.print_exc()

    return table

def walkTable():
    tables = []
    for url in TABLE_LIST:
        table = getTable(url)
        if len(table) > 0:
            tables.append(table)
    return tables

if __name__ == "__main__":
    databasePath = os.path.join(LR2PATH, "LR2files", "Database", "song.db")
    if not os.path.exists(databasePath):
        print(f"{LR2PATH}: song.db not found. Run LR2 and load songs first")
        os.system("pause")
        exit(1)
    print("Downloading tables...")
    tables = walkTable()
    if len(tables) == 0:
        print(f"No valid table downloaded. Exiting")
        os.system("pause")
        exit(1)
    print("Writing database...")
    db = sqlite3.connect(databasePath)
    db.execute("DROP TABLE IF EXISTS lr2tabledbgen_entries")
    db.execute("CREATE TABLE lr2tabledbgen_entries(md5 TEXT, tablehash TEXT)")
    dirRoot = os.path.join(LR2PATH, "LR2files", "CustomFolder", "BMSTABLE")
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
    db.commit()
    db.close()
    print(f"Done.\nAdd {dirRoot} into your LR2 jukebox.")
    os.system("pause")
