#!/usr/bin/env python3
"""
ncmdump.py - 网易云音乐 NCM 文件解密工具
纯 Python 实现，基于 taurusxin/ncmdump 算法
"""

import os
import sys
import json
import base64
import struct
import subprocess
from pathlib import Path
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

# 密钥
CORE_KEY = bytes([0x68, 0x7A, 0x48, 0x52, 0x41, 0x6D, 0x73, 0x6F,
                   0x35, 0x6B, 0x49, 0x6E, 0x62, 0x61, 0x78, 0x57])
MODIFY_KEY = bytes([0x23, 0x31, 0x34, 0x6C, 0x6A, 0x6B, 0x5F, 0x21,
                     0x5C, 0x5D, 0x26, 0x30, 0x55, 0x3C, 0x27, 0x28])


def aes_ecb_decrypt(key: bytes, data: bytes) -> bytes:
    """AES-ECB 解密"""
    cipher = Cipher(algorithms.AES(key), modes.ECB(), backend=default_backend())
    decryptor = cipher.decryptor()
    decrypted = decryptor.update(data) + decryptor.finalize()
    # 去除 PKCS7 padding
    pad_len = decrypted[-1]
    if 1 <= pad_len <= 16:
        decrypted = decrypted[:-pad_len]
    return decrypted


def flac_to_mp3(flac_path: str, mp3_path: str) -> bool:
    """使用 ffmpeg 将 FLAC 转换为 MP3"""
    try:
        cmd = [
            'ffmpeg', '-i', flac_path,
            '-codec:a', 'libmp3lame',
            '-qscale:a', '2',  # VBR ~190kbps，接近透明质量
            '-y',  # 覆盖输出文件
            mp3_path
        ]
        result = subprocess.run(cmd, capture_output=True, timeout=120)
        return result.returncode == 0
    except Exception as e:
        print(f"  ffmpeg 转换失败: {e}")
        return False


def build_key_box(key: bytes) -> list:
    """构建 RC4 风格的 S-box"""
    key_box = list(range(256))
    last_byte = 0
    key_offset = 0
    key_len = len(key)

    for i in range(256):
        swap = key_box[i]
        c = (swap + last_byte + key[key_offset]) & 0xFF
        key_offset = (key_offset + 1) % key_len
        key_box[i] = key_box[c]
        key_box[c] = swap
        last_byte = c

    return key_box


