"""
RMTPT 正式投稿 - 查看确认后正式投稿

执行流程:
  回到我的投稿 → 点击查看 → 提取确认信息（等用户回复"投稿"）→ 回到列表 → 点击投稿
"""
import sys, asyncio
sys.path.insert(0, ".")
from scripts.cdp_connect import connect_cdp

PORT = 9333
RMTPT_MY_LIST = ("https://rmtpt.sgxy.sgcc.com.cn:20443"
                 "/index-factory.html#/manuscript/contributionLibrary/mine/myContributionList")


async def get_preview(cdp):
    """打开查看，提取确认信息"""
    js = cdp["js"]
    waitFor = cdp["waitFor"]
    navigate = cdp["navigate"]
    mouseClick = cdp["mouseClick"]
    
    # 导航到我的投稿
    await navigate(RMTPT_MY_LIST)
    await waitFor("document.body.innerText.includes('审核通过')",
                  description="等待审核通过")
    
    # 点击查看
    await mouseClick("a[lay-event='browse']")
    await asyncio.sleep(5)
    
    # 提取信息
    title = await js("document.querySelector('input[name=\"title\"]')?.value || 'N/A'")
    channel = await js("document.getElementById('publishChannel')?.value || 'N/A'")
    source = await js("document.getElementById('feedSourceTags')?.value || 'N/A'")
    participant = await js("document.querySelector('input[name=\"participant\"]')?.value || 'N/A'")
    body = await js("""
        var ifr = document.getElementById('ueditor_0');
        if(ifr && ifr.contentDocument)
            return ifr.contentDocument.body.innerText.substring(0, 200);
        return '';
    """)
    
    return {
        "title": title,
        "channel": channel,
        "source": source,
        "participant": participant,
        "body_preview": body,
        "status": "审核通过",
        "reviewer": "主任审核 / 马晓霞"
    }


async def do_submit(cdp):
    """执行正式投稿（等用户确认后调用）"""
    js = cdp["js"]
    waitFor = cdp["waitFor"]
    navigate = cdp["navigate"]
    mouseClick = cdp["mouseClick"]
    
    # 回到列表
    await navigate(RMTPT_MY_LIST)
    await waitFor("document.body.innerText.includes('审核通过')")
    
    # 检查是否有投稿按钮
    has_btn = await js("""Array.from(document.querySelectorAll('a')).some(
        a => a.textContent.trim()==='投稿' && a.offsetParent
    )""")
    if not has_btn:
        raise RuntimeError("无投稿按钮，可能已被撤回或状态异常")
    
    # 点击投稿
    await mouseClick("a[lay-event='uncontb']")
    await asyncio.sleep(3)
    
    # 等确认弹窗
    await waitFor("document.querySelector('.layui-layer')",
                  description="等待投稿确认弹窗")
    dialog_text = await js("document.querySelector('.layui-layer').innerText")
    
    if '成功' not in dialog_text:
        raise RuntimeError(f"投稿失败: {dialog_text}")
    
    # 点确定关闭弹窗
    await mouseClick(".layui-layer-btn0")
    await asyncio.sleep(2)
    
    # 验证状态
    await js("location.reload()")
    await asyncio.sleep(3)
    
    status = await js("document.body.innerText.includes('已投稿')")
    return status


async def main():
    """入口：先提取信息，等用户确认后再投稿"""
    cdp = await connect_cdp(PORT)
    try:
        # 获取预览信息
        preview = await get_preview(cdp)
        
        print("\n" + "=" * 50)
        print("📄 稿件确认信息")
        print("=" * 50)
        print(f"标题: {preview['title']}")
        print(f"渠道/栏目: {preview['channel']}")
        print(f"供稿来源: {preview['source']}")
        print(f"投稿人: {preview['participant']}")
        print(f"正文: {preview['body_preview']}...")
        print(f"审核: {preview['reviewer']}")
        print("=" * 50)
        print()
        print("⚠ 请确认以上信息")
        print("   回复「投稿」执行正式投稿")
        print()
        
        # === 在此等待用户确认 ===
        # (外部调用方读取这个输出后等待用户确认)
        return {"action": "waiting_for_confirmation", "preview": preview}
        
    finally:
        await cdp["close"]()


if __name__ == "__main__":
    result = asyncio.run(main())
    print(json.dumps(result, ensure_ascii=False, indent=2))
