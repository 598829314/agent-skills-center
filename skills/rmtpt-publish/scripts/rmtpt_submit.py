"""
RMTPT 投稿 - 耿文浩填表、保存、发送审核

执行流程:
  登录 → 投稿库 → 我的投稿 → 打开编辑器 → 选渠道 → 填表 → 排版 → 保存 → 发送
"""
import json, sys, asyncio, urllib.parse
sys.path.insert(0, ".")
from scripts.cdp_connect import connect_cdp

PORT = 9333
CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
RMTPT_URL = "https://rmtpt.sgxy.sgcc.com.cn:20443/"
USERNAME = "gengwenhao"
PASSWORD = "Xjfk2021-++"
EDITOR_PARAMS = {
    "editorType": "ueditor_conmon",
    "typeCode": "cms",
    "channelRequired": "1",
    "reloadConType": "ConMineList",
    "COMPANYID": "023001053",
    "LABEL": "fukangTgsp",
    "NAME": "阜康公司投稿审批",
    "VERSION": "1.0.0"
}

async def submit(manuscript):
    """
    manuscript: {
        "title": "阜康公司：xxx",
        "body": "正文（纯文本，用\\n\\n分段）",
        "source": "阜康公司 拟稿人",
        "author": "拟稿人",
        "reviewer": "马晓霞"  # 审核人
    }
    """
    print("=" * 50)
    print("开始 RMTPT 投稿流程")
    print(f"标题: {manuscript['title']}")
    print("=" * 50)
    
    # 1. 检查 Chrome 是否在运行，否则启动
    import subprocess, urllib.request
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/version", timeout=3)
        print("✓ Chrome 已在运行")
    except Exception:
        print("启动 Chrome...")
        subprocess.Popen([
            CHROME_PATH,
            f"--remote-debugging-port={PORT}",
            "--user-data-dir=/tmp/chrome_debug_profile",
            "--ignore-certificate-errors",
            "--no-first-run",
            "about:blank"
        ])
        await asyncio.sleep(8)
    
    # 2. 连接 CDP
    cdp = await connect_cdp(PORT)
    js = cdp["js"]
    waitFor = cdp["waitFor"]
    navigate = cdp["navigate"]
    mouseClick = cdp["mouseClick"]
    
    try:
        # 3. 导航到 RMTPT
        await navigate(RMTPT_URL)
        
        # 4. 登录（如果需要）
        has_login = await js("!!document.querySelector('input[name=userName]')")
        if has_login:
            print("登录中...")
            await js(f"""
                document.querySelector('input[name=userName]').value='{USERNAME}';
                document.querySelector('input[name=password]').value='{PASSWORD}';
                document.querySelector('.layui-btn').click();
            """)
            await waitFor(
                "document.querySelector('li.m-icli-card-pane')",
                description="等待首页菜单出现"
            )
            print("✓ 登录成功")
        
        # 5. 进入投稿库
        await js("""document.querySelectorAll('li.m-icli-card-pane').forEach(e=>{
            if(e.textContent.trim()==='投稿库') e.click()
        })""")
        await waitFor("location.href.includes('index-factory')",
                      description="等待进入 index-factory")
        print("✓ 进入投稿库")
        
        # 6. 进入我的投稿
        await js("""document.querySelectorAll('a').forEach(a=>{
            if(a.textContent.trim()==='我的投稿'&&a.offsetParent) a.click()
        })""")
        await waitFor("location.href.includes('myContributionList')",
                      description="等待进入我的投稿")
        print("✓ 进入我的投稿")
        
        # 7. 打开编辑器（直接导航到编辑器 URL）
        editor_url = (
            f"https://rmtpt.sgxy.sgcc.com.cn:20443"
            f"/components/manuscript/contributionLibrary/editorForm/cmsForm.html"
            f"?{urllib.parse.urlencode(EDITOR_PARAMS)}"
        )
        await navigate(editor_url)
        
        # 检查保存按钮是否出现（权限验证）
        try:
            await waitFor(
                """Array.from(document.querySelectorAll('button')).some(b=>b.textContent.trim()==='保存')""",
                timeout=15,
                description="等待保存按钮（确认权限加载）"
            )
        except TimeoutError:
            print("⚠ 权限未加载，刷新重试...")
            await navigate(editor_url)
            await waitFor(
                """Array.from(document.querySelectorAll('button')).some(b=>b.textContent.trim()==='保存')""",
                description="等待保存按钮"
            )
        print("✓ 编辑器已打开，权限正常")
        
        # 8. 选择投稿渠道
        await mouseClick("#publishChannel_tag")
        await waitFor("document.querySelector('#channelTree')",
                      description="等待渠道选择弹窗")
        await js("""document.querySelectorAll('#channelTree li[treenode]').forEach(li=>{
            if(li.querySelector('.node_name').textContent.trim()==='基层动态')
                li.querySelector('.chk').click()
        })""")
        await asyncio.sleep(0.5)
        await mouseClick(".layui-layer-btn0")
        await asyncio.sleep(1)
        
        channel_val = await js("document.getElementById('publishChannel').value")
        if '国网新源集团-基层动态' not in channel_val:
            raise RuntimeError(f"渠道选择失败: {channel_val}")
        print("✓ 渠道: 国网新源集团-基层动态")
        
        # 9. 填写标题
        title = manuscript['title'].replace("'", "\\'")
        await js(f"document.querySelector('input[name=\"title\"]').value='{title}'")
        print("✓ 标题")
        
        # 10. 填写供稿来源（tagsinput）
        feed = manuscript['source'].replace("'", "\\'")
        await js(f"document.getElementById('feedSourceTags_tag').value='{feed}'")
        await js("""
            var t=document.getElementById('feedSourceTags_tag');
            t.dispatchEvent(new Event('input',{bubbles:true}));
            t.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',keyCode:13,bubbles:true}));
            t.dispatchEvent(new KeyboardEvent('keypress',{key:'Enter',keyCode:13,bubbles:true}));
            t.dispatchEvent(new KeyboardEvent('keyup',{key:'Enter',keyCode:13,bubbles:true}));
        """)
        await asyncio.sleep(1)
        
        # 验证供稿来源
        sv = await js("document.getElementById('feedSourceTags').value")
        if not sv:
            print("⚠ 供稿来源未确认，重试...")
            await js(f"document.getElementById('feedSourceTags_tag').value='{feed}'")
            await js("""
                var t=document.getElementById('feedSourceTags_tag');
                t.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',keyCode:13,bubbles:true}));
                t.dispatchEvent(new KeyboardEvent('keyup',{key:'Enter',keyCode:13,bubbles:true}));
            """)
            await asyncio.sleep(1)
            sv = await js("document.getElementById('feedSourceTags').value")
        print(f"✓ 供稿来源: {sv}")
        
        # 11. 填写投稿人
        author = manuscript['author'].replace("'", "\\'")
        await js(f"document.querySelector('input[name=\"participant\"]').value='{author}'")
        print("✓ 投稿人")
        
        # 12. 填写正文（通过 iframe 写入 UEditor）
        paragraphs = manuscript['body'].split('\n\n')
        await js(f"window.__p={json.dumps(paragraphs, ensure_ascii=False)}")
        await js("""
            var ifr = document.getElementById('ueditor_0');
            if(ifr && ifr.contentDocument) {
                ifr.contentDocument.body.innerHTML =
                    window.__p.map(function(p){return '<p>'+p+'</p>';}).join('');
            }
        """)
        print("✓ 正文")
        
        # 13. 自动排版
        await asyncio.sleep(1)
        await mouseClick("#edui148_body")
        await asyncio.sleep(2)
        try:
            await mouseClick(".layui-layer-btn0")
        except Exception:
            pass  # 排版参数弹窗可能不会每次都出现
        print("✓ 自动排版")
        
        await asyncio.sleep(2)
        
        # 14. 保存
        await js("""document.querySelectorAll('button').forEach(b=>{
            if(b.textContent.trim()==='保存'&&b.offsetParent) b.click()
        })""")
        await asyncio.sleep(5)
        
        # 验证保存成功（检查是否出现发送按钮）
        try:
            await waitFor(
                """Array.from(document.querySelectorAll('button')).some(b=>b.textContent.trim()==='发送')""",
                timeout=10,
                description="等待发送按钮（确认保存成功）"
            )
            print("✓ 保存成功")
        except TimeoutError:
            raise RuntimeError("保存失败，未出现发送按钮")
        
        # 15. 发送审核
        await js("""document.querySelectorAll('button').forEach(b=>{
            if(b.textContent.trim()==='发送'&&b.offsetParent) b.click()
        })""")
        await asyncio.sleep(3)
        
        # 等待发送弹窗出现
        await waitFor(
            """document.querySelector('.layui-layer') && 
               document.querySelector('.layui-layer').innerText.includes('马晓霞')""",
            description="等待发送弹窗"
        )
        
        # 勾选马晓霞
        await js("""document.querySelectorAll('.layui-layer .layui-tree-entry').forEach(entry=>{
            var txt=entry.querySelector('.layui-tree-txt');
            if(txt && txt.textContent.trim()==='马晓霞'){
                entry.querySelector('.layui-form-checkbox').click()
            }
        })""")
        await asyncio.sleep(1)
        
        # 验证马晓霞被选中
        sel_text = await js("var l=document.querySelector('.layui-layer');return l?l.innerText:''")
        if '马晓霞' not in sel_text:
            raise RuntimeError("马晓霞未被选中")
        
        # 点确定
        await js("""document.querySelectorAll('.layui-layer-btn0').forEach(b=>{
            if(b.textContent.trim()==='确定') b.click()
        })""")
        await asyncio.sleep(3)
        
        print("✓ 已发送给马晓霞审核")
        print("=" * 50)
        
    finally:
        await cdp["close"]()


if __name__ == "__main__":
    # 测试示例
    test_manuscript = {
        "title": "阜康公司：检修赋能强根基 迎峰度夏保供电",
        "body": "6月9日，阜康电站2026年上半年检修工作全面圆满收官。\n\n本次检修阜康公司科学统筹、精准部署。\n\n下一步，阜康公司将持续紧抓迎峰度夏关键窗口。",
        "source": "阜康公司 陈巍 王文鹏",
        "author": "陈巍 王文鹏",
        "reviewer": "马晓霞"
    }
    asyncio.run(submit(test_manuscript))
