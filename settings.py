import json
import os

class Settings:
    configFile = "config.json"
    proxyHttp = ""
    proxyHttps = ""
    
    def load(self):
        if os.path.exists(self.configFile):
            with open(self.configFile) as f:
                j = json.load(f)
                self.proxyHttp = str(j["proxyHttp"])
                self.proxyHttps = str(j["proxyHttps"])
            
    def save(self):
        with open(self.configFile, mode='w') as f:
            j = {}
            j["proxyHttp"] = self.proxyHttp
            j["proxyHttps"] = self.proxyHttps
            f.write(json.dumps(j))
