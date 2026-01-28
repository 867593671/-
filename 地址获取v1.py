import time
from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from urllib.parse import urljoin

def normalize_url(url):
    """
    URL 归一化处理：去除参数、统一路径格式
    """
    # 1. 去除查询参数 (如 ?viewType=citedby-info)
    url = url.split('?')[0]
    
    # 2. 统一路径格式：根据用户需求，去掉路径中的 /cn/ 使其变为标准格式
    # 将 http://.../cn/article/doi/... 转换为 http://.../article/doi/...
    if '/cn/article/doi/' in url:
        url = url.replace('/cn/article/doi/', '/article/doi/')
        
    return url

def scrape_clean_links(url):
    base_url = "http://www.zgyckx.com.cn"
    
    edge_options = Options()
    edge_options.add_argument("--headless")  # 无头模式
    edge_options.add_argument("--disable-gpu")
    edge_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Edg/122.0.0.0")

    driver = webdriver.Edge(options=edge_options)
    
    try:
        print(f"正在分析页面: {url}")
        driver.get(url)

        wait = WebDriverWait(driver, 20)
        target_sections = ["调制加工", "综述与专论"]
        final_results = {}

        for section_name in target_sections:
            print(f"正在处理栏目: {section_name}")
            try:
                # 1. 仅通过文字精准定位栏目标题
                xpath_header = f"//div[contains(@class, 'article-list-journalg') and contains(., '{section_name}')]"
                header_element = wait.until(EC.presence_of_element_located((By.XPATH, xpath_header)))
                
                # 2. 提取该标题之后的所有 DOI 链接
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

                # 3. 归一化与去重
                unique_links = []
                seen = set()
                
                for path in raw_paths:
                    full_url = urljoin(base_url, path)
                    clean_url = normalize_url(full_url)
                    
                    if clean_url not in seen:
                        unique_links.append(clean_url)
                        seen.add(clean_url)
                
                final_results[section_name] = unique_links

            except Exception:
                print(f"未能在页面中找到栏目: {section_name}")

        return final_results

    finally:
        driver.quit()

if __name__ == "__main__":
    url = "http://www.zgyckx.com.cn/cn/article/2022/5"
    data = scrape_clean_links(url)
    
    print("\n" + "="*50)
    print("修正后的提取结果汇总：")
    for section, links in data.items():
        if links:
            print(f"\n--- {section} ({len(links)}条) ---")
            for l in links:
                print(l)