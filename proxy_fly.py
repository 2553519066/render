# Fly.io 代理服务器
# 部署: flyctl deploy / 或用 GitHub 仓库
# 免费额度: 3个共享VM, 3GB内存

import json
import re
from http.server import HTTPServer, BaseHTTPRequestHandler
import urllib.request
import urllib.parse

BASE = "https://www.ttbz.org.cn"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"


class ProxyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"ok")
            return

        if parsed.path == "/proxy":
            qs = urllib.parse.parse_qs(parsed.query)
            target_id = qs.get("id", [None])[0]
            if not target_id:
                self.send_json({"error": "missing id"}, 400)
                return

            # Step 1: 访问首页拿cookie
            try:
                home_req = urllib.request.Request(BASE + "/", headers={"User-Agent": UA})
                home_resp = urllib.request.urlopen(home_req, timeout=15)
                cookie = home_resp.headers.get("Set-Cookie", "")
                cookie_match = re.search(r"([^=]+=[^;]+)", cookie)
                cookie_str = cookie_match.group(1) if cookie_match else ""
            except Exception as e:
                self.send_json({"error": f"home failed: {e}"}, 502)
                return

            # Step 2: 调API
            try:
                api_url = BASE + "/cms-proxy/ms/portal/standardInfo/getPortalStandardById"
                form_data = urllib.parse.urlencode({"standardUniqueId": target_id}).encode()
                api_req = urllib.request.Request(api_url, data=form_data, method="POST")
                api_req.add_header("Content-Type", "application/x-www-form-urlencoded")
                api_req.add_header("User-Agent", UA)
                api_req.add_header("Accept", "application/json, text/plain, */*")
                api_req.add_header("Accept-Language", "zh-CN,zh;q=0.9,en;q=0.8")
                api_req.add_header("Origin", BASE)
                api_req.add_header("Referer", BASE + "/standard.html")
                if cookie_str:
                    api_req.add_header("Cookie", cookie_str)

                api_resp = urllib.request.urlopen(api_req, timeout=30)
                body = api_resp.read().decode("utf-8")
                data = json.loads(body)

                if data.get("result") and data.get("data"):
                    detail = data["data"]
                    drafters = [i.get("personName", "") for i in (detail.get("drafterList") or []) if i.get("personName")]
                    result = {
                        "result": True,
                        "data": {
                            "standardNo": detail.get("standardNo", ""),
                            "standardTitleCn": detail.get("standardTitleCn", ""),
                            "drafterList": drafters,
                            "organName": detail.get("organName", ""),
                        },
                    }
                    self.send_json(result)
                else:
                    self.send_json(data)
            except Exception as e:
                self.send_json({"error": str(e)}, 502)
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"Endpoints: /health /proxy?id=<id>")

    def send_json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json;charset=UTF-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", 8080), ProxyHandler)
    print("Proxy running on port 8080")
    server.serve_forever()
