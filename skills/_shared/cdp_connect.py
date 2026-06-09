"""
Chrome CDP 连接工具
提供：connect_cdp(), waitFor(), mouseClick(), navigate()
所有 rmtpt_*.py 脚本均依赖此模块
"""

import json, asyncio, websockets, urllib.request, http.client

async def connect_cdp(port, filter_url=None):
    """
    连接 Chrome CDP，返回工具函数集合
    
    参数:
        port: Chrome 远程调试端口
        filter_url: 可选，按 URL 过滤找已有标签页
    
    返回:
        {ws, js, cdp, waitFor, navigate, mouseClick, close, ensure_alive}
    """
    
    async def _get_tab():
        """获取或创建标签页"""
        if filter_url:
            resp = urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list")
            tabs = json.loads(resp.read())
            for t in tabs:
                if filter_url in t.get('url', ''):
                    return t["webSocketDebuggerUrl"]
        
        # 新建标签页
        conn = http.client.HTTPConnection("127.0.0.1", port)
        conn.request("PUT", "/json/new?about:blank")
        data = json.loads(conn.getresponse().read())
        return data["webSocketDebuggerUrl"]
    
    ws_url = await _get_tab()
    ws = await websockets.connect(ws_url, max_size=10*1024*1024)
    msg_counter = [0]
    
    async def js(expression):
        """执行 JS 表达式，返回结果"""
        msg_counter[0] += 1
        msg_id = msg_counter[0]
        await ws.send(json.dumps({
            "id": msg_id,
            "method": "Runtime.evaluate",
            "params": {
                "expression": expression,
                "returnByValue": True,
                "awaitPromise": True
            }
        }))
        while True:
            r = json.loads(await ws.recv())
            if r.get("id") == msg_id:
                return r.get("result", {}).get("result", {}).get("value")
    
    async def cdp(method, params=None):
        """发送 CDP 协议命令"""
        msg_counter[0] += 1
        msg = {"id": msg_counter[0], "method": method}
        if params:
            msg["params"] = params
        await ws.send(json.dumps(msg))
        while True:
            r = json.loads(await ws.recv())
            if r.get("id") == msg_counter[0]:
                return r
    
    async def waitFor(condition_js, timeout=20, description=""):
        """
        等待一个 JS 条件返回 truthy
        
        参数:
            condition_js: 返回真值的 JS 表达式
            timeout: 超时秒数
            description: 描述，用于报错信息
        
        返回:
            条件表达式的返回值
        
        超时: 抛出 TimeoutError
        """
        for i in range(timeout):
            val = await js(condition_js)
            if val:
                return val
            await asyncio.sleep(1)
        desc = f" [{description}]" if description else ""
        raise TimeoutError(f"等待超时({timeout}s): {condition_js}{desc}")
    
    async def navigate(url):
        """导航到 URL，等待加载完成"""
        await cdp("Page.navigate", {"url": url})
        await waitFor("document.readyState === 'complete'",
                      description=f"导航到 {url[:60]}...")
    
    async def mouseClick(selector, timeout_sec=15):
        """
        等待元素出现，然后用 CDP 鼠标事件精确点击
        
        参数:
            selector: CSS 选择器
            timeout_sec: 等待元素的超时秒数
        """
        await waitFor(f"!!document.querySelector('{selector}')",
                      timeout=timeout_sec,
                      description=f"等待元素: {selector}")
        
        pos = await js(f"""
            (function(){{
                var el = document.querySelector('{selector}');
                if(!el) return null;
                if(el.offsetParent === null) return null;  // 不可见
                var r = el.getBoundingClientRect();
                return JSON.stringify({{
                    x: r.left + r.width/2,
                    y: r.top + r.height/2,
                    w: r.width,
                    h: r.height
                }});
            }})()
        """)
        if not pos:
            raise RuntimeError(f"元素不可见或不存在: {selector}")
        
        p = json.loads(pos)
        await cdp("Input.dispatchMouseEvent", {
            "type": "mousePressed",
            "x": p['x'], "y": p['y'],
            "button": "left",
            "clickCount": 1
        })
        await cdp("Input.dispatchMouseEvent", {
            "type": "mouseReleased",
            "x": p['x'], "y": p['y'],
            "button": "left",
            "clickCount": 1
        })
    
    async def ensure_alive():
        """检查 Chrome 是否还活着"""
        try:
            await cdp("Browser.getVersion")
            return True
        except Exception:
            return False
    
    async def close():
        """关闭标签页"""
        try:
            await cdp("Page.close")
        except Exception:
            pass
        try:
            await ws.close()
        except Exception:
            pass
    
    return {
        "ws": ws,
        "js": js,
        "cdp": cdp,
        "waitFor": waitFor,
        "navigate": navigate,
        "mouseClick": mouseClick,
        "ensure_alive": ensure_alive,
        "close": close
    }
