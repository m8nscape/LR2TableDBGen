import json
import os

class Settings:
    configFile = "config.json"
    proxyHttp = ""
    proxyHttps = ""
    lr2path = ""
    tableList = []
    # url -> {name, symbol, count, time}
    tableMeta = {}

    def load(self):
        if os.path.exists(self.configFile):
            with open(self.configFile) as f:
                try:
                    j = json.load(f)
                except json.JSONDecodeError:
                    j = {}
                self.proxyHttp = str(j.get("proxyHttp", ""))
                self.proxyHttps = str(j.get("proxyHttps", ""))
                self.lr2path = str(j.get("lr2path", ""))
                self.tableList = list(j.get("tableList", []))
                meta = j.get("tableMeta", {})
                self.tableMeta = meta if isinstance(meta, dict) else {}

    def save(self):
        with open(self.configFile, mode='w') as f:
            j = {}
            j["proxyHttp"] = self.proxyHttp
            j["proxyHttps"] = self.proxyHttps
            j["lr2path"] = self.lr2path
            j["tableList"] = self.tableList
            j["tableMeta"] = self.tableMeta
            f.write(json.dumps(j, ensure_ascii=False, indent=2))
