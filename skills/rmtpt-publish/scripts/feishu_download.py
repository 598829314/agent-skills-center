"""
飞书多维表格 - 下载稿件附件

从 Keychain 解密 lark-cli 的 user_access_token，
直接调用飞书 API 下载 bitable 附件（解决 lark-cli drive +download 不支持高级权限的问题）。
"""
import base64, json, os, ssl, subprocess, sys, urllib.parse, urllib.request
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

BASE_TOKEN = "XzF2bwzp0abCdsst7IjcsSOKnaf"
TABLE_ID = "tbljS8XyLiL1c7KF"
OUTPUT_DIR = os.path.expanduser("~/Desktop/OH-WorkSpace/rmtpt_hami_zx/output")

def get_user_token():
    """从 keychain 解密 lark-cli 的 user_access_token"""
    # 获取 master.key
    proc = subprocess.run(
        ["security", "find-generic-password", "-s", "lark-cli", "-a", "master.key", "-w"],
        capture_output=True, text=True
    )
    master_b64 = proc.stdout.strip()
    master_raw = base64.b64decode(master_b64.replace("go-keyring-base64:", ""))
    master_key = base64.b64decode(master_raw)
    
    # 读取加密的 token 文件
    enc_file = os.path.expanduser(
        "~/Library/Application Support/lark-cli/"
        "cli_a9426a666a789ccc_ou_97c6efac30472653aa9cf2417bf3f430.enc"
    )
    with open(enc_file, 'rb') as f:
        enc_data = f.read()
    
    # AES-GCM 解密
    nonce, ciphertext, tag = enc_data[0:12], enc_data[12:-16], enc_data[-16:]
    aesgcm = AESGCM(master_key)
    plaintext = aesgcm.decrypt(nonce, ciphertext + tag, None)
    return json.loads(plaintext)["accessToken"]


def get_record_info(seq):
    """根据序号获取 record_id 和附件信息，并返回 rev"""
    result = subprocess.run(
        ["lark-cli", "base", "+record-list",
         "--base-token", BASE_TOKEN,
         "--table-id", TABLE_ID,
         "--limit", "200",
         "--format", "json"],
        capture_output=True, text=True, timeout=30
    )
    data = json.loads(result.stdout)
    items = data['data']['data']
    fields = data['data']['fields']
    rids = data['data']['record_id_list']
    field_index = {name: i for i, name in enumerate(fields)}
    
    for i, it in enumerate(items):
        if str(it[field_index['序号']]) == str(seq):
            attach = it[field_index['附件_01_word/pdf']]
            if not attach:
                raise ValueError(f"序号{seq}没有附件")
            return {
                "record_id": rids[i],
                "file_token": attach[0]['file_token'],
                "file_name": attach[0]['name'],
            }
    raise ValueError(f"序号{seq}未找到")


def get_rev(record_id):
    """从记录详情中获取 rev（extra 参数需要）"""
    result = subprocess.run(
        ["lark-cli", "api", "GET",
         f"/open-apis/bitable/v1/apps/{BASE_TOKEN}/tables/{TABLE_ID}/records/{record_id}",
         "--as", "bot"],
        capture_output=True, text=True, timeout=15
    )
    data = json.loads(result.stdout)
    attach = data.get('data', {}).get('record', {}).get('fields', {}).get('附件_01_word/pdf', [])
    if attach:
        tmp_url = attach[0].get('tmp_url', '')
        # 从 tmp_url 中提取 rev
        import re
        match = re.search(r'rev%22%3A(\d+)', tmp_url)
        if match:
            return int(match.group(1))
        # 或从 extra 参数中解析
        match2 = re.search(r'"rev":(\d+)', tmp_url)
        if match2:
            return int(match2.group(1))
    return 1204  # 默认值，如果解析失败


def download(seq):
    """下载指定序号的附件"""
    info = get_record_info(seq)
    record_id = info["record_id"]
    file_token = info["file_token"]
    file_name = info["file_name"]
    
    # 获取 rev
    rev = get_rev(record_id)
    
    # 获取 token
    user_token = get_user_token()
    
    # 构造 extra 参数
    extra = json.dumps({
        "bitablePerm": {
            "tableId": TABLE_ID,
            "rev": rev,
            "attachments": {
                "fldAna6M7S": {record_id: [file_token]}
            }
        }
    })
    extra_enc = urllib.parse.quote(extra)
    
    # 下载
    url = f"https://open.feishu.cn/open-apis/drive/v1/medias/{file_token}/download?extra={extra_enc}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {user_token}"})
    ctx = ssl.create_default_context()
    resp = urllib.request.urlopen(req, context=ctx, timeout=30)
    data = resp.read()
    
    # 保存到本地
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_path = os.path.join(OUTPUT_DIR, f"{seq}_{file_name}")
    with open(out_path, 'wb') as f:
        f.write(data)
    
    return out_path


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python feishu_download.py <序号>")
        sys.exit(1)
    path = download(sys.argv[1])
    print(f"下载完成: {path} ({os.path.getsize(path)} bytes)")
