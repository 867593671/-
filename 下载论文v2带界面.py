import tkinter as tk
from tkinter import messagebox
import requests
from bs4 import BeautifulSoup
import os
import re
import base64
import json

def is_chinese(string):
    """判断字符串是否包含中文"""
    return bool(re.search(r'[\u4e00-\u9fa5]', string))

def download_paper_v9(url):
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

        # --- 1. 提取所有作者（核心修改：增加中文过滤） ---
        all_authors_tags = soup.find_all('meta', {'name': 'citation_author'})
        # 只保留包含中文的名字，并去重
        all_authors_list = []
        for tag in all_authors_tags:
            name = tag['content'].strip()
            if is_chinese(name) and name not in all_authors_list:
                all_authors_list.append(name)
        
        first_author = all_authors_list[0] if all_authors_list else "未知一作"

        # --- 2. 提取通讯作者 ---
        cor_authors = []
        # 方案 A: 解密数据提取
        meta_data_match = re.search(r"var article_meta_data\s*=\s*'(.*?)';", html_content)
        if meta_data_match:
            try:
                encoded_data = meta_data_match.group(1)
                decoded_str = base64.b64decode(encoded_data).decode('utf-8')
                data_json = json.loads(decoded_str)
                authors_data = data_json.get('authors', [])
                for auth in authors_data:
                    if auth.get('corresper') is True or auth.get('correspondence') is True:
                        name = auth.get('authorNameCn', '').strip()
                        if name and is_chinese(name) and name not in cor_authors:
                            cor_authors.append(name)
            except:
                pass

        # 方案 B: 标签提取
        if not cor_authors:
            cor_tags = soup.find_all('a', class_='com-user')
            for tag in cor_tags:
                title_text = tag.get('title', '')
                if title_text:
                    name = re.split(r'[,，]', title_text)[0].strip()
                    if name and is_chinese(name) and name not in cor_authors:
                        cor_authors.append(name)

        # 方案 C: 如果是单作者且没识别出通讯，自动补全
        if not cor_authors and len(all_authors_list) == 1:
            cor_authors = [all_authors_list[0]]

        cor_author_str = "+".join(cor_authors) if cor_authors else "未知通讯"

        # --- 3. 提取其他信息 ---
        title = soup.find('meta', {'name': 'citation_title'})['content'] if soup.find('meta', {'name': 'citation_title'}) else "未知标题"
        journal = soup.find('meta', {'name': 'citation_journal_title'})['content'] if soup.find('meta', {'name': 'citation_journal_title'}) else "未知期刊"
        date_raw = soup.find('meta', {'name': 'citation_date'})['content'] if soup.find('meta', {'name': 'citation_date'}) else "0000-00"
        pub_date = date_raw[:7]

        pdf_tag = soup.find('meta', {'name': 'citation_pdf_url'})
        if not pdf_tag: raise Exception("未找到 PDF 地址")
        pdf_url = pdf_tag['content']

        # --- 4. 组装文件名（去重逻辑） ---
        # 如果通讯作者包含在第一作者里面（或者是同一个人），避免重复
        if first_author in cor_authors or first_author == cor_author_str:
            name_part = cor_author_str
        else:
            name_part = f"{first_author}+{cor_author_str}"

        filename = f"{name_part}+{title}+{journal}+{pub_date}.pdf"
        filename = re.sub(r'[\\/*?:"<>|]', "", filename)
        full_path = os.path.join(save_dir, filename)

        # 下载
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

# --- GUI 部分保持不变，只需修改调用函数名 ---
def on_download_button_click(entry, result_label):
    url = entry.get().strip()
    if not url:
        messagebox.showerror("错误", "请输入有效的论文网址！")
        return
    result_label.config(text="正在智能过滤并下载...", fg="blue")
    result_label.update_idletasks()
    result = download_paper_v9(url)
    if "成功" in result:
        result_label.config(text=result, fg="green")
    else:
        result_label.config(text=result, fg="red")

def create_gui():
    root = tk.Tk()
    root.title("论文下载工具 (中文过滤优化版)")
    root.geometry("700x300")
    tk.Label(root, text="请输入论文详情页网址", font=("微软雅黑", 14)).pack(pady=20)
    entry = tk.Entry(root, width=70, font=("微软雅黑", 11))
    entry.pack(pady=10)
    entry.focus_set()
    result_label = tk.Label(root, text="", font=("微软雅黑", 10), wraplength=650)
    result_label.pack(pady=20)
    tk.Button(root, text="开始下载", font=("微软雅黑", 12), bg="#0078d7", fg="white", 
              width=15, command=lambda: on_download_button_click(entry, result_label)).pack()
    root.bind('<Return>', lambda event: on_download_button_click(entry, result_label))
    root.mainloop()

if __name__ == "__main__":
    create_gui()