"""
提取 Word 正文和拟稿人
"""
import sys, json
from docx import Document

def extract(docx_path):
    """提取正文段落和拟稿人"""
    doc = Document(docx_path)
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    
    # 第一段通常是标题
    title = paragraphs[0] if paragraphs else ""
    
    # 找拟稿人（通常在"拟稿人："之后）
    author = ""
    for p in paragraphs:
        if "拟稿人" in p:
            author = p.replace("拟稿人", "").replace("：", "").replace(":", "").strip()
            break
    
    return {
        "title": title,
        "author": author,
        "paragraphs": paragraphs,
        "body": "\n\n".join(paragraphs[1:] if author else paragraphs[1:])
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python docx_extract.py <docx_path>")
        sys.exit(1)
    result = extract(sys.argv[1])
    print(f"标题: {result['title']}")
    print(f"拟稿人: {result['author']}")
    print(f"\n正文:\n{result['body'][:500]}")
    print("...")
