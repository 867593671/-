import tkinter as tk
from tkinter import messagebox
import requests
from bs4 import BeautifulSoup
import os
import re
import base64
import json

def download_paper_v8(url):
    # 设置保存路径
    save_dir = r"C:\Users\WangBin\Desktop\论文"
    if not os.path.exists(save_dir):
        os.makedirs(save_dir)

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }

    try:
        response = requests.get(url, headers=headers)
        response.encoding = 'utf-8'
        
        if response.status_code != 200:
            raise Exception("网页请求失败")

        html_content = response.text
        soup = BeautifulSoup(html_content, 'html.parser')

        # --- 1. 提取所有作者（用于判断单作者情况） ---
        all_authors_tags = soup.find_all('meta', {'name': 'citation_author'})
        all_authors_list = [tag['content'].strip() for tag in all_authors_tags if tag.get('content')]
        first_author = all_authors_list[0] if all_authors_list else "未知一作"

        # --- 2. 核心逻辑：从加密元数据中提取通讯作者 ---
        cor_authors = []
        meta_data_match = re.search(r"var article_meta_data\s*=\s*'(.*?)';", html_content)
        if meta_data_match:
            try:
                encoded_data = meta_data_match.group(1)
                decoded_bytes = base64.b64decode(encoded_data)
                decoded_str = decoded_bytes.decode('utf-8')
                data_json = json.loads(decoded_str)
                
                authors_data = data_json.get('authors', [])
                for auth in authors_data:
                    if auth.get('corresper') is True or auth.get('correspondence') is True:
                        name = auth.get('authorNameCn', '').strip()
                        if name:
                            cor_authors.append(name)
            except Exception as decode_err:
                print(f"⚠️ 元数据解密失败: {decode_err}")

        # 备选方案：通过 a 标签 class="com-user" 提取
        if not cor_authors:
            cor_tags = soup.find_all('a', class_='com-user')
            for tag in cor_tags:
                title_text = tag.get('title', '')
                if title_text:
                    name = re.split(r'[,，]', title_text)[0].strip()
                    if name and name not in cor_authors:
                        cor_authors.append(name)

        # --- 新增逻辑：处理单作者情况 ---
        # 如果没找到通讯作者标识，且作者列表中只有一个人，则该人即是第一作者又是通讯作者
        if not cor_authors and len(all_authors_list) == 1:
            cor_authors = [all_authors_list[0]]

        # 格式化通讯作者字符串
        cor_author_str = "+".join(cor_authors) if cor_authors else "未知通讯"

        # --- 3. 提取其他信息 ---
        title_tag = soup.find('meta', {'name': 'citation_title'})
        title = title_tag['content'] if title_tag else "未知标题"

        journal_tag = soup.find('meta', {'name': 'citation_journal_title'})
        journal = journal_tag['content'] if journal_tag else "未知期刊"

        date_tag = soup.find('meta', {'name': 'citation_date'})
        pub_date = date_tag['content'][:7] if date_tag else "0000-00"

        pdf_tag = soup.find('meta', {'name': 'citation_pdf_url'})
        if not pdf_tag:
            raise Exception("未找到 PDF 地址")
        pdf_url = pdf_tag['content']

        # --- 4. 组装文件名逻辑优化 ---
        # 如果第一作者和通讯作者是同一个人，则不再重复显示
        if first_author == cor_author_str:
            name_part = first_author
        else:
            name_part = f"{first_author}+{cor_author_str}"

        filename = f"{name_part}+{title}+{journal}+{pub_date}.pdf"
        filename = re.sub(r'[\\/*?:"<>|]', "", filename)
        full_path = os.path.join(save_dir, filename)

        # 下载 PDF
        pdf_res = requests.get(pdf_url, headers=headers, stream=True)
        if pdf_res.status_code == 200:
            with open(full_path, 'wb') as f:
                for chunk in pdf_res.iter_content(chunk_size=8192):
                    f.write(chunk)
            return f"成功: {filename}"
        else:
            raise Exception(f"下载失败 (Code: {pdf_res.status_code})")
    
    except Exception as e:
        return f"错误: {e}"

def on_download_button_click(entry, result_label):
    url = entry.get().strip()
    if not url:
        messagebox.showerror("错误", "请输入有效的论文网址！")
        return
    result_label.config(text="正在分析并下载，请稍等...", fg="blue")
    result_label.update_idletasks()
    result = download_paper_v8(url)
    
    if "成功" in result:
        result_label.config(text=result, fg="green")
    else:
        result_label.config(text=result, fg="red")

def create_gui():
    root = tk.Tk()
    root.title("论文下载工具 (单作者智能识别版)")
    root.geometry("700x300")
    root.resizable(False, False)

    tk.Label(root, text="请输入论文详情页网址", font=("微软雅黑", 14)).pack(pady=20)

    entry = tk.Entry(root, width=70, font=("微软雅黑", 11))
    entry.pack(pady=10)
    # 让输入框默认获取焦点
    entry.focus_set()

    result_label = tk.Label(root, text="", font=("微软雅黑", 10), wraplength=650)
    result_label.pack(pady=20)

    download_button = tk.Button(root, text="开始下载", font=("微软雅黑", 12), bg="#0078d7", fg="white", 
                               width=15, command=lambda: on_download_button_click(entry, result_label))
    download_button.pack()

    # 回车触发
    root.bind('<Return>', lambda event: on_download_button_click(entry, result_label))

    root.mainloop()

if __name__ == "__main__":
    create_gui()