def decrypt_ncm(input_path: str, output_dir: str = None) -> str:
    """
    解密 NCM 文件

    Args:
        input_path: NCM 文件路径
        output_dir: 输出目录（可选，默认与原文件同目录）

    Returns:
        输出文件路径
    """
    with open(input_path, 'rb') as f:
        # 验证 NCM 头部 (CTENFDAM = 0x4E455443, 0x4D414446 小端序)
        header = f.read(8)
        if header[:4] != b'\x43\x54\x45\x4e' or header[4:8] != b'\x46\x44\x41\x4d':
            raise ValueError(f"不是有效的 NCM 文件: {input_path}")

        # 跳过版本号等头部信息
        f.read(2)

        # 读取并解密密钥
        key_len = struct.unpack('<I', f.read(4))[0]
        if key_len <= 0:
            raise ValueError("NCM 文件损坏: 密钥长度无效")

        key_data = bytearray(f.read(key_len))
        for i in range(len(key_data)):
            key_data[i] ^= 0x64

        decrypted_key = aes_ecb_decrypt(CORE_KEY, bytes(key_data))
        key_box = build_key_box(decrypted_key[17:])

        # 读取元数据
        meta_len = struct.unpack('<I', f.read(4))[0]
        metadata = None
        if meta_len > 0:
            meta_data = bytearray(f.read(meta_len))
            for i in range(len(meta_data)):
                meta_data[i] ^= 0x63

            # 跳过 "163 key(Don't modify):"
            meta_str = bytes(meta_data[22:]).decode('utf-8', errors='ignore')
            meta_decoded = base64.b64decode(meta_str)
            meta_json = aes_ecb_decrypt(MODIFY_KEY, meta_decoded)
            meta_json = meta_json[6:].decode('utf-8', errors='ignore')  # 跳过 "music:"
            metadata = json.loads(meta_json)

        # 跳过 CRC32 和图片版本
        f.read(5)

        # 读取封面图片
        cover_frame_len = struct.unpack('<I', f.read(4))[0]
        img_len = struct.unpack('<I', f.read(4))[0]
        image_data = None
        if img_len > 0:
            image_data = f.read(img_len)
        f.seek(cover_frame_len - img_len, 1)

        # 确定输出路径
        input_stem = Path(input_path).stem
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
            output_base = os.path.join(output_dir, input_stem)
        else:
            output_base = str(Path(input_path).parent / input_stem)

        # 解密音频数据到临时文件，然后检测格式
        temp_path = output_base + ".tmp"
        audio_format = "mp3"  # 默认

        with open(temp_path, 'wb') as out:
            first_chunk = True
            while True:
                chunk = f.read(0x8000)
                if not chunk:
                    break

                chunk = bytearray(chunk)
                for i in range(len(chunk)):
                    j = (i + 1) & 0xFF
                    chunk[i] ^= key_box[(key_box[j] + key_box[(key_box[j] + j) & 0xFF]) & 0xFF]

                # 检测音频格式（只在第一个块检测）
                if first_chunk:
                    first_chunk = False
                    if chunk[:4] == b'fLaC':
                        audio_format = "flac"
                    elif chunk[:3] == b'ID3' or (chunk[0] == 0xFF and (chunk[1] & 0xE0) == 0xE0):
                        audio_format = "mp3"

                out.write(bytes(chunk))

        # 重命名为正确的扩展名
        temp_output = f"{output_base}.{audio_format}"
        os.rename(temp_path, temp_output)

        # 如果是 FLAC，转换为 MP3
        if audio_format == "flac":
            print(f"  检测到 FLAC 格式，正在转换为 MP3...")
            mp3_path = f"{output_base}.mp3"
            if flac_to_mp3(temp_output, mp3_path):
                os.remove(temp_output)  # 删除 FLAC 临时文件
                output_path = mp3_path
                audio_format = "mp3"
                print(f"  FLAC -> MP3 转换完成")
            else:
                output_path = temp_output  # 转换失败，保留 FLAC
        else:
            output_path = temp_output

        # 如果有元数据，重命名文件为实际歌曲名
        if metadata and 'musicName' in metadata:
            music_name = metadata['musicName']
            # 清理文件名中的非法字符
            for char in ['/', '\\', ':', '*', '?', '"', '<', '>', '|']:
                music_name = music_name.replace(char, '_')

            new_output = os.path.join(os.path.dirname(output_path), f"{music_name}.{audio_format}")
            if new_output != output_path:
                os.rename(output_path, new_output)
                output_path = new_output

    return output_path


def batch_convert(input_dir: str, output_dir: str = None, delete_source: bool = False):
    """
    批量转换目录中的所有 NCM 文件

    Args:
        input_dir: 输入目录
        output_dir: 输出目录（可选）
        delete_source: 转换后是否删除源文件
    """
    input_path = Path(input_dir)
    if not input_path.exists():
        print(f"错误: 目录不存在 {input_dir}")
        return

    ncm_files = list(input_path.glob("*.ncm"))
    if not ncm_files:
        print(f"未找到 NCM 文件: {input_dir}")
        return

    print(f"找到 {len(ncm_files)} 个 NCM 文件")

    success_count = 0
    fail_count = 0

    for ncm_file in ncm_files:
        try:
            print(f"转换中: {ncm_file.name}")
            output = decrypt_ncm(str(ncm_file), output_dir)
            print(f"  -> {os.path.basename(output)}")
            success_count += 1

            if delete_source:
                os.remove(str(ncm_file))
                print(f"  已删除源文件")
        except Exception as e:
            print(f"  转换失败: {e}")
            fail_count += 1

    print(f"\n完成: 成功 {success_count}, 失败 {fail_count}")


def main():
    if len(sys.argv) < 2:
        print("用法:")
        print("  ncmdump.py <文件或目录> [输出目录]")
        print("")
        print("示例:")
        print("  ncmdump.py song.ncm")
        print("  ncmdump.py song.ncm /output/dir")
        print("  ncmdump.py /music/folder")
        print("  ncmdump.py /music/folder /output/dir")
        sys.exit(1)

    input_path = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else None

    if os.path.isfile(input_path):
        try:
            output = decrypt_ncm(input_path, output_dir)
            print(f"转换成功: {output}")
        except Exception as e:
            print(f"转换失败: {e}")
            sys.exit(1)
    elif os.path.isdir(input_path):
        batch_convert(input_path, output_dir)
    else:
        print(f"错误: 路径不存在 {input_path}")
        sys.exit(1)


if __name__ == "__main__":
    main()
