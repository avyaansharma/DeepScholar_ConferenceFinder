import time
import os
import re
import pickle
import sys
import argparse
import traceback
import requests
import urllib3
from urllib.parse import urlparse, urljoin

# Selenium Imports
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager

# Disable SSL warnings for requests-based downloads
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ==========================================
# 🔐 USER CONFIGURATION
# ==========================================
DTU_EMAIL = "dtu_email" 
DTU_PASSWORD = "dtu_password"      
DOWNLOAD_DIR = r"target_directory"  # e.g. r"C:\Downloads\Papers"
COOKIE_FILE = "dtu_cookies_selenium.pkl"

# Tip: you can set your RemoteXS ID here to help reuse sessions and reduce repeated logins.
# Example: REMOTEXS_ID = "your_remotexs_id"  # optional — used to simplify automatic downloads
# If set, this can reduce the hassle of logging in again and again.

if not os.path.exists(DOWNLOAD_DIR):
    os.makedirs(DOWNLOAD_DIR)

# ==========================================

class UniversalDownloaderCLI:
    def __init__(self):
        self.DOWNLOAD_DIR = DOWNLOAD_DIR
        self.log("INFO", f"Initializing Headless browser... (Saving to: {self.DOWNLOAD_DIR})")
        
        self.options = webdriver.ChromeOptions()
        
        # --- HEADLESS SETTINGS ---
        self.options.add_argument("--headless=new") # modern headless mode
        self.options.add_argument("--disable-gpu")
        self.options.add_argument("--no-sandbox")
        self.options.add_argument("--disable-dev-shm-usage")
        self.options.add_argument("--window-size=1920,1080")
        self.options.add_argument("--disable-extensions")
        self.options.add_argument("--dns-prefetch-disable")
        self.options.add_argument("--silent")
        self.options.add_argument("--log-level=3")
        
        # --- STEALTH SETTINGS (CRITICAL) ---
        self.options.add_experimental_option("excludeSwitches", ["enable-automation"])
        self.options.add_experimental_option('useAutomationExtension', False)
        self.options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")
        self.options.add_argument("--disable-blink-features=AutomationControlled") 
        
        # --- DOWNLOAD PREFS ---
        prefs = {
            "download.default_directory": self.DOWNLOAD_DIR,
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "plugins.always_open_pdf_externally": True,
            "profile.default_content_settings.popups": 0,
            "profile.content_settings.exceptions.automatic_downloads.*.setting": 1
        }
        self.options.add_experimental_option("prefs", prefs)

        try:
            self.service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=self.service, options=self.options)
            
            # Advanced Stealth Patch
            self.driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
                "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
            })
            
            # Set timeout
            self.driver.set_page_load_timeout(45)
        except Exception as e:
            self.log("ERR", f"Browser startup failed: {e}")
            traceback.print_exc()
            sys.exit(1)

    def log(self, tag, message):
        """Clean logging for PowerShell compatibility"""
        prefixes = {
            "INFO":  "[INFO ]",
            "OK":    "[OK   ]",
            "WARN":  "[WARN ]",
            "ERR":   "[ERR  ]",
            "STRAT": "[STRAT]",
            "AUTH":  "[AUTH ]"
        }
        print(f"{prefixes.get(tag, '[INFO ]')} {message}")

    # --- SESSION MANAGEMENT ---
    def save_cookies(self):
        try:
            with open(COOKIE_FILE, "wb") as file:
                pickle.dump(self.driver.get_cookies(), file)
            self.log("OK", "Cookies saved.")
        except Exception as e:
            self.log("WARN", f"Failed to save cookies: {e}")

    def load_cookies(self, domain):
        if not os.path.exists(COOKIE_FILE): return False
        try:
            self.driver.get(domain)
            with open(COOKIE_FILE, "rb") as file:
                cookies = pickle.load(file)
                for cookie in cookies:
                    if "dtulibrary" in cookie.get("domain", "") or "remotexs" in cookie.get("domain", ""):
                        try: self.driver.add_cookie(cookie)
                        except: pass
            return True
        except: return False

    # --- LOGIN ---
    def login_to_dtu(self, target_url):
        # Try cookie restore first
        if self.load_cookies("https://dtulibrary.remotexs.in"):
            self.driver.get(target_url)
            try:
                # Wait to see if we stayed on targeted page or got sent to login
                WebDriverWait(self.driver, 10).until(lambda d: "user/login" not in d.current_url)
                self.log("OK", "Session restored from cookies.")
                return True
            except: pass

        self.log("AUTH", "Logging into RemoteXS...")
        try:
            self.driver.get("https://dtulibrary.remotexs.in/user/login")
            
            # Wait for login form
            wait = WebDriverWait(self.driver, 20)
            pwd_field = wait.until(EC.presence_of_element_located((By.XPATH, "//input[@type='password']")))
            email_field = wait.until(EC.presence_of_element_located((By.XPATH, "//input[@type='email' or @name='mail' or @id='edit-name']")))
            
            email_field.clear()
            email_field.send_keys(DTU_EMAIL)
            pwd_field.clear()
            pwd_field.send_keys(DTU_PASSWORD)
            pwd_field.send_keys(Keys.RETURN)

            # Wait for redirect (successful login)
            wait.until(lambda d: "user/login" not in d.current_url)
            
            # Check for error messages
            if "Incorrect" in self.driver.page_source or "invalid" in self.driver.page_source.lower():
                self.log("ERR", "Login rejected by server.")
                return False
                
            self.log("OK", "Login Successful.")
            self.save_cookies()
            return True
        except Exception as e:
            self.log("ERR", f"Login failed: {e}")
            return False

    # --- DOWNLOAD ENGINE ---
    def download_with_requests(self, pdf_url):
        """Standard requests download for cases where browser doesn't trigger auto-save"""
        self.log("INFO", f"Transferring to stream engine: {pdf_url}")
        try:
            session = requests.Session()
            for cookie in self.driver.get_cookies():
                session.cookies.set(cookie['name'], cookie['value'])
            
            headers = {
                "User-Agent": self.driver.execute_script("return navigator.userAgent;"), 
                "Referer": self.driver.current_url,
                "Accept": "application/pdf,application/x-download,*/*"
            }
            res = session.get(pdf_url, headers=headers, stream=True, verify=False, timeout=60)
            
            if res.status_code == 200:
                filename = pdf_url.split("/")[-1].split("?")[0]
                if "arnumber" in pdf_url: 
                    match = re.search(r'arnumber=(\d+)', pdf_url)
                    if match: filename = f"IEEE_{match.group(1)}.pdf"
                
                if not filename.lower().endswith(".pdf"): filename += ".pdf"
                
                # Sanitize filename
                filename = re.sub(r'[\\/*?:"<>|]', "", filename)
                if len(filename) < 5: filename = f"download_{int(time.time())}.pdf"
                
                save_path = os.path.join(self.DOWNLOAD_DIR, filename)
                
                with open(save_path, 'wb') as f:
                    for chunk in res.iter_content(chunk_size=16384): f.write(chunk)
                
                if os.path.exists(save_path) and os.path.getsize(save_path) > 2000:
                    self.log("OK", f"Downloaded: {filename}")
                    return True
                else: 
                    self.log("WARN", "File too small or missing, possibly an error page.")
                    if os.path.exists(save_path): os.remove(save_path)
            else:
                self.log("ERR", f"HTTP {res.status_code} returned for PDF request.")
        except Exception as e: 
            self.log("ERR", f"Stream download error: {e}")
        return False

    # --- STRATEGIES ---
    def strategy_meta_tags(self):
        self.log("INFO", "Checking Meta Tags...")
        tags = ["citation_pdf_url", "DC.identifier", "eprints.document_url"]
        for tag in tags:
            try:
                meta = self.driver.find_element(By.CSS_SELECTOR, f"meta[name='{tag}']")
                url = meta.get_attribute("content")
                if url:
                    if not url.startswith("http"):
                        url = urljoin(self.driver.current_url, url)
                    self.log("STRAT", f"Found Meta PDF: {tag}")
                    if self.download_with_requests(url): return True
            except: continue
        return False

    def strategy_visual_search(self):
        self.log("INFO", "Visual Keyword Search...")
        keywords = ["Download PDF", "View PDF", "PDF Full Text", "Download Full Text", "Full Text Original"]
        for key in keywords:
            try:
                elements = self.driver.find_elements(By.XPATH, f"//a[contains(text(), '{key}')] | //button[contains(., '{key}')]")
                for el in elements:
                    if el.is_displayed():
                        href = el.get_attribute("href")
                        if href: 
                            self.log("STRAT", f"Clicking link with text: '{key}'")
                            if self.download_with_requests(href): return True
                        else:
                            # Try clicking if no href
                            self.log("STRAT", f"Trying click on element with text: '{key}'")
                            el.click()
                            time.sleep(5) # Wait for potential download/redirect
            except: continue
        return False

    def strategy_ieee(self):
        if "ieeexplore" in self.driver.current_url:
            self.log("STRAT", "Applying IEEE specialized pattern...")
            
            # Check for arnumber in URL
            match = re.search(r'document/(\d+)', self.driver.current_url) or re.search(r'arnumber=(\d+)', self.driver.current_url)
            if match:
                arnumber = match.group(1)
                # Try direct PDF stamp URL
                direct = f"https://ieeexplore.ieee.org/stamp/stamp.jsp?tp=&arnumber={arnumber}"
                if self.download_with_requests(direct): return True
                
            try:
                # Look for the stamp iframe
                iframes = self.driver.find_elements(By.TAG_NAME, "iframe")
                for iframe in iframes:
                    src = iframe.get_attribute("src")
                    if src and ("stampPDF" in src or ".pdf" in src):
                        return self.download_with_requests(src)
            except: pass
        return False

    def process_paper(self, url):
        self.log("INFO", f"Navigating to: {url}")
        try:
            self.driver.get(url)
            time.sleep(5) # Wait for initial JS
        except Exception as e:
            self.log("ERR", f"Navigation failed: {e}")
            return

        self.log("INFO", "--- Phase 1: Direct Access ---")
        try:
            if self.strategy_ieee(): return
            if self.strategy_meta_tags(): return
            if self.strategy_visual_search(): return
        except Exception as e:
            self.log("WARN", f"Strategy error in Phase 1: {e}")

        self.log("INFO", "--- Phase 2: RemoteXS Proxy Access ---")
        try:
            parsed = urlparse(url)
            # Avoid double proxying
            if "remotexs.in" in parsed.netloc:
                proxied_url = url
            else:
                proxied_url = f"https://{parsed.netloc.replace('.', '-')}.dtulibrary.remotexs.in{parsed.path}"
                if parsed.query: proxied_url += f"?{parsed.query}"
            
            if self.login_to_dtu(proxied_url):
                self.driver.get(proxied_url)
                time.sleep(8) # Proxy takes longer
                
                if self.strategy_ieee(): return
                if self.strategy_meta_tags(): return
                if self.strategy_visual_search(): return
        except Exception as e:
            self.log("ERR", f"Phase 2 processing failed: {e}")
            traceback.print_exc()
            
        self.log("ERR", "All strategies failed for this URL.")

    def close(self):
        self.log("OK", "Shutting down...")
        try:
            self.driver.quit()
        except: pass

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Headless Paper Downloader CLI")
    parser.add_argument("url", nargs="?", help="The URL of the paper to download")
    args = parser.parse_args()

    print("=" * 60)
    print("      🌐 HEADLESS PAPER DOWNLOADER CLI v3.3")
    print("=" * 60)
    
    target_url = args.url
    if not target_url:
        print("\n[IMPORTANT] Paste the URL and press ENTER.")
        print("[TIP] If you get errors like 'The AT command...', your clipboard might have extra text.")
        try:
            target_input = input("\nPaste paper URL here: ").strip()
            # Wait a split second to allow terminal buffer to settle
            time.sleep(0.5) 
            
            # Extract URL if it's mixed with other text or multiple lines
            match = re.search(r'https?://[^\s<>"]+', target_input)
            if match:
                target_url = match.group(0)
                print(f"[INFO ] Targeted URL: {target_url}")
            else:
                print("[ERR  ] No valid URL found in your paste.")
                sys.exit(1)
        except EOFError:
            print("[ERR  ] Terminal input closed unexpectedly.")
            sys.exit(1)

    bot = UniversalDownloaderCLI()
    try:
        bot.process_paper(target_url)
    except KeyboardInterrupt:
        print("\n[WARN ] Execution interrupted by user.")
    except Exception as e:
        print("\n" + "!" * 40)
        print(f"[CRITICAL] {e}")
        print("!" * 40)
        traceback.print_exc()
    finally:
        bot.close()
    
    print("\n[OK   ] Task finished.")
    # Keep the window open for 3 seconds so the user can see the result before PowerShell takes over
    time.sleep(3)
