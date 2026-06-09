"""
RMTPT 审核 - 马晓霞办理完毕

执行流程:
  登录 → 投稿库 → 投稿审批 → 投稿待办 → 办理 → 办理完毕
"""
import sys, asyncio, subprocess, urllib.request
sys.path.insert(0, ".")
from scripts.cdp_connect import connect_cdp

PORT = 9334
CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
RMTPT_URL = "https://rmtpt.sgxy.sgcc.com.cn:20443/"
USERNAME = "maxiaoxia"
PASSWORD = "XJfk2015+**"


async def review(article_keyword="检修赋能"):
    """
    马晓霞审核通过指定稿件
    
    参数:
        article_keyword: 稿件标题中的关键词，用于在待办列表中查找
    """
    print("=" * 50)
    print("马晓霞审核流程")
    print(f"查找关键词: {article_keyword}")
    print("=" * 50)
    
    # 1. 检查 Chrome
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/version", timeout=3)
        print("✓ Chrome 已在运行")
    except Exception:
        print("启动 Chrome...")
        subprocess.Popen([
            CHROME_PATH,
            f"--remote-debugging-port={PORT}",
            "--user-data-dir=/tmp/chrome_debug_profile_maxiaoxia",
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
        
        # 4. 登录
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
                description="等待首页菜单"
            )
            print("✓ 登录成功")
        
        # 5. 进入投稿库
        await js("""document.querySelectorAll('li.m-icli-card-pane').forEach(e=>{
            if(e.textContent.trim()==='投稿库') e.click()
        })""")
        await waitFor("location.href.includes('index-factory')")
        print("✓ 进入投稿库")
        
        # 6. 进入投稿待办
        await js("""document.querySelectorAll('a').forEach(a=>{
            if(a.textContent.trim()==='投稿审批'&&a.offsetParent) a.click()
        })""")
        await asyncio.sleep(1)
        await js("""document.querySelectorAll('a').forEach(a=>{
            if(a.textContent.trim()==='投稿待办'&&a.offsetParent) a.click()
        })""")
        await waitFor("location.href.includes('todoList')",
                      description="等待投稿待办列表")
        print("✓ 进入投稿待办")
        
        # 7. 检查待办列表是否包含目标稿件
        await waitFor(f"document.body.innerText.includes('{article_keyword}')",
                      description=f"等待待办列表出现「{article_keyword}」")
        print("✓ 找到待审核稿件")
        
        # 8. 点击办理
        await mouseClick("a[lay-event='edit']")
        await asyncio.sleep(5)
        
        # 9. 等编辑器打开，点击办理完毕
        # 编辑器打开后，检查按钮
        await asyncio.sleep(3)  # 等编辑器充分加载
        
        await js("""document.querySelectorAll('button').forEach(b=>{
            if(b.textContent.trim()==='办理完毕'&&b.offsetParent) b.click()
        })""")
        await asyncio.sleep(2)
        
        # 确认弹窗
        await js("document.querySelector('.layui-layer-btn0').click()")
        await asyncio.sleep(3)
        
        print("✓ 办理完毕，审核通过")
        print("=" * 50)
        
    finally:
        await cdp["close"]()


if __name__ == "__main__":
    keyword = sys.argv[1] if len(sys.argv) > 1 else "检修赋能"
    asyncio.run(review(keyword))
