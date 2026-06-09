"""
RMTPT 投稿批量导出

从「我的投稿」列表导出用户选定稿件的标题、正文和投稿人，保存到本地 txt。

用法:
  python rmtpt_export.py
    
流程:
  列出稿件 → 等用户选 → 逐条预览抓取 → 写入 txt
"""
import sys, os, asyncio, re, subprocess, urllib.request, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_connect import connect_cdp

PORT = 9333
CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
RMTPT_URL = "https://rmtpt.sgxy.sgcc.com.cn:20443/"
USERNAME = "gengwenhao"
PASSWORD = "Xjfk2021-++"
OUTPUT_DIR = os.path.expanduser("~/Desktop/OH-WorkSpace/rmtpt_hami_zx/output")


async def ensure_chrome():
    """检查 Chrome 是否在运行，否则启动"""
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/version", timeout=3)
        return True
    except Exception:
        subprocess.Popen([
            CHROME_PATH,
            f"--remote-debugging-port={PORT}",
            "--user-data-dir=/tmp/chrome_debug_profile",
            "--ignore-certificate-errors",
            "--no-first-run",
            "about:blank"
        ])
        await asyncio.sleep(8)
        return True


async def login_if_needed(cdp):
    """登录 RMTPT（如需要）"""
    js = cdp["js"]
    waitFor = cdp["waitFor"]
    navigate = cdp["navigate"]
    
    await navigate(RMTPT_URL)
    
    has_login = await js("!!document.querySelector('input[name=userName]')")
    if has_login:
        await js(f"""
            document.querySelector('input[name=userName]').value='{USERNAME}';
            document.querySelector('input[name=password]').value='{PASSWORD}';
            document.querySelector('.layui-btn').click();
        """)
        await waitFor("document.querySelector('li.m-icli-card-pane')",
                      description="等待首页菜单")
    
    # 进入投稿库
    await js("""document.querySelectorAll('li.m-icli-card-pane').forEach(e=>{
        if(e.textContent.trim()==='投稿库') e.click()
    })""")
    await waitFor("location.href.includes('index-factory')")
    
    # 进入我的投稿
    await js("location.hash='#/manuscript/contributionLibrary/mine/myContributionList'")
    await waitFor("location.href.includes('myContributionList')",
                  description="等待我的投稿列表")
    await asyncio.sleep(3)  # 额外等列表渲染


async def parse_list(cdp):
    """解析我的投稿列表，返回稿件信息列表"""
    js = cdp["js"]
    
    body = await js("document.body ? document.body.innerText : ''")
    lines = body.split('\n')
    
    articles = []
    current = None
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
        
        # 匹配序号开头的新条目标记
        # 格式: 序号 1 操作 预览 查看 投稿 标题 xxx
        seq_match = re.match(r'^(\d+)$', line)
        if seq_match and current is None:
            current = {"seq": seq_match.group(1)}
            continue
        
        if current is not None:
            # 如果遇到标题或投稿人信息
            if '阜康公司' in line or '哈密' in line or '以考促学' in line or '春节' in line:
                current["title"] = line
                current["status"] = "found"
                articles.append(current)
                current = None
                continue
    
    # 如果没有解析到，用备用方法
    if not articles:
        # 用 innerText 全文搜索
        idx = 0
        while True:
            # 找 "序号" + 数字
            m = re.search(r'(\d+)\s*\n\s*预览\s+查看', body[idx:])
            if not m:
                break
            seq = m.group(1)
            start = idx + m.start()
            # 找标题（"阜康"等）
            snippet = body[start:start+500]
            title_m = re.search(r'(阜康[^：]*：?[^\n]{5,80})', snippet)
            title = title_m.group(1) if title_m else "未知标题"
            articles.append({"seq": seq, "title": title})
            idx = start + 10
    
    return articles


