---
name: ncmdump
description: 将网易云音乐 .ncm 加密文件转换为 MP3 格式
---

# NCM Dump - 网易云音乐解密工具

## 使用场景
当用户需要转换网易云音乐的 .ncm 加密文件时使用。

## 使用方法

### 转换单个文件
```bash
python3 ~/.agents/skills/ncmdump/ncmdump.py <ncm文件路径> [输出目录]
```

### 批量转换整个文件夹
```bash
python3 ~/.agents/skills/ncmdump/ncmdump.py <文件夹路径> [输出目录]
```

## 注意事项
- 输出格式为 MP3（自动检测原始格式并转换）
- 文件名自动使用歌曲实际名称
- 需要 Python 3 + cryptography 库 + ffmpeg

## 依赖安装
```bash
pip install cryptography
# ffmpeg 通常系统已预装
```
