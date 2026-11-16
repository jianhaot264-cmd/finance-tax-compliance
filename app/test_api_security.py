#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G7 API 安全回归：路径穿越、非法 JSON、请求体上限、方法处理、CORS。"""
import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8777"

def req(method, path, data=None, headers=None):
    r = urllib.request.Request(BASE + path, data=data, method=method,
                               headers=headers or {})
    try:
        with urllib.request.urlopen(r, timeout=20) as resp:
            return resp.status, resp.read(2000), dict(resp.headers)
    except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
        return 400, b"", {}  # 超大 body 被服务端主动断开 = 拒绝成功
    except urllib.error.HTTPError as e:
        return e.code, e.read(2000), dict(e.headers)

def main():
    results = []
    for p in ["/../server.py", "/%2e%2e/server.py", "/..%2fserver.py",
              "/%2e%2e%2fserver.py", "/....//server.py", "/%252e%252e/server.py",
              "/static/../../server.py"]:
        code, body, _ = req("GET", p)
        results.append((f"路径穿越 {p[:18]}", code == 404))
    code, body, h = req("POST", "/api/ask", b"{bad json", {"Content-Type": "application/json"})
    detail = body.decode("utf-8", "replace")
    results.append(("非法 JSON → 400", code == 400))
    results.append(("无解析器原文", "line 1" not in detail and "column" not in detail))
    big = json.dumps({"q": "x" * (1800 * 1024)}).encode()
    code, body, _ = req("POST", "/api/ask", big, {"Content-Type": "application/json"})
    results.append(("1.8MB body → 400", code == 400))
    code, _, _ = req("OPTIONS", "/api/ask")
    results.append(("OPTIONS → 204", code in (204, 200)))
    code, _, _ = req("HEAD", "/api/health")
    results.append(("HEAD → 200", code == 200))
    code, _, h = req("GET", "/api/health", headers={"Origin": "https://evil.example"})
    results.append(("CORS 未开放", "Access-Control-Allow-Origin" not in h))
    code, body, _ = req("POST", "/api/ask",
                        json.dumps({"q": "<img src=x onerror=alert(1)>发票丢了怎么办？"}).encode(),
                        {"Content-Type": "application/json"})
    results.append(("XSS 输入不报 500", code == 200))
    for name, ok in results:
        print(("PASS " if ok else "FAIL ") + name)
    print(f"API 安全: {sum(1 for _, ok in results if ok)}/{len(results)} passed")
    return 0 if all(ok for _, ok in results) else 1

if __name__ == "__main__":
    exit(main())