async def extract_preview(cdp, index):
    """
    点击第 index 个稿件的预览按钮，抓取弹窗内容
    
    返回: {"title": str, "body": str} 或 None（失败）
    """
    js = cdp["js"]
    waitFor = cdp["waitFor"]
    mouseClick = cdp["mouseClick"]
    
    try:
        # 找到第 index 个可见的预览按钮
        btn_js = f"""
            (function(){{
                var btns = document.querySelectorAll('a.layui-btn-opt');
                var count = 0;
                for(var b of btns){{
                    if(b.textContent.trim()==='预览' && b.offsetParent){{
                        if(count === {index}){{
                            var r = b.getBoundingClientRect();
                            return JSON.stringify({{x: r.left+r.width/2, y: r.top+r.height/2}});
                        }}
                        count++;
                    }}
                }}
                return null;
            }})()
        """
        pos_str = await js(btn_js)
        if not pos_str:
            raise RuntimeError(f"第{index+1}个预览按钮未找到")
        
        pos = json.loads(pos_str)
        await cdp["cdp"]("Input.dispatchMouseEvent",
                         {"type":"mousePressed","x":pos['x'],"y":pos['y'],"button":"left","clickCount":1})
        await cdp["cdp"]("Input.dispatchMouseEvent",
                         {"type":"mouseReleased","x":pos['x'],"y":pos['y'],"button":"left","clickCount":1})
        
        # 等待弹窗 iframe 出现
        try:
            await waitFor("""!!document.querySelector('[id^="layui-layer-iframe"]')""",
                          timeout=10, description="等待预览弹窗")
        except TimeoutError:
            raise RuntimeError("预览弹窗未出现")
        
        await asyncio.sleep(2)  # 额外等内容加载
        
        # 从 iframe 抓取内容
        content = None
        for retry in range(3):
            content = await js("""
                (function(){
                    var iframe = document.querySelector('[id^="layui-layer-iframe"]');
                    if(!iframe) return null;
                    try {
                        var doc = iframe.contentDocument || iframe.contentWindow.document;
                        return doc.body.innerText.trim();
                    } catch(e) {
                        return null;
                    }
                })()
            """)
            if content and len(content) > 50:  # 有实际内容
                break
            await asyncio.sleep(2)
        
        if not content:
            raise RuntimeError("弹窗内容为空")
        
        # 解析内容：跳过开头UI行，首行是标题
        lines = content.split('\n')
        # 跳过头部的 "PC端" "手机端" "iPad端" 等
        start_idx = 0
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped in ('PC端', '手机端', 'iPad端', ''):
                start_idx = i + 1
            else:
                break
        
        # 第一行是标题
        title_line = lines[start_idx].strip() if start_idx < len(lines) else ""
        # 后续是正文，遇到"阅读"停止
        body_lines = []
        for line in lines[start_idx+1:]:
            if line.strip() == '阅读':
                break
            body_lines.append(line)
        
        result = {
            "title": title_line,
            "body": '\n'.join(body_lines).strip()
        }
        
        # 关闭弹窗
        await js("layui.layer.closeAll()")
        await asyncio.sleep(1)
        
        return result
    
    except Exception as e:
        # 关闭可能还开着的弹窗
        await js("try{layui.layer.closeAll()}catch(e){}")
        return {"error": str(e)}


async def main():
    """主流程"""
    print("=" * 50)
    print("RMTPT 投稿批量导出")
    print("=" * 50)
    
    # 1. 确保 Chrome 在运行
    await ensure_chrome()
    
    # 2. 连接并登录
    cdp = await connect_cdp(PORT)
    try:
        await login_if_needed(cdp)
        print("✓ 登录成功，已进入我的投稿")
        
        # 3. 解析列表
        articles = await parse_list(cdp)
        if not articles:
            print("❌ 未能解析到稿件列表")
            return
        
        print(f"\n共检测到 {len(articles)} 条稿件：")
        for a in articles:
            print(f"  序号 {a['seq']} | {a.get('title','?')[:50]}")
        
        # 4. 让用户选择
        print("\n请输入要导出的序号（多个用逗号分隔，如: 1,3,5）:")
        # 这里等待外部输入 - AI agent 会读取输出并询问用户
        print("WAITING_FOR_USER_INPUT")
        
        # === 外部调用方在此等待用户输入 ===
        # selected = input()
        # selected_indices = [int(s.strip()) - 1 for s in selected.split(',') if s.strip().isdigit()]
        
        selected_indices = [0]  # 临时：导出第一条
        results = []
        
        for idx in selected_indices:
            if idx >= len(articles):
                print(f"⚠ 跳过无效序号 {idx+1}")
                continue
            
            print(f"\n抓取第 {idx+1} 条: {articles[idx].get('title','')[:40]}...")
            result = await extract_preview(cdp, idx)
            
            if result and "error" not in result:
                result["author"] = articles[idx].get("author", "")
                results.append(result)
                print(f"  ✓ 抓取成功: {result['title'][:40]}")
            else:
                print(f"  ❌ 抓取失败: {result.get('error', '未知错误')}")
        
        # 5. 写入文件
        if results:
            os.makedirs(OUTPUT_DIR, exist_ok=True)
            out_path = os.path.join(OUTPUT_DIR, f"rmtpt_export_{len(results)}篇.txt")
            
            with open(out_path, 'w', encoding='utf-8') as f:
                for r in results:
                    f.write("=" * 60 + "\n")
                    f.write(f"标题：{r.get('title','')}\n")
                    f.write(f"投稿人：{r.get('author','')}\n")
                    f.write("正文：\n")
                    f.write(r.get('body', '') + "\n\n")
            
            print(f"\n✓ 已导出 {len(results)} 篇到: {out_path}")
            print(f"  size: {os.path.getsize(out_path)} bytes")
            
            return {"file": out_path, "count": len(results)}
        else:
            print("❌ 未成功抓取任何稿件")
    
    finally:
        await cdp["close"]()


if __name__ == "__main__":
    result = asyncio.run(main())
    if result:
        import json as j
        print(j.dumps(result, ensure_ascii=False))
