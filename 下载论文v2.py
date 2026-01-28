import requests
from bs4 import BeautifulSoup
import os
import re
import base64
import json
from urllib.parse import urljoin

def get_paper_metadata_and_download(paper_url, save_dir):
    """提取论文元数据并下载 (包含 Base64 解密通讯作者逻辑)"""
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
    try:
        res = requests.get(paper_url, headers=headers, timeout=15)
        res.encoding = 'utf-8'
        if res.status_code != 200: return
        html = res.text
        soup = BeautifulSoup(html, 'html.parser')

        # 1. 解密通讯作者
        cor_authors = []
        meta_match = re.search(r"var article_meta_data\s*=\s*'(.*?)';", html)
        if meta_match:
            try:
                decoded = base64.b64decode(meta_match.group(1)).decode('utf-8')
                authors = json.loads(decoded).get('authors', [])
                cor_authors = [a.get('authorNameCn', '').strip() for a in authors if a.get('corresper') or a.get('correspondence')]
            except: pass
        if not cor_authors:
            cor_authors = [re.split(r'[,，]', t.get('title', ''))[0].strip() for t in soup.find_all('a', class_='com-user') if t.get('title')]

        cor_author_str = "+".join(cor_authors) if cor_authors else "未知通讯"
        
        # 2. 提取常规元数据
        first_author = (soup.find('meta', {'name': 'citation_author'}) or {}).get('content', '未知一作')
        title = (soup.find('meta', {'name': 'citation_title'}) or {}).get('content', '未知标题')
        journal = "中国烟草科学"
        pub_date = ((soup.find('meta', {'name': 'citation_date'}) or {}).get('content', '2025-01'))[:7]
        pdf_url = (soup.find('meta', {'name': 'citation_pdf_url'}) or {}).get('content', None)

        if not pdf_url: return

        # 3. 命名与下载
        filename = re.sub(r'[\\/*?:"<>|]', "", f"{first_author}+{cor_author_str}+{title}+{journal}+{pub_date}.pdf")
        full_path = os.path.join(save_dir, filename)

        print(f"正在下载: {filename}")
        pdf_res = requests.get(pdf_url, headers=headers)
        if pdf_res.status_code == 200:
            with open(full_path, 'wb') as f: f.write(pdf_res.content)
            print(f"✅ 下载成功")
    except Exception as e: print(f"单篇处理失败: {e}")

def main_batch_download(toc_url):
    save_dir = r"C:\Users\WangBin\Desktop\论文"
    if not os.path.exists(save_dir): os.makedirs(save_dir)

    target_columns = ["调制加工", "综述与专论"]
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}

    print(f"正在全页扫描目次: {toc_url}")
    res = requests.get(toc_url, headers=headers)
    res.encoding = 'utf-8'
    soup = BeautifulSoup(res.text, 'html.parser')

    # 核心修复逻辑：遍历全页所有 a 标签，手动匹配栏目名
    found_papers = 0
    all_a_tags = soup.find_all('a')
    
    for col_name in target_columns:
        print(f"\n--- 正在搜寻栏目: 【{col_name}】 ---")
        
        # 步骤1：找到作为“栏目标题”的那个链接
        column_anchor = None
        for a in all_a_tags:
            if col_name in a.get_text():
                # 排除那些带有 DOI 的链接本身
                if '/article/doi/' not in a.get('href', ''):
                    column_anchor = a
                    break
        
        if not column_anchor:
            print(f"未在页面中找到栏目文字: {col_name}")
            continue

        # 步骤2：定位该栏目所属的文章列表容器
        # 根据 HTML 结构，文章通常在栏目名标签后的第一个 table 或者是其所在的父容器内
        # 我们向上回溯 3 层寻找包含论文链接的容器
        container = None
        curr = column_anchor
        for _ in range(3):
            curr = curr.parent
            if curr.find('a', href=re.compile(r'/article/doi/')):
                container = curr
                break
        
        if container:
            # 步骤3：抓取容器内所有符合论文标题特征的链接
            links = container.find_all('a', href=re.compile(r'/article/doi/'))
            download_list = []
            for l in links:
                txt = l.get_text().strip()
                # 过滤掉辅助链接（摘要、PDF、DOI等）
                if len(txt) > 8 and not any(k in txt for k in ["摘要", "PDF", "DOI", "HTML"]):
                    paper_url = urljoin(toc_url, l['href'])
                    if paper_url not in download_list:
                        download_list.append(paper_url)
                        print(f"确认论文: {txt[:20]}...")

            # 步骤4：执行下载
            for url in download_list:
                get_paper_metadata_and_download(url, save_dir)
                found_papers += 1
        else:
            print(f"找到栏目标签但未发现关联论文列表")

    print(f"\n任务结束，共处理 {found_papers} 篇论文。")

if __name__ == "__main__":
    # 使用包含“综述与专论”的 2025年第3期 页面进行测试
    main_batch_download("http://www.zgyckx.com.cn/cn/article/2025/3")