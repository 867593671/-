import requests
from bs4 import BeautifulSoup
import os
import re
import base64
import json

def download_paper_v7(url):
    # 1. 设置保存路径
    save_dir = r"C:\Users\WangBin\Desktop\论文"
    if not os.path.exists(save_dir):
        os.makedirs(save_dir)

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }

    try:
        print(f"正在深度解析网页: {url}")
        response = requests.get(url, headers=headers)
        response.encoding = 'utf-8'
        
        if response.status_code != 200:
            print("❌ 网页请求失败")
            return

        html_content = response.text
        soup = BeautifulSoup(html_content, 'html.parser')

        # --- 2. 核心逻辑：从加密元数据中提取通讯作者 ---
        cor_authors = []
        
        # 搜索 script 标签中的加密变量 article_meta_data
        meta_data_match = re.search(r"var article_meta_data\s*=\s*'(.*?)';", html_content)
        if meta_data_match:
            try:
                # Base64 解码并转为 JSON
                encoded_data = meta_data_match.group(1)
                decoded_bytes = base64.b64decode(encoded_data)
                decoded_str = decoded_bytes.decode('utf-8')
                data_json = json.loads(decoded_str)
                
                # 在作者列表中寻找 corresper 为 true 的人
                authors = data_json.get('authors', [])
                for auth in authors:
                    # 检查是否为通讯作者 (对应字段通常为 corresper 或 correspondence)
                    if auth.get('corresper') is True or auth.get('correspondence') is True:
                        name = auth.get('authorNameCn', '').strip()
                        if name:
                            cor_authors.append(name)
            except Exception as decode_err:
                print(f"⚠️ 元数据解密失败，尝试备用方案: {decode_err}")

        # 备用方案：如果解密失败，继续尝试在 HTML 中寻找（以防某些页面是静态的）
        if not cor_authors:
            cor_tags = soup.find_all('a', class_='com-user')
            for tag in cor_tags:
                title_text = tag.get('title', '')
                if title_text:
                    name = re.split(r'[,，]', title_text)[0].strip()
                    if name and name not in cor_authors:
                        cor_authors.append(name)

        # 最终合并通讯作者
        cor_author_str = "+".join(cor_authors) if cor_authors else "未知通讯"

        # --- 3. 提取其他基本信息 ---
        # 提取第一作者
        first_author_tag = soup.find('meta', {'name': 'citation_author'})
        first_author = first_author_tag['content'] if first_author_tag else "未知一作"

        # 提取论文标题
        title_tag = soup.find('meta', {'name': 'citation_title'})
        title = title_tag['content'] if title_tag else "未知标题"

        # 提取期刊
        journal_tag = soup.find('meta', {'name': 'citation_journal_title'})
        journal = journal_tag['content'] if journal_tag else "未知期刊"

        # 提取日期
        date_tag = soup.find('meta', {'name': 'citation_date'})
        pub_date = date_tag['content'][:7] if date_tag else "0000-00"

        # 提取下载地址
        pdf_tag = soup.find('meta', {'name': 'citation_pdf_url'})
        if not pdf_tag:
            print("❌ 未找到 PDF 地址")
            return
        pdf_url = pdf_tag['content']

        # --- 4. 生成文件名并下载 ---
        filename = f"{first_author}+{cor_author_str}+{title}+{journal}+{pub_date}.pdf"
        filename = re.sub(r'[\\/*?:"<>|]', "", filename)
        full_path = os.path.join(save_dir, filename)

        print(f"✅ 识别成功！")
        print(f"   一作: {first_author} | 通讯: {cor_author_str}")
        print(f"   文件名: {filename}")
        
        pdf_res = requests.get(pdf_url, headers=headers, stream=True)
        if pdf_res.status_code == 200:
            with open(full_path, 'wb') as f:
                for chunk in pdf_res.iter_content(chunk_size=8192):
                    f.write(chunk)
            print(f"🚀 下载完成！")
        else:
            print(f"❌ 下载失败 (Code: {pdf_res.status_code})")

    except Exception as e:
        print(f"❌ 程序错误: {e}")

if __name__ == "__main__":
    test_url = "http://www.zgyckx.com.cn/article/doi/10.13496/j.issn.1007-5119.2025.03.015"
    download_paper_v7(test_url)