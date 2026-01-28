import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import time
from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
import os
import re
import base64
import json
import queue
from datetime import datetime

class PaperDownloaderApp:
    def __init__(self, root):
        self.root = root
        self.root.title("期刊论文批量下载工具")
        self.root.geometry("800x700")
        
        # 设置样式
        style = ttk.Style()
        style.configure("Title.TLabel", font=("微软雅黑", 16, "bold"))
        style.configure("Subtitle.TLabel", font=("微软雅黑", 12))
        style.configure("TButton", font=("微软雅黑", 10))
        
        # 创建界面组件
        self.create_widgets()
        
        # 日志队列
        self.log_queue = queue.Queue()
        
        # 开始检查日志队列
        self.check_log_queue()
        
        # 防止重复触发的标志
        self.is_processing = False
    
    def create_widgets(self):
        # 标题
        title_label = ttk.Label(self.root, text="期刊论文批量下载工具", style="Title.TLabel")
        title_label.pack(pady=10)
        
        # 创建容器框架
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        # 第一部分：期刊页面设置
        page_frame = ttk.LabelFrame(main_frame, text="期刊页面设置", padding=10)
        page_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(page_frame, text="期刊页面地址：").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.url_entry = ttk.Entry(page_frame, width=60)
        self.url_entry.grid(row=0, column=1, sticky=tk.W+tk.E, padx=(5, 0), pady=5)
        self.url_entry.insert(0, "http://www.zgyckx.com.cn/cn/article/2022/5")
        
        # 绑定回车键到地址栏
        self.url_entry.bind('<Return>', self.on_url_entry_return)
        
        # 第二部分：关键词设置
        keyword_frame = ttk.LabelFrame(main_frame, text="搜索关键词设置", padding=10)
        keyword_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(keyword_frame, text="关键词（每行一个）：").grid(row=0, column=0, sticky=tk.NW, pady=5)
        self.keyword_text = tk.Text(keyword_frame, height=4, width=50)
        self.keyword_text.grid(row=0, column=1, sticky=tk.W+tk.E, padx=(5, 0), pady=5)
        self.keyword_text.insert("1.0", "调制加工\n综述与专论")
        
        # 第三部分：下载设置
        download_frame = ttk.LabelFrame(main_frame, text="下载设置", padding=10)
        download_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(download_frame, text="保存目录：").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.save_dir_entry = ttk.Entry(download_frame, width=50)
        self.save_dir_entry.grid(row=0, column=1, sticky=tk.W+tk.E, padx=(5, 0), pady=5)
        default_save_dir = r"C:\Users\WangBin\Desktop\中国烟草科学"
        self.save_dir_entry.insert(0, default_save_dir)
        
        ttk.Button(download_frame, text="浏览", command=self.browse_save_dir).grid(row=0, column=2, padx=(5, 0))
        
        # 第四部分：控制按钮
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.start_button = ttk.Button(button_frame, text="开始提取并下载", command=self.start_process)
        self.start_button.pack(side=tk.LEFT, padx=(0, 10))
        
        self.stop_button = ttk.Button(button_frame, text="停止", command=self.stop_process, state=tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT)
        
        # 第五部分：进度显示
        progress_frame = ttk.LabelFrame(main_frame, text="进度信息", padding=10)
        progress_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.progress_label = ttk.Label(progress_frame, text="准备就绪")
        self.progress_label.pack(anchor=tk.W)
        
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.pack(fill=tk.X, pady=(5, 0))
        
        # 第六部分：日志显示
        log_frame = ttk.LabelFrame(main_frame, text="日志输出", padding=10)
        log_frame.pack(fill=tk.BOTH, expand=True)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=15, width=70)
        self.log_text.pack(fill=tk.BOTH, expand=True)
        
        # 添加清除日志按钮
        ttk.Button(log_frame, text="清除日志", command=self.clear_log).pack(anchor=tk.E, pady=(5, 0))
        
        # 配置网格权重
        page_frame.columnconfigure(1, weight=1)
        keyword_frame.columnconfigure(1, weight=1)
        download_frame.columnconfigure(1, weight=1)
        
        # 在整个窗口也绑定回车键，方便用户操作
        self.root.bind('<Return>', self.on_global_return)
    
    def on_url_entry_return(self, event=None):
        """地址栏回车事件处理"""
        if not self.is_processing:
            self.start_process()
    
    def on_global_return(self, event=None):
        """全局回车事件处理"""
        # 检查焦点在哪个控件上
        focused_widget = self.root.focus_get()
        
        # 如果焦点在地址栏，调用地址栏的回车处理
        if focused_widget == self.url_entry:
            self.on_url_entry_return(event)
        # 如果焦点在保存目录输入框，开始处理
        elif focused_widget == self.save_dir_entry:
            if not self.is_processing:
                self.start_process()
        # 如果焦点在其他地方，检查是否可以开始处理
        elif not isinstance(focused_widget, tk.Text) and not self.is_processing:
            self.start_process()
    
    def browse_save_dir(self):
        from tkinter import filedialog
        directory = filedialog.askdirectory()
        if directory:
            self.save_dir_entry.delete(0, tk.END)
            self.save_dir_entry.insert(0, directory)
    
    def normalize_url(self, url):
        """URL 归一化处理：去除参数、统一路径格式"""
        url = url.split('?')[0]
        if '/cn/article/doi/' in url:
            url = url.replace('/cn/article/doi/', '/article/doi/')
        return url
    
    def scrape_clean_links(self, url, keywords):
        """提取指定关键词对应的论文链接"""
        base_url = "http://www.zgyckx.com.cn"
        
        edge_options = Options()
        edge_options.add_argument("--headless")
        edge_options.add_argument("--disable-gpu")
        edge_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Edg/122.0.0.0")
        
        driver = webdriver.Edge(options=edge_options)
        
        try:
            self.log_message(f"正在分析页面: {url}")
            driver.get(url)
            
            wait = WebDriverWait(driver, 20)
            final_results = {}
            
            for section_name in keywords:
                self.log_message(f"正在处理栏目: {section_name}")
                try:
                    xpath_header = f"//div[contains(@class, 'article-list-journalg') and contains(., '{section_name}')]"
                    header_element = wait.until(EC.presence_of_element_located((By.XPATH, xpath_header)))
                    
                    js_extract = """
                        var header = arguments[0];
                        var urls = [];
                        var sibling = header.nextElementSibling;
                        while (sibling) {
                            if (sibling.classList.contains('article-list-journalg')) break;
                            var aTags = sibling.querySelectorAll('a[href*="/article/doi/"]');
                            aTags.forEach(a => urls.push(a.getAttribute('href')));
                            sibling = sibling.nextElementSibling;
                        }
                        return urls;
                    """
                    raw_paths = driver.execute_script(js_extract, header_element)
                    
                    unique_links = []
                    seen = set()
                    
                    for path in raw_paths:
                        full_url = urljoin(base_url, path)
                        clean_url = self.normalize_url(full_url)
                        
                        if clean_url not in seen:
                            unique_links.append(clean_url)
                            seen.add(clean_url)
                    
                    final_results[section_name] = unique_links
                    self.log_message(f"栏目 '{section_name}' 找到 {len(unique_links)} 篇论文")
                    
                except Exception as e:
                    self.log_message(f"未能在页面中找到栏目: {section_name} - {str(e)}")
            
            return final_results
            
        finally:
            driver.quit()
    
    def is_chinese(self, string):
        """判断字符串是否包含中文"""
        return bool(re.search(r'[\u4e00-\u9fa5]', string))
    
    def get_pdf_url_for_ycxb(self, soup, url):
        """专门处理 ycxb.tobacco.org.cn 网站的PDF下载链接"""
        try:
            # 查找下载按钮
            pdf_button = soup.find('button', class_='btn pdf-btn')
            if pdf_button:
                # 提取onclick属性中的ID
                onclick_content = pdf_button.get('onclick', '')
                if onclick_content:
                    # 使用正则表达式提取ID
                    match = re.search(r"downloadpdf\('([^']+)'\)", onclick_content)
                    if match:
                        pdf_id = match.group(1)
                        # 构造PDF下载URL
                        base_url = '/'.join(url.split('/')[:3])  # 获取协议和域名部分
                        pdf_url = f"{base_url}/article/exportPdf?id={pdf_id}"
                        return pdf_url
        except Exception as e:
            self.log_message(f"提取ycxb网站PDF链接时出错: {str(e)}")
        
        return None
    
    def download_paper(self, url, save_dir):
        """下载单篇论文"""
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
            
            # 提取所有作者（中文过滤）
            all_authors_tags = soup.find_all('meta', {'name': 'citation_author'})
            all_authors_list = []
            for tag in all_authors_tags:
                name = tag['content'].strip()
                if self.is_chinese(name) and name not in all_authors_list:
                    all_authors_list.append(name)
            
            first_author = all_authors_list[0] if all_authors_list else "未知一作"
            
            # 提取通讯作者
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
                            if name and self.is_chinese(name) and name not in cor_authors:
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
                        if name and self.is_chinese(name) and name not in cor_authors:
                            cor_authors.append(name)
            
            # 方案 C: 单作者自动补全
            if not cor_authors and len(all_authors_list) == 1:
                cor_authors = [all_authors_list[0]]
            
            cor_author_str = "+".join(cor_authors) if cor_authors else "未知通讯"
            
            # 提取其他信息
            title = soup.find('meta', {'name': 'citation_title'})['content'] if soup.find('meta', {'name': 'citation_title'}) else "未知标题"
            journal = soup.find('meta', {'name': 'citation_journal_title'})['content'] if soup.find('meta', {'name': 'citation_journal_title'}) else "未知期刊"
            date_raw = soup.find('meta', {'name': 'citation_date'})['content'] if soup.find('meta', {'name': 'citation_date'}) else "0000-00"
            pub_date = date_raw[:7]
            
            # 检查是否是ycxb.tobacco.org.cn网站
            if 'ycxb.tobacco.org.cn' in url:
                pdf_url = self.get_pdf_url_for_ycxb(soup, url)
                if not pdf_url:
                    raise Exception("未找到 PDF 地址（ycxb网站）")
            else:
                # 原有网站的PDF地址提取
                pdf_tag = soup.find('meta', {'name': 'citation_pdf_url'})
                if not pdf_tag:
                    raise Exception("未找到 PDF 地址")
                pdf_url = pdf_tag['content']
            
            # 组装文件名
            if first_author in cor_authors or first_author == cor_author_str:
                name_part = cor_author_str
            else:
                name_part = f"{first_author}+{cor_author_str}"
            
            filename = f"{name_part}+{title}+{journal}+{pub_date}.pdf"
            filename = re.sub(r'[\\/*?:"<>|]', "", filename)
            full_path = os.path.join(save_dir, filename)
            
            # 下载PDF
            self.log_message(f"正在下载: {filename}")
            pdf_res = requests.get(pdf_url, headers=headers, stream=True)
            if pdf_res.status_code == 200:
                with open(full_path, 'wb') as f:
                    for chunk in pdf_res.iter_content(chunk_size=8192):
                        f.write(chunk)
                return True, filename, full_path
            else:
                raise Exception(f"下载失败 (Code: {pdf_res.status_code})")
        
        except Exception as e:
            return False, str(e), None
    
    def start_process(self, event=None):
        """开始处理过程"""
        # 防止重复触发
        if self.is_processing:
            self.log_message("⚠️ 正在处理中，请等待完成...")
            return
        
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showerror("错误", "请输入期刊页面地址！")
            return
        
        keywords_text = self.keyword_text.get("1.0", tk.END).strip()
        if not keywords_text:
            messagebox.showerror("错误", "请输入至少一个关键词！")
            return
        
        keywords = [k.strip() for k in keywords_text.split('\n') if k.strip()]
        
        save_dir = self.save_dir_entry.get().strip()
        if not save_dir:
            messagebox.showerror("错误", "请选择保存目录！")
            return
        
        # 设置处理标志
        self.is_processing = True
        
        # 禁用开始按钮，启用停止按钮
        self.start_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        
        # 清空日志
        self.clear_log()
        
        # 在新线程中执行
        self.stop_flag = False
        thread = threading.Thread(target=self.process_thread, args=(url, keywords, save_dir))
        thread.daemon = True
        thread.start()
    
    def process_thread(self, url, keywords, save_dir):
        """处理线程"""
        try:
            self.log_message("="*50)
            self.log_message(f"开始处理期刊页面: {url}")
            self.log_message(f"关键词: {', '.join(keywords)}")
            self.log_message(f"保存目录: {save_dir}")
            self.log_message("="*50)
            
            # 第一步：提取链接
            self.update_progress("正在提取论文链接...", 10)
            results = self.scrape_clean_links(url, keywords)
            
            # 统计总链接数
            total_links = 0
            for section, links in results.items():
                total_links += len(links)
                self.log_message(f"\n栏目 '{section}' 找到 {len(links)} 个链接:")
                for link in links:
                    self.log_message(f"  {link}")
            
            if total_links == 0:
                self.log_message("\n⚠️ 未找到任何论文链接！")
                self.update_progress("完成（无链接）", 100)
                return
            
            self.log_message(f"\n共找到 {total_links} 篇论文")
            self.log_message("="*50)
            self.log_message("开始下载论文...")
            
            # 第二步：下载论文
            downloaded = 0
            failed = 0
            
            for i, (section, links) in enumerate(results.items()):
                if self.stop_flag:
                    break
                    
                for j, link in enumerate(links):
                    if self.stop_flag:
                        break
                    
                    # 计算总体进度
                    total_progress = 30 + (i * len(links) + j) * 70 / total_links
                    self.update_progress(f"正在下载第 {downloaded+failed+1}/{total_links} 篇论文...", total_progress)
                    
                    self.log_message(f"\n[{downloaded+failed+1}/{total_links}] 下载: {link}")
                    success, message, filepath = self.download_paper(link, save_dir)
                    
                    if success:
                        downloaded += 1
                        self.log_message(f"✓ 下载成功: {message}")
                    else:
                        failed += 1
                        self.log_message(f"✗ 下载失败: {message}")
            
            # 完成
            self.update_progress("下载完成", 100)
            self.log_message("\n" + "="*50)
            self.log_message(f"下载完成！成功: {downloaded} 篇，失败: {failed} 篇")
            
            if downloaded > 0:
                self.log_message(f"论文已保存到: {save_dir}")
            
        except Exception as e:
            self.log_message(f"❌ 处理过程中发生错误: {str(e)}")
            self.update_progress("处理失败", 0)
        finally:
            # 恢复按钮状态和处理标志
            self.root.after(0, self.reset_buttons)
            self.is_processing = False
    
    def stop_process(self):
        """停止处理"""
        if not self.is_processing:
            return
            
        self.stop_flag = True
        self.log_message("\n⚠️ 用户请求停止...")
        self.update_progress("正在停止...", 0)
    
    def reset_buttons(self):
        """重置按钮状态"""
        self.start_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
    
    def update_progress(self, message, value):
        """更新进度信息"""
        self.root.after(0, lambda: self._update_progress_ui(message, value))
    
    def _update_progress_ui(self, message, value):
        """在UI线程中更新进度"""
        self.progress_label.config(text=message)
        self.progress_var.set(value)
    
    def log_message(self, message):
        """记录日志消息"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}\n"
        self.log_queue.put(log_entry)
    
    def check_log_queue(self):
        """检查并处理日志队列"""
        try:
            while True:
                log_entry = self.log_queue.get_nowait()
                self.log_text.insert(tk.END, log_entry)
                self.log_text.see(tk.END)
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self.check_log_queue)
    
    def clear_log(self):
        """清除日志"""
        self.log_text.delete(1.0, tk.END)

def main():
    root = tk.Tk()
    app = PaperDownloaderApp(root)
    
    # 添加提示信息
    print("提示：在地址栏输入地址后，按回车键即可开始下载！")
    
    root.mainloop()

if __name__ == "__main__":
    main()