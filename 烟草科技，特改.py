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
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

class PaperDownloaderApp:
    def __init__(self, root):
        self.root = root
        self.root.title("期刊论文批量下载工具 - 烟草科技专用版")
        self.root.geometry("900x700")
        
        # 设置样式
        style = ttk.Style()
        style.configure("Title.TLabel", font=("微软雅黑", 16, "bold"))
        style.configure("Subtitle.TLabel", font=("微软雅黑", 12))
        style.configure("TButton", font=("微软雅黑", 10))
        
        # 年份和期数设置
        self.years = list(range(2000, 2026))  # 2000-2025年
        self.issues = list(range(1, 13))  # 1-12期（烟草科技是12期）
        
        # 创建界面组件
        self.create_widgets()
        
        # 日志队列
        self.log_queue = queue.Queue()
        
        # 开始检查日志队列
        self.check_log_queue()
        
        # 防止重复触发的标志
        self.is_processing = False
        
        # 批量下载任务列表
        self.batch_urls = []
        self.current_batch_index = 0
        
        # 重试配置
        self.max_retries = 3
        self.retry_delay = 5  # 秒
        
    def create_widgets(self):
        # 标题
        title_label = ttk.Label(self.root, text="期刊论文批量下载工具 - 烟草科技专用版", style="Title.TLabel")
        title_label.pack(pady=10)
        
        # 创建容器框架（分左右两栏：左侧放控件，右侧放日志）
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

        # 左侧主控件容器
        left_frame = ttk.Frame(main_frame)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 右侧日志容器，宽一些，垂直填充
        right_frame = ttk.Frame(main_frame)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=False)
        
        # 第一部分：基础地址设置
        base_url_frame = ttk.LabelFrame(left_frame, text="基础地址设置", padding=10)
        base_url_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(base_url_frame, text="基础地址：").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.base_url_entry = ttk.Entry(base_url_frame, width=70)
        self.base_url_entry.grid(row=0, column=1, sticky=tk.W+tk.E, padx=(5, 0), pady=5)
        self.base_url_entry.insert(0, "https://www.tobst.cn/cn/article")  # 修改为烟草科技网站
        
        # 绑定回车键到基础地址栏
        self.base_url_entry.bind('<Return>', self.on_base_url_return)
        
        # 第二部分：年份和期数选择
        year_issue_frame = ttk.LabelFrame(left_frame, text="年份和期数设置", padding=10)
        year_issue_frame.pack(fill=tk.X, pady=(0, 10))
        
        # 起始年份选择
        ttk.Label(year_issue_frame, text="起始年份：").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.start_year_combo = ttk.Combobox(year_issue_frame, values=self.years, width=10, state="readonly")
        self.start_year_combo.grid(row=0, column=1, sticky=tk.W, padx=(5, 0), pady=5)
        self.start_year_combo.set(2013)  # 设置为2013年
        
        # 结束年份选择
        ttk.Label(year_issue_frame, text="结束年份：").grid(row=0, column=2, sticky=tk.W, padx=(20, 0), pady=5)
        self.end_year_combo = ttk.Combobox(year_issue_frame, values=self.years, width=10, state="readonly")
        self.end_year_combo.grid(row=0, column=3, sticky=tk.W, padx=(5, 0), pady=5)
        self.end_year_combo.set(2007)  # 设置为2007年
        
        # 期数顺序选择（烟草科技是12期）
        ttk.Label(year_issue_frame, text="期数顺序：").grid(row=0, column=4, sticky=tk.W, padx=(20, 0), pady=5)
        self.issue_order_var = tk.StringVar(value="descending")
        ttk.Radiobutton(year_issue_frame, text="12→1", variable=self.issue_order_var, value="descending").grid(row=0, column=5, padx=(5, 0))
        ttk.Radiobutton(year_issue_frame, text="1→12", variable=self.issue_order_var, value="ascending").grid(row=0, column=6, padx=(5, 0))
        
        # 单个地址模式选择
        ttk.Label(year_issue_frame, text="模式：").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.mode_var = tk.StringVar(value="batch")
        ttk.Radiobutton(year_issue_frame, text="批量下载", variable=self.mode_var, value="batch", 
                       command=self.toggle_mode).grid(row=1, column=1, padx=(5, 0), sticky=tk.W)
        ttk.Radiobutton(year_issue_frame, text="单个地址", variable=self.mode_var, value="single",
                       command=self.toggle_mode).grid(row=1, column=2, padx=(5, 0), sticky=tk.W)
        
        # 单个地址输入框（默认隐藏）
        ttk.Label(year_issue_frame, text="单个地址：").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.single_url_entry = ttk.Entry(year_issue_frame, width=70)
        self.single_url_entry.grid(row=2, column=1, columnspan=6, sticky=tk.W+tk.E, padx=(5, 0), pady=5)
        self.single_url_entry.insert(0, "https://www.tobst.cn/cn/article/2013/12")  # 修改为烟草科技示例地址
        self.single_url_frame = year_issue_frame.grid_slaves(row=2)[0].master  # 获取父框架
        
        # 初始隐藏单个地址输入框
        #self.hide_single_url_frame()
        
        # 网络设置框架
        network_frame = ttk.LabelFrame(year_issue_frame, text="网络设置", padding=5)
        network_frame.grid(row=3, column=0, columnspan=7, sticky=tk.W+tk.E, pady=(10, 0))
        
        ttk.Label(network_frame, text="超时时间（秒）：").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.timeout_var = tk.StringVar(value="30")
        timeout_spinbox = ttk.Spinbox(network_frame, from_=10, to=120, width=8, textvariable=self.timeout_var)
        timeout_spinbox.grid(row=0, column=1, sticky=tk.W, padx=(5, 20))
        
        ttk.Label(network_frame, text="最大重试次数：").grid(row=0, column=2, sticky=tk.W, pady=2)
        self.retry_var = tk.StringVar(value="3")
        retry_spinbox = ttk.Spinbox(network_frame, from_=1, to=10, width=8, textvariable=self.retry_var)
        retry_spinbox.grid(row=0, column=3, sticky=tk.W, padx=(5, 0))
        
        # 第三部分：关键词设置
        keyword_frame = ttk.LabelFrame(left_frame, text="搜索关键词设置", padding=10)
        keyword_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(keyword_frame, text="关键词（每行一个）：").grid(row=0, column=0, sticky=tk.NW, pady=5)
        self.keyword_text = tk.Text(keyword_frame, height=4, width=50)
        self.keyword_text.grid(row=0, column=1, sticky=tk.W+tk.E, padx=(5, 0), pady=5)
        self.keyword_text.insert("1.0", "烟草工艺\n设备与仪器\n综述")  # 修改为烟草科技的栏目
        
        # 第四部分：下载设置
        download_frame = ttk.LabelFrame(left_frame, text="下载设置", padding=10)
        download_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(download_frame, text="保存目录：").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.save_dir_entry = ttk.Entry(download_frame, width=50)
        self.save_dir_entry.grid(row=0, column=1, sticky=tk.W+tk.E, padx=(5, 0), pady=5)
        default_save_dir = r"C:\Users\WangBin\Desktop\烟草科技"  # 修改为烟草科技目录
        self.save_dir_entry.insert(0, default_save_dir)
        
        ttk.Button(download_frame, text="浏览", command=self.browse_save_dir).grid(row=0, column=2, padx=(5, 0))
        
        # 第五部分：控制按钮
        button_frame = ttk.Frame(left_frame)
        button_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.start_button = ttk.Button(button_frame, text="开始提取并下载", command=self.start_process)
        self.start_button.pack(side=tk.LEFT, padx=(0, 10))
        
        self.stop_button = ttk.Button(button_frame, text="停止", command=self.stop_process, state=tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT)
        
        # 第六部分：进度显示
        progress_frame = ttk.LabelFrame(left_frame, text="进度信息", padding=10)
        progress_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.progress_label = ttk.Label(progress_frame, text="准备就绪")
        self.progress_label.pack(anchor=tk.W)
        
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.pack(fill=tk.X, pady=(5, 0))
        
        # 批量进度显示
        self.batch_progress_label = ttk.Label(progress_frame, text="")
        self.batch_progress_label.pack(anchor=tk.W, pady=(5, 0))
        
        # 第七部分：日志显示（右侧大区域）
        log_frame = ttk.LabelFrame(right_frame, text="日志输出", padding=10)
        log_frame.pack(fill=tk.BOTH, expand=True, ipadx=10, ipady=10)
        
        # 让日志区域宽一些并垂直填充
        self.log_text = scrolledtext.ScrolledText(log_frame, height=40, width=120)
        self.log_text.pack(fill=tk.BOTH, expand=True)
        
        # 添加清除日志按钮
        ttk.Button(log_frame, text="清除日志", command=self.clear_log).pack(anchor=tk.E, pady=(5, 0))
        
        # 配置网格权重（左侧主控件区域）
        base_url_frame.columnconfigure(1, weight=1)
        keyword_frame.columnconfigure(1, weight=1)
        download_frame.columnconfigure(1, weight=1)
        year_issue_frame.columnconfigure(6, weight=1)

        # 右侧日志容器扩展使其高度随窗口变化
        right_frame.columnconfigure(0, weight=1)
        right_frame.rowconfigure(0, weight=1)
        
        # 在整个窗口也绑定回车键，方便用户操作
        self.root.bind('<Return>', self.on_global_return)
    
    def toggle_mode(self):
        """切换下载模式"""
        if self.mode_var.get() == "single":
            self.show_single_url_frame()
        else:
            self.hide_single_url_frame()
    
    def show_single_url_frame(self):
        """显示单个地址输入框"""
        for widget in self.single_url_frame.grid_slaves():
            if int(widget.grid_info()["row"]) == 2:
                widget.grid()
    
    def hide_single_url_frame(self):
        """隐藏单个地址输入框"""
        for widget in self.single_url_frame.grid_slaves():
            if int(widget.grid_info()["row"]) == 2:
                widget.grid_remove()
    
    def on_base_url_return(self, event=None):
        """基础地址栏回车事件处理"""
        if not self.is_processing:
            self.start_process()
    
    def on_global_return(self, event=None):
        """全局回车事件处理"""
        # 检查焦点在哪个控件上
        focused_widget = self.root.focus_get()
        
        # 如果焦点在基础地址栏，调用回车处理
        if focused_widget == self.base_url_entry:
            self.on_base_url_return(event)
        # 如果焦点在保存目录输入框，开始处理
        elif focused_widget == self.save_dir_entry:
            if not self.is_processing:
                self.start_process()
        # 如果焦点在单个地址输入框
        elif focused_widget == self.single_url_entry:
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
    
    def generate_batch_urls(self):
        """生成批量下载的URL列表"""
        base_url = self.base_url_entry.get().strip().rstrip('/')
        start_year = int(self.start_year_combo.get())
        end_year = int(self.end_year_combo.get())
        
        # 确保起始年份大于结束年份
        if start_year < end_year:
            start_year, end_year = end_year, start_year
        
        issue_order = self.issue_order_var.get()
        if issue_order == "descending":
            issues = list(range(12, 0, -1))  # 12, 11, 10, ..., 1 (烟草科技是12期)
        else:
            issues = list(range(1, 13))  # 1, 2, 3, ..., 12 (烟草科技是12期)
        
        urls = []
        for year in range(start_year, end_year - 1, -1):
            for issue in issues:
                url = f"{base_url}/{year}/{issue}"
                urls.append(url)
        
        return urls
    
    def normalize_url(self, url):
        """URL 归一化处理：去除参数、统一路径格式"""
        url = url.split('?')[0]
        # 处理 doi 格式
        if '/cn/article/doi/' in url:
            url = url.replace('/cn/article/doi/', '/article/doi/')
        # 新增：处理 id 格式
        if '/cn/article/id/' in url:
            url = url.replace('/cn/article/id/', '/article/id/')
        return url
    
    def create_requests_session(self):
        """创建配置好的requests会话"""
        session = requests.Session()
        
        # 配置重试策略
        retry_strategy = Retry(
            total=int(self.retry_var.get()),
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS"]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        # 设置默认超时
        timeout = int(self.timeout_var.get())
        session.request = lambda method, url, **kwargs: requests.Session.request(
            self=session, 
            method=method, 
            url=url, 
            timeout=timeout,
            **kwargs
        )
        
        # 设置请求头
        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })
        
        return session
    
    def scrape_clean_links(self, url, keywords):
        """提取指定关键词对应的论文链接（修复版：支持 doi 和 id 两种链接格式）"""
        base_url = "https://www.tobst.cn"  # 修改为烟草科技网站
        
        edge_options = Options()
        edge_options.add_argument("--headless")
        edge_options.add_argument("--disable-gpu")
        edge_options.add_argument("--no-sandbox")
        edge_options.add_argument("--disable-dev-shm-usage")
        edge_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Edg/122.0.0.0")
        
        # 设置页面加载策略
        edge_options.page_load_strategy = 'eager'
        
        driver = webdriver.Edge(options=edge_options)
        
        try:
            # 设置页面加载超时
            driver.set_page_load_timeout(int(self.timeout_var.get()))
            
            self.log_message(f"正在分析页面: {url}")
            driver.get(url)
            
            wait = WebDriverWait(driver, int(self.timeout_var.get()))
            final_results = {}
            
            for section_name in keywords:
                self.log_message(f"正在处理栏目: {section_name}")
                try:
                    # 尝试多种可能的XPath表达式
                    xpath_expressions = [
                        f"//div[contains(@class, 'article-list-journalg') and contains(., '{section_name}')]",
                        f"//div[contains(text(), '{section_name}')]",
                        f"//*[contains(text(), '{section_name}')]"
                    ]
                    
                    header_element = None
                    for xpath in xpath_expressions:
                        try:
                            header_element = wait.until(EC.presence_of_element_located((By.XPATH, xpath)))
                            if header_element:
                                break
                        except:
                            continue
                    
                    if not header_element:
                        self.log_message(f"未找到栏目: {section_name}")
                        continue
                    
                    # 修改了此处的 JS 逻辑，同时查找 doi 和 id 格式的链接
                    js_extract = """
                        var header = arguments[0];
                        var urls = [];
                        var sibling = header.nextElementSibling;
                        var limit = 30; // 增加限制遍历的兄弟元素数量（因为栏目可能较大）
                        var count = 0;
                        
                        while (sibling && count < limit) {
                            if (sibling.classList && sibling.classList.contains('article-list-journalg')) break;
                            
                            // 修改：同时查找包含 /article/doi/ 和 /article/id/ 的链接
                            var aTags = sibling.querySelectorAll('a[href*="/article/doi/"], a[href*="/article/id/"]');
                            
                            for (var i = 0; i < aTags.length; i++) {
                                var href = aTags[i].getAttribute('href');
                                // 修改：双重校验
                                if (href && (href.includes('/article/doi/') || href.includes('/article/id/'))) {
                                    urls.push(href);
                                }
                            }
                            sibling = sibling.nextElementSibling;
                            count++;
                        }
                        return urls;
                    """
                    raw_paths = driver.execute_script(js_extract, header_element)
                    
                    unique_links = []
                    seen = set()
                    
                    for path in raw_paths:
                        if not path:
                            continue
                        full_url = urljoin(base_url, path)
                        clean_url = self.normalize_url(full_url)
                        
                        if clean_url not in seen:
                            unique_links.append(clean_url)
                            seen.add(clean_url)
                    
                    final_results[section_name] = unique_links
                    self.log_message(f"栏目 '{section_name}' 找到 {len(unique_links)} 篇论文")
                    
                except Exception as e:
                    self.log_message(f"处理栏目时出错 '{section_name}': {str(e)}")
                    continue
            
            return final_results
            
        except Exception as e:
            self.log_message(f"分析页面时发生错误: {str(e)}")
            return {}
        finally:
            try:
                driver.quit()
            except:
                pass
    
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
    
    def download_file_with_retry(self, url, filepath, session, max_retries=3):
        """下载文件，带有重试机制"""
        for attempt in range(max_retries):
            try:
                response = session.get(url, stream=True)
                if response.status_code == 200:
                    with open(filepath, 'wb') as f:
                        for chunk in response.iter_content(chunk_size=8192):
                            if chunk:
                                f.write(chunk)
                    return True
                else:
                    self.log_message(f"下载失败 (状态码: {response.status_code})，第{attempt+1}次尝试")
            except Exception as e:
                self.log_message(f"下载异常: {str(e)}，第{attempt+1}次尝试")
            
            if attempt < max_retries - 1:
                time.sleep(2)  # 等待2秒后重试
        
        return False
    
    def download_paper(self, url, save_dir):
        """下载单篇论文（采用全自动v1的命名规则：第一作者+通讯作者）"""
        if not os.path.exists(save_dir):
            os.makedirs(save_dir, exist_ok=True)
        
        try:
            # 创建会话
            session = self.create_requests_session()
            
            # 获取页面内容
            response = session.get(url)
            response.encoding = 'utf-8'
            if response.status_code != 200:
                raise Exception(f"网页请求失败，状态码: {response.status_code}")
            
            html_content = response.text
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # 提取所有作者（中文过滤）
            all_authors_tags = soup.find_all('meta', {'name': 'citation_author'})
            all_authors_list = []
            for tag in all_authors_tags:
                name = tag.get('content', '').strip()
                if name and self.is_chinese(name) and name not in all_authors_list:
                    all_authors_list.append(name)
            
            first_author = all_authors_list[0] if all_authors_list else "未知一作"
            
            # 提取通讯作者
            cor_authors = []
            # 方案 A: 解密数据提取（烟草科技网站可能没有这个，但保留）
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
                except Exception as e:
                    pass  # 烟草科技网站可能没有这个数据，静默失败
            
            # 方案 B: 标签提取
            if not cor_authors:
                cor_tags = soup.find_all('a', class_='com-user')
                for tag in cor_tags:
                    title_text = tag.get('title', '')
                    if title_text:
                        name = re.split(r'[,，]', title_text)[0].strip()
                        if name and self.is_chinese(name) and name not in cor_authors:
                            cor_authors.append(name)
            
            # 方案 C: 查找带有通讯作者标记的元素
            if not cor_authors:
                cor_elements = soup.find_all(lambda tag: tag.name in ['span', 'div', 'p'] and 
                                            '通讯作者' in tag.get_text())
                for elem in cor_elements:
                    text = elem.get_text()
                    # 尝试从文本中提取作者名
                    name_match = re.search(r'[\u4e00-\u9fa5]{2,4}', text)
                    if name_match:
                        name = name_match.group()
                        if name and self.is_chinese(name) and name not in cor_authors:
                            cor_authors.append(name)
            
            # 方案 D: 单作者自动补全
            if not cor_authors and len(all_authors_list) == 1:
                cor_authors = [all_authors_list[0]]
            
            # 方案 E: 如果没有通讯作者，使用第一作者
            if not cor_authors:
                cor_authors = [first_author]
            
            cor_author_str = "+".join(cor_authors) if cor_authors else "未知通讯"
            
            # 提取其他信息
            title_tag = soup.find('meta', {'name': 'citation_title'})
            title = title_tag['content'] if title_tag else "未知标题"
            
            journal_tag = soup.find('meta', {'name': 'citation_journal_title'})
            journal = journal_tag['content'] if journal_tag else "未知期刊"
            
            date_tag = soup.find('meta', {'name': 'citation_date'})
            date_raw = date_tag['content'] if date_tag else "0000-00"
            pub_date = date_raw[:7]
            
            # PDF 链接获取逻辑 (保留对 ycxb 的特殊支持)
            if 'ycxb.tobacco.org.cn' in url:
                pdf_url = self.get_pdf_url_for_ycxb(soup, url)
                if not pdf_url:
                    raise Exception("未找到 PDF 地址（ycxb网站）")
            else:
                pdf_tag = soup.find('meta', {'name': 'citation_pdf_url'})
                if not pdf_tag:
                    pdf_links = soup.find_all('a', href=re.compile(r'\.pdf$'))
                    pdf_url = urljoin(url, pdf_links[0]['href']) if pdf_links else None
                    if not pdf_url: raise Exception("未找到 PDF 地址")
                else:
                    pdf_url = pdf_tag['content']
            
            # 组装文件名（全自动v1规则）
            if first_author in cor_authors or first_author == cor_author_str:
                name_part = cor_author_str
            else:
                name_part = f"{first_author}+{cor_author_str}"
            
            filename = f"{name_part}+{title}+{journal}+{pub_date}.pdf"
            
            # 清理非法字符
            filename = re.sub(r'[\\/*?:"<>|]', "", filename)
            
            # 限制文件名长度
            if len(filename) > 200:
                filename = filename[:200] + ".pdf"
            
            full_path = os.path.join(save_dir, filename)
            
            # 检查文件是否已存在
            if os.path.exists(full_path):
                self.log_message(f"文件已存在，跳过: {filename}")
                return True, filename, full_path
            
            # 下载PDF
            self.log_message(f"正在下载: {filename}")
            success = self.download_file_with_retry(pdf_url, full_path, session, max_retries=int(self.retry_var.get()))
            
            if success:
                return True, filename, full_path
            else:
                raise Exception(f"下载失败")
        
        except Exception as e:
            error_msg = str(e)
            # 简化错误信息
            if "HTTPConnectionPool" in error_msg:
                error_msg = "网络连接超时或失败，请检查网络设置"
            elif "timed out" in error_msg.lower():
                error_msg = "请求超时，请尝试增加超时时间"
            return False, error_msg, None
    
    def start_process(self, event=None):
        """开始处理过程"""
        # 防止重复触发
        if self.is_processing:
            self.log_message("⚠️ 正在处理中，请等待完成...")
            return
        
        mode = self.mode_var.get()
        
        if mode == "batch":
            base_url = self.base_url_entry.get().strip()
            if not base_url:
                messagebox.showerror("错误", "请输入基础地址！")
                return
            
            start_year = self.start_year_combo.get()
            end_year = self.end_year_combo.get()
            if not start_year or not end_year:
                messagebox.showerror("错误", "请选择起始和结束年份！")
                return
        else:
            url = self.single_url_entry.get().strip()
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
        
        # 更新重试配置
        self.max_retries = int(self.retry_var.get())
        
        # 设置处理标志
        self.is_processing = True
        
        # 禁用开始按钮，启用停止按钮
        self.start_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        
        # 清空日志
        self.clear_log()
        
        # 在新线程中执行
        self.stop_flag = False
        thread = threading.Thread(target=self.process_thread, args=(mode, keywords, save_dir))
        thread.daemon = True
        thread.start()
    
    def process_thread(self, mode, keywords, save_dir):
        """处理线程"""
        try:
            self.log_message("="*50)
            self.log_message("开始处理...")
            self.log_message(f"网络设置 - 超时: {self.timeout_var.get()}秒, 重试: {self.retry_var.get()}次")
            self.log_message("="*50)
            
            if mode == "batch":
                # 批量下载模式
                self.batch_urls = self.generate_batch_urls()
                total_batch = len(self.batch_urls)
                
                self.log_message(f"批量下载模式")
                self.log_message(f"基础地址: {self.base_url_entry.get()}")
                self.log_message(f"年份范围: {self.start_year_combo.get()} → {self.end_year_combo.get()}")
                self.log_message(f"期数顺序: {'12→1' if self.issue_order_var.get() == 'descending' else '1→12'}")
                self.log_message(f"关键词: {', '.join(keywords)}")
                self.log_message(f"保存目录: {save_dir}")
                self.log_message(f"总共 {total_batch} 个期刊页面需要处理")
                self.log_message("="*50)
                
                downloaded_total = 0
                failed_total = 0
                
                for i, url in enumerate(self.batch_urls):
                    if self.stop_flag:
                        self.log_message("用户停止处理")
                        break
                    
                    # 更新批量进度
                    batch_progress = (i / total_batch) * 100
                    self.update_batch_progress(f"正在处理第 {i+1}/{total_batch} 个页面: {url}", batch_progress)
                    
                    self.log_message(f"\n[页面 {i+1}/{total_batch}] {url}")
                    self.log_message("-"*40)
                    
                    # 处理单个页面
                    downloaded, failed = self.process_single_page(url, keywords, save_dir, i, total_batch)
                    downloaded_total += downloaded
                    failed_total += failed
                    
                    # 页面间延迟，避免请求过于频繁
                    time.sleep(1)
                
                # 完成
                self.update_progress("批量下载完成", 100)
                self.log_message("\n" + "="*50)
                self.log_message(f"批量下载完成！")
                self.log_message(f"总共处理 {total_batch} 个期刊页面")
                self.log_message(f"成功下载: {downloaded_total} 篇，失败: {failed_total} 篇")
                
                if downloaded_total > 0:
                    self.log_message(f"论文已保存到: {save_dir}")
                
            else:
                # 单个地址模式
                url = self.single_url_entry.get().strip()
                self.log_message(f"单个地址模式")
                self.log_message(f"期刊页面地址: {url}")
                self.log_message(f"关键词: {', '.join(keywords)}")
                self.log_message(f"保存目录: {save_dir}")
                self.log_message("="*50)
                
                # 处理单个页面
                downloaded, failed = self.process_single_page(url, keywords, save_dir, 0, 1)
                
                # 完成
                self.update_progress("下载完成", 100)
                self.log_message("\n" + "="*50)
                self.log_message(f"下载完成！成功: {downloaded} 篇，失败: {failed} 篇")
                
                if downloaded > 0:
                    self.log_message(f"论文已保存到: {save_dir}")
            
        except Exception as e:
            error_msg = str(e)
            self.log_message(f"❌ 处理过程中发生错误: {error_msg}")
            self.update_progress("处理失败", 0)
        finally:
            # 恢复按钮状态和处理标志
            self.root.after(0, self.reset_buttons)
            self.is_processing = False
            self.current_batch_index = 0
            self.batch_urls = []
    
    def process_single_page(self, url, keywords, save_dir, page_index, total_pages):
        """处理单个期刊页面"""
        try:
            # 第一步：提取链接
            self.update_progress(f"正在提取论文链接...", (page_index/total_pages)*100 + 10)
            
            # 尝试多次提取链接
            max_extract_attempts = 1
            results = {}
            
            for attempt in range(max_extract_attempts):
                try:
                    results = self.scrape_clean_links(url, keywords)
                    if results:
                        break
                    else:
                        self.log_message(f"第{attempt+1}次提取链接失败，重试...")
                        time.sleep(2)
                except Exception as e:
                    self.log_message(f"提取链接时出错 (尝试{attempt+1}): {str(e)}")
                    if attempt < max_extract_attempts - 1:
                        time.sleep(3)
            
            if not results:
                self.log_message("⚠️ 未找到任何论文链接！")
                return 0, 0
            
            # 统计总链接数
            total_links = 0
            for section, links in results.items():
                total_links += len(links)
                self.log_message(f"栏目 '{section}' 找到 {len(links)} 篇论文")
            
            self.log_message(f"共找到 {total_links} 篇论文")
            
            # 第二步：下载论文
            downloaded = 0
            failed = 0
            
            link_count = 0
            for section, links in results.items():
                if self.stop_flag:
                    break
                    
                for link in links:
                    if self.stop_flag:
                        break
                    
                    link_count += 1
                    # 计算总体进度
                    page_progress = (page_index / total_pages) * 100
                    link_progress = (link_count / total_links) * 30  # 论文下载占30%的进度
                    total_progress = page_progress + link_progress
                    self.update_progress(f"正在下载第 {link_count}/{total_links} 篇论文...", total_progress)
                    
                    self.log_message(f"\n[{link_count}/{total_links}] 下载: {link}")
                    
                    # 下载论文
                    success, message, filepath = self.download_paper(link, save_dir)
                    
                    if success:
                        downloaded += 1
                        self.log_message(f"✓ 下载成功: {message}")
                    else:
                        failed += 1
                        self.log_message(f"✗ 下载失败: {message}")
                    
                    # 论文间延迟，避免请求过于频繁
                    time.sleep(0.5)
            
            return downloaded, failed
            
        except Exception as e:
            error_msg = str(e)
            self.log_message(f"❌ 处理页面时发生错误: {error_msg}")
            return 0, 0
    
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
    
    def update_batch_progress(self, message, value):
        """更新批量进度信息"""
        self.root.after(0, lambda: self._update_batch_progress_ui(message, value))
    
    def _update_progress_ui(self, message, value):
        """在UI线程中更新进度"""
        self.progress_label.config(text=message)
        self.progress_var.set(value)
    
    def _update_batch_progress_ui(self, message, value):
        """在UI线程中更新批量进度"""
        self.batch_progress_label.config(text=message)
    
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