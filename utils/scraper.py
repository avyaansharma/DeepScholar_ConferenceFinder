"""
Web Scraper Utilities for Conference Information Extraction.
Provides robust web scraping with intelligent content filtering.
Supports both static HTML and JavaScript-rendered pages.
"""

import requests
from bs4 import BeautifulSoup, NavigableString
from typing import Optional, Dict, List, Tuple
import re
from urllib.parse import urljoin, urlparse
import time

# Try to import Selenium for JS-heavy pages
try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from webdriver_manager.chrome import ChromeDriverManager
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False


class WebScraper:
    """
    Web scraper with intelligent content extraction for conference information.
    """
    
    # Multiple user agents for rotation
    USER_AGENTS = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
    ]
    
    HEADERS = {
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Sec-Fetch-User': '?1',
        'Cache-Control': 'max-age=0',
    }
    
    # Navigation/menu text to filter out - but DON'T filter out important headings!
    NOISE_PATTERNS = [
        r'^about\s*(us)?$', r'^home$', r'^contact\s*us$', r'^login$', r'^sign\s*(in|up)$',
        r'^register\s*now$', r'^menu$', r'^search$', r'^help$', r'^faq$', r'^privacy',
        r'^terms', r'^cookie', r'^subscribe', r'^newsletter', r'^follow\s*us',
        r'^share$', r'^tweet$', r'^like$', r'^facebook$', r'^twitter$', r'^linkedin$',
        r'^all\s*venues$', r'^hosting\s*a\s*venue$', r'^about\s*openreview$',
        r'^institutions$', r'^sponsors$', r'^back\s*to', r'^more$', r'^view\s*all',
        r'^\d+$',  # Just numbers alone
        r'^[a-z]$',  # Single letters
    ]
    
    # DO NOT filter these important keywords
    KEEP_PATTERNS = [
        r'important', r'date', r'deadline', r'submission', r'notification',
        r'conference', r'location', r'venue', r'topic', r'track', r'registration'
    ]
    
    # Elements to completely remove
    REMOVE_SELECTORS = [
        'nav', 'header', 'footer', 'aside', 'script', 'style', 'noscript',
        'iframe', 'form', '.navbar', '.nav', '.menu', '.sidebar', '.footer',
        '.header', '.breadcrumb', '.pagination', '.social', '.share',
        '#navbar', '#nav', '#menu', '#sidebar', '#footer', '#header',
        '[role="navigation"]', '[role="banner"]', '[role="contentinfo"]',
        '.cookie', '.banner', '.advertisement', '.ad', '.popup',
    ]
    
    def __init__(self, timeout: int = 30):
        """Initialize the scraper with configurable timeout."""
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)
        self._ua_index = 0
        self._driver = None
    
    def _get_next_user_agent(self) -> str:
        """Rotate through user agents."""
        ua = self.USER_AGENTS[self._ua_index % len(self.USER_AGENTS)]
        self._ua_index += 1
        return ua
    
    def _is_js_heavy_site(self, url: str) -> bool:
        """Check if URL is likely a JavaScript-heavy site."""
        js_heavy_domains = ['openreview.net', 'paperswithcode.com', 'semanticscholar.org']
        return any(domain in url.lower() for domain in js_heavy_domains)
    
    def _fetch_with_selenium(self, url: str) -> Tuple[Optional[str], Optional[str]]:
        """Fetch page using Selenium for JavaScript-rendered content."""
        if not SELENIUM_AVAILABLE:
            return None, "Selenium not available"
        
        try:
            # Set up Chrome options
            chrome_options = Options()
            chrome_options.add_argument('--headless')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument(f'user-agent={self._get_next_user_agent()}')
            
            # Create driver
            service = Service(ChromeDriverManager().install())
            driver = webdriver.Chrome(service=service, options=chrome_options)
            
            try:
                driver.set_page_load_timeout(self.timeout)
                driver.get(url)
                
                # Wait for content to load
                time.sleep(3)  # Give JS time to render
                
                # Try to wait for main content
                try:
                    WebDriverWait(driver, 10).until(
                        EC.presence_of_element_located((By.TAG_NAME, "body"))
                    )
                except:
                    pass
                
                html = driver.page_source
                return html, None
                
            finally:
                driver.quit()
                
        except Exception as e:
            return None, f"Selenium fetch failed: {str(e)}"
    
    def fetch_page(self, url: str, retry_count: int = 3, use_selenium: bool = None) -> Tuple[Optional[str], Optional[str]]:
        """Fetch a web page with retry logic and user agent rotation."""
        
        # Auto-detect if we should use Selenium
        if use_selenium is None:
            use_selenium = self._is_js_heavy_site(url)
        
        # Try Selenium first for JS-heavy sites
        if use_selenium and SELENIUM_AVAILABLE:
            html, error = self._fetch_with_selenium(url)
            if html:
                return html, None
            # Fall through to regular fetch if Selenium fails
        
        last_error = None
        
        for attempt in range(retry_count):
            try:
                # Rotate user agent on each attempt
                headers = self.HEADERS.copy()
                headers['User-Agent'] = self._get_next_user_agent()
                
                # Add referer for some sites that check it
                parsed = urlparse(url)
                headers['Referer'] = f"{parsed.scheme}://{parsed.netloc}/"
                
                response = self.session.get(
                    url, 
                    timeout=self.timeout, 
                    allow_redirects=True,
                    headers=headers
                )
                response.raise_for_status()
                return response.text, None
                
            except requests.RequestException as e:
                last_error = str(e)
                if attempt < retry_count - 1:
                    time.sleep(1)  # Wait before retry
                    continue
        
        return None, f"Failed to fetch {url}: {last_error}"
    
    def _is_noise(self, text: str) -> bool:
        """Check if text is navigation/menu noise."""
        if not text or len(text) < 2:
            return True
        text_lower = text.lower().strip()
        if len(text_lower) > 500:  # Too long for navigation
            return False
        
        # Check if it contains important keywords - if so, KEEP IT
        for pattern in self.KEEP_PATTERNS:
            if re.search(pattern, text_lower):
                return False  # NOT noise - keep it!
        
        # Check if it matches noise patterns
        for pattern in self.NOISE_PATTERNS:
            if re.match(pattern, text_lower):
                return True
        return False
    
    def _clean_soup(self, soup: BeautifulSoup) -> BeautifulSoup:
        """Remove navigation, menus, and other noise from soup."""
        # Remove elements by selector
        for selector in self.REMOVE_SELECTORS:
            for element in soup.select(selector):
                element.decompose()
        
        # Remove elements with navigation-like classes
        for element in soup.find_all(class_=re.compile(
            r'(nav|menu|header|footer|sidebar|breadcrumb|social|share|cookie|banner|ad\b)', 
            re.IGNORECASE
        )):
            element.decompose()
        
        # Remove elements with navigation-like IDs
        for element in soup.find_all(id=re.compile(
            r'(nav|menu|header|footer|sidebar|breadcrumb|social|share|cookie|banner)', 
            re.IGNORECASE
        )):
            element.decompose()
        
        return soup
    
    def extract_clean_text(self, html: str) -> str:
        """Extract ALL text from HTML without aggressive filtering."""
        soup = BeautifulSoup(html, 'lxml')
        
        # Only remove scripts and styles
        for element in soup(['script', 'style', 'noscript']):
            element.decompose()
        
        # Get ALL text from the entire page
        all_text = soup.get_text(separator='\n')
        
        # Minimal cleaning - just normalize whitespace
        lines = []
        for line in all_text.splitlines():
            line = ' '.join(line.split())  # Normalize whitespace
            if line and len(line) > 1:  # Keep almost everything
                lines.append(line)
        
        return '\n'.join(lines)
    
    def extract_conference_info(self, html: str, url: str) -> Dict:
        """Extract structured conference information from HTML."""
        soup = BeautifulSoup(html, 'lxml')
        soup = self._clean_soup(soup)
        info = {'url': url}
        
        # Extract title (cleaned)
        title = soup.find('title')
        if title:
            title_text = title.get_text(strip=True)
            # Clean up title - remove site names
            title_text = re.sub(r'\s*[\|•\-–]\s*(OpenReview|IEEE|ACM|Springer).*$', '', title_text, flags=re.IGNORECASE)
            info['full_name'] = title_text.strip()
        
        # Extract clean text for further processing
        text = self.extract_clean_text(html)
        info['extracted_text'] = text
        
        # Extract important dates
        dates_info = self._extract_dates(text, soup)
        info.update(dates_info)
        
        # Extract location
        location = self._extract_location(text, soup)
        if location and self._validate_location(location):
            info['location'] = location
        
        # Extract tracks/topics (with validation)
        tracks = self._extract_tracks(soup)
        for key, value in tracks.items():
            if value:
                info[key] = value
        
        # Extract contact
        contact = self._extract_contact(text)
        if contact:
            info['contact_email'] = contact
        
        # Extract additional useful information
        additional_info = self._extract_additional_info(text, soup)
        info.update(additional_info)
        
        return info
    
    def _validate_location(self, location: str) -> bool:
        """Validate that location looks like a real place."""
        if not location:
            return False
        # Filter out garbage
        if len(location) > 100:
            return False
        if re.search(r'[0-9]{6,}', location):  # Long number sequences
            return False
        if re.search(r'openreview|hosting|venue|about|menu', location, re.IGNORECASE):
            return False
        # Should contain letter and possibly comma for city, country format
        if not re.search(r'[A-Za-z]{3,}', location):
            return False
        return True
    
    def _extract_dates(self, text: str, soup: BeautifulSoup) -> Dict:
        """Extract important dates from the page - handles concatenated text."""
        dates = {}
        
        # Comprehensive date patterns
        date_patterns = [
            # Date ranges FIRST (e.g., "April 23-27, 2026" or "October 24 - 26, 2025")
            r'(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}\s*[-–]\s*\d{1,2},?\s*\d{4}',
            # Full month names with optional comma
            r'(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}(?:st|nd|rd|th)?,?\s*\d{4}',
            # Abbreviated months
            r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s*\d{4}',
            # Day first format
            r'\d{1,2}(?:st|nd|rd|th)?\s+(?:January|February|March|April|May|June|July|August|September|October|November|December),?\s*\d{4}',
            # Numeric formats
            r'\d{4}[-/]\d{2}[-/]\d{2}',
            r'\d{1,2}[-/]\d{1,2}[-/]\d{4}',
        ]
        combined_pattern = '(' + '|'.join(date_patterns) + ')'
        
        # Also match dates with times
        date_with_time = combined_pattern + r'(?:\s+\d{1,2}:\d{2}(?:AM|PM)?\s*(?:UTC[-+]?\d+)?)?'
        
        # SPECIAL HANDLING: Extract all dates first, then match with nearby labels
        all_dates = re.findall(combined_pattern, text, re.IGNORECASE)
        
        # Look for dates near specific keywords (even if concatenated)
        # Pattern: "...Submission...August 20, 2025..." or "August 20, 2025...Submission"
        if all_dates:
            for date in all_dates:
                # Find the context around this date (150 chars before and after for better context)
                try:
                    date_idx = text.find(date)
                    if date_idx >= 0:
                        context = text[max(0, date_idx-150):date_idx+150].lower()
                        
                        # PRIORITY: Conference dates - look for explicit mentions
                        if (('conference' in context and 'date' in context) or 
                            ('event' in context and 'date' in context) or
                            ('held' in context and ('april' in context or 'may' in context or 'june' in context or 'july' in context or 'august' in context or 'september' in context or 'october' in context)) or
                            ('takes place' in context) or
                            ('will be held' in context)) and not dates.get('conference_dates'):
                            dates['conference_dates'] = date
                        # Registration start
                        elif ('register' in context and ('start' in context or 'open' in context or 'begin' in context)) and not dates.get('registration_start'):
                            dates['registration_start'] = date
                        # Submission deadline
                        elif 'submission' in context and ('deadline' in context or 'due' in context) and not dates.get('submission_deadline'):
                            dates['submission_deadline'] = date
                        # Notification
                        elif 'notification' in context and not dates.get('notification_date'):
                            dates['notification_date'] = date
                        # Camera ready
                        elif ('camera' in context or 'final' in context) and not dates.get('camera_ready_deadline'):
                            dates['camera_ready_deadline'] = date
                        # Abstract
                        elif 'abstract' in context and not dates.get('abstract_deadline'):
                            dates['abstract_deadline'] = date
                except:
                    pass
        
        # Look for submission deadline - multiple patterns (be very aggressive)
        submission_patterns = [
            rf'(?:full\s*paper\s*)?submission\s*(?:date|deadline)[:\s]+{date_with_time}',
            rf'paper\s*submission[:\s]+{date_with_time}',
            rf'full\s*paper\s*(?:deadline)?[:\s]+{date_with_time}',
            rf'submit\s*(?:by|before)?[:\s]+{date_with_time}',
            rf'deadline[:\s]*{date_with_time}',
            # Match "Full Paper Submission Date August 20, 2025" format
            rf'submission\s*date[:\s]*{date_with_time}',
        ]
        for pattern in submission_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                dates['submission_deadline'] = match.group(1).strip()
                break
        
        # Look for abstract deadline (separate from submission)
        abstract_patterns = [
            rf'abstract\s*(?:registration|deadline|submission)[:\s]+{date_with_time}',
            rf'Abstract\s*Registration[:\s]+{date_with_time}',
        ]
        for pattern in abstract_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                dates['abstract_deadline'] = match.group(1).strip()
                break
        
        # Look for submission start/opening date
        submission_start_patterns = [
            rf'submission(?:s)?\s*(?:opens?|start(?:s)?|begin(?:s)?)[:\s]+{date_with_time}',
            rf'call\s*opens?[:\s]+{date_with_time}',
            rf'submission\s*(?:portal|system)\s*opens?[:\s]+{date_with_time}',
        ]
        for pattern in submission_start_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                dates['submission_start'] = match.group(1).strip()
                break
        
        # Look for notification date - be very aggressive
        notification_patterns = [
            rf'notification\s*(?:date)?[:\s]+{date_with_time}',
            rf'(?:author|acceptance|paper)?\s*notification[s]?[:\s]+{date_with_time}',
            rf'decision[s]?\s*(?:notification)?[:\s]+{date_with_time}',
            rf'notification\s*(?:of\s*)?accept(?:ance)?[:\s]+{date_with_time}',
            rf'accept(?:ance)?\s*notification[:\s]+{date_with_time}',
        ]
        for pattern in notification_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                dates['notification_date'] = match.group(1).strip()
                break
        
        # Look for camera ready
        camera_patterns = [
            rf'camera[- ]?ready[:\s]+{date_with_time}',
            rf'final\s*(?:version|paper|submission)[:\s]+{date_with_time}',
        ]
        for pattern in camera_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                dates['camera_ready_deadline'] = match.group(1).strip()
                break
        
        # Look for registration start date FIRST (before conference dates to avoid conflicts) - handle dates with or without year
        # Pattern: "Register starting Dec 20" or "Registration opens December 20, 2025"
        registration_date_patterns = [
            # With year
            r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+\d{1,2},?\s*\d{4}',
            r'(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}(?:st|nd|rd|th)?,?\s*\d{4}',
            # Without year (assume current/next year based on context)
            r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+\d{1,2}(?:st|nd|rd|th)?',
            r'(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}(?:st|nd|rd|th)?',
        ]
        reg_date_pattern = '(' + '|'.join(registration_date_patterns) + ')'
        
        registration_patterns = [
            rf'register\s*(?:starting|opens?|begins?)[:\s]+{reg_date_pattern}(?!\s*[-–])',  # Negative lookahead to avoid date ranges
            rf'registration\s*(?:opens?|starts?|begins?)[:\s]+{reg_date_pattern}(?!\s*[-–])',
            rf'registration\s*(?:available|starts?)\s*(?:from|on)?[:\s]+{reg_date_pattern}(?!\s*[-–])',
            rf'register\s+(?:starting|from)\s+{reg_date_pattern}(?!\s*[-–])',
        ]
        for pattern in registration_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                reg_date = match.group(1).strip()
                # If date doesn't have year, try to infer from conference year
                if not re.search(r'\d{4}', reg_date):
                    # Look for year in nearby context
                    match_start = match.start()
                    context = text[max(0, match_start-50):match_start+200]
                    year_match = re.search(r'\b(20\d{2})\b', context)
                    if year_match:
                        reg_date = f"{reg_date}, {year_match.group(1)}"
                dates['registration_start'] = reg_date
                break
        
        # Look for conference dates - be VERY aggressive and look for date ranges
        # First, look for date ranges like "April 23-27, 2026"
        date_range_pattern = r'(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}\s*[-–]\s*\d{1,2},?\s*\d{4}'
        date_range_match = re.search(date_range_pattern, text, re.IGNORECASE)
        if date_range_match:
            dates['conference_dates'] = date_range_match.group(0).strip()
        
        # Also look for explicit conference date mentions
        conf_patterns = [
            rf'conference\s*dates?[:\s]+{combined_pattern}',
            rf'event\s*dates?[:\s]+{combined_pattern}',
            rf'(?:main\s*)?event[:\s]+{combined_pattern}',
            rf'held\s*(?:on|in)?[:\s]+{combined_pattern}',
            rf'will\s*(?:be\s*)?held[:\s]+{combined_pattern}',
            rf'takes?\s*place[:\s]+{combined_pattern}',
            # Look for patterns like "ICLR 2026 April 23-27, 2026"
            rf'(?:{combined_pattern})\s*[-–]\s*\d{1,2},?\s*\d{4}',
        ]
        for pattern in conf_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                if not dates.get('conference_dates'):  # Only if we didn't already find one
                    dates['conference_dates'] = match.group(1).strip() if match.lastindex else match.group(0).strip()
                break
        
        return dates
    
    def _extract_location(self, text: str, soup: BeautifulSoup) -> Optional[str]:
        """Extract conference location - improved to get full city names."""
        # Common city/country patterns - improved to catch multi-word cities
        location_patterns = [
            # Pattern: "Rio de Janeiro, Brazil" or "San Francisco, USA"
            r'(?:held\s+(?:in|at)|location|venue|place)[:\s]+([A-Z][a-z]+(?:\s+[a-z]+)*(?:\s+[A-Z][a-z]+)*,\s*[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
            # Pattern: City, Country (with common countries)
            r'([A-Z][a-z]+(?:\s+[a-z]+)*(?:\s+[A-Z][a-z]+)*,\s*(?:USA|UK|United\s+Kingdom|United\s+States|Canada|Germany|France|Japan|China|Australia|Italy|Spain|Netherlands|Switzerland|Singapore|Korea|South\s+Korea|India|Brazil|Mexico|Argentina|Chile|Peru|Colombia|South\s+Africa|Egypt|UAE|Saudi\s+Arabia|Thailand|Vietnam|Philippines|Indonesia|Malaysia))',
            # Pattern: "in City, Country"
            r'in\s+([A-Z][a-z]+(?:\s+[a-z]+)*(?:\s+[A-Z][a-z]+)*,\s*[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
            # Pattern: Just "City, Country" format (more flexible)
            r'\b([A-Z][a-z]+(?:\s+[a-z]+)*(?:\s+[A-Z][a-z]+)*,\s*[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b',
        ]
        
        # Also try to find location in HTML structure (headings, strong tags)
        if soup:
            # Look for location in headings
            for tag in soup.find_all(['h1', 'h2', 'h3', 'h4', 'strong', 'b']):
                tag_text = tag.get_text(strip=True)
                for pattern in location_patterns:
                    match = re.search(pattern, tag_text)
                    if match:
                        location = match.group(1).strip()
                        if self._validate_location(location) and len(location.split(',')) == 2:
                            return location
        
        # Fall back to text search
        for pattern in location_patterns:
            match = re.search(pattern, text)
            if match:
                location = match.group(1).strip()
                if self._validate_location(location) and len(location.split(',')) == 2:
                    return location
        
        # Try to find location from structured data
        for heading in soup.find_all(['h1', 'h2', 'h3', 'h4', 'h5']):
            heading_text = heading.get_text(strip=True).lower()
            if any(word in heading_text for word in ['location', 'venue', 'where']):
                next_elem = heading.find_next(['p', 'div', 'span', 'address'])
                if next_elem:
                    loc_text = next_elem.get_text(strip=True)
                    if self._validate_location(loc_text):
                        return loc_text[:100]
        
        return None
    
    def _validate_track_item(self, item: str) -> bool:
        """Validate that a track/topic item is meaningful research topic."""
        if not item or len(item) < 5:
            return False
        if len(item) > 200:
            return False
        # Filter out navigation items
        if self._is_noise(item):
            return False
        # Filter out items that look like menu/nav or venue info
        noise_starters = [
            'view', 'see', 'read', 'click', 'more', 'all', 'about', 'home', 
            'contact', 'breakfast', 'lunch', 'dinner', 'hotel', 'venue',
            'registration', 'http', 'www', 'with', 'the', 'for', 'and',
            'please', 'note', 'important', 'deadline'
        ]
        if any(item.lower().strip().startswith(word) for word in noise_starters):
            return False
        # Filter out URL-like content
        if re.search(r'https?://|www\.|\.com|\.org|\.de|\.info', item, re.IGNORECASE):
            return False
        # Filter out venue/food related content
        if re.search(r'(breakfast|lunch|dinner|hotel|accommodat|street|straße|venue)', item, re.IGNORECASE):
            return False
        return True
    
    def _extract_tracks(self, soup: BeautifulSoup) -> Dict:
        """Extract main tracks, workshops, and topics with validation."""
        tracks = {
            'main_tracks': [],
            'side_tracks': [],
            'workshops': [],
            'tutorials': [],
            'topics': []
        }
        
        # Keywords that indicate topic/track sections
        topic_keywords = ['topic', 'theme', 'area', 'scope', 'interest', 'track', 'subject']
        workshop_keywords = ['workshop', 'co-located']
        tutorial_keywords = ['tutorial']
        
        for heading in soup.find_all(['h1', 'h2', 'h3', 'h4', 'h5']):
            heading_text = heading.get_text(strip=True).lower()
            
            # Skip if heading itself is noise
            if self._is_noise(heading_text):
                continue
            
            # Check for topics/tracks
            if any(kw in heading_text for kw in topic_keywords):
                items = self._extract_list_items(heading)
                valid_items = [item for item in items if self._validate_track_item(item)]
                if valid_items:
                    if 'main' in heading_text:
                        tracks['main_tracks'].extend(valid_items[:10])
                    else:
                        tracks['topics'].extend(valid_items[:15])
            
            # Check for workshops
            elif any(kw in heading_text for kw in workshop_keywords):
                items = self._extract_list_items(heading)
                valid_items = [item for item in items if self._validate_track_item(item)]
                tracks['workshops'].extend(valid_items[:10])
            
            # Check for tutorials
            elif any(kw in heading_text for kw in tutorial_keywords):
                items = self._extract_list_items(heading)
                valid_items = [item for item in items if self._validate_track_item(item)]
                tracks['tutorials'].extend(valid_items[:10])
        
        # Clean up - remove empty and deduplicate
        return {k: list(dict.fromkeys(v)) for k, v in tracks.items() if v}
    
    def _extract_list_items(self, heading) -> List[str]:
        """Extract list items following a heading."""
        items = []
        
        # Try to find a list after the heading
        next_elem = heading.find_next_sibling()
        
        # Also check for lists as children or nearby
        for elem in [next_elem, heading.find_next(['ul', 'ol'])]:
            if elem and elem.name in ['ul', 'ol']:
                for li in elem.find_all('li', recursive=False):
                    text = li.get_text(strip=True)
                    if text:
                        items.append(text[:150])
                break
        
        # If no list, try to get paragraph content
        if not items:
            next_p = heading.find_next('p')
            if next_p:
                text = next_p.get_text(strip=True)
                # Split by common separators
                for item in re.split(r'[;•●○◦▪▫–—]|\d+\.\s', text):
                    item = item.strip()
                    if item and len(item) > 5:
                        items.append(item[:150])
        
        return items[:15]
    
    def _extract_contact(self, text: str) -> Optional[str]:
        """Extract contact email."""
        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        emails = re.findall(email_pattern, text)
        
        # Filter out common non-contact emails
        skip_patterns = ['noreply', 'no-reply', 'example', 'test', 'spam', 'admin@', 'info@openreview']
        for email in emails:
            if not any(skip in email.lower() for skip in skip_patterns):
                return email
        
        return None
    
    def _extract_additional_info(self, text: str, soup: BeautifulSoup) -> Dict:
        """
        Intelligently extract additional useful information like:
        - Travel support/fellowships
        - Awards and prizes
        - Registration fees
        - Acceptance rates
        - Review process (single/double blind)
        - Submission portal URLs
        """
        info = {}
        
        # 1. SUBMISSION PORTAL - Look for CMT, EasyChair, OpenReview, etc.
        portal_patterns = [
            r'https?://[^\s<>"]+(?:cmt3?\.research\.microsoft\.com|easychair\.org|openreview\.net)[^\s<>"]*',
            r'submission\s+(?:portal|system|site)[:\s]+([^\s<>"]+)',
        ]
        for pattern in portal_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                portal_url = match.group(0) if 'http' in match.group(0) else match.group(1)
                info['submission_portal'] = portal_url.strip()
                break
        
        # 2. TRAVEL SUPPORT / FELLOWSHIPS
        # Look for mentions of travel grants, fellowships, financial support
        travel_keywords = [
            'travel fellowship', 'travel grant', 'travel award', 'financial support',
            'travel support', 'student travel', 'reimbursement', 'funding available'
        ]
        travel_info = []
        for keyword in travel_keywords:
            # Find context around keyword (200 chars)
            keyword_idx = text.lower().find(keyword)
            if keyword_idx >= 0:
                context = text[keyword_idx:keyword_idx+300]
                # Look for money amounts (€, $, £)
                money_matches = re.findall(r'[€$£]\s*\d+[,\d]*(?:\.\d{2})?|\d+[,\d]*(?:\.\d{2})?\s*(?:EUR|USD|GBP)', context, re.IGNORECASE)
                if money_matches:
                    # Extract the sentence
                    sentences = re.split(r'[.!?]', context)
                    if sentences:
                        travel_info.append(sentences[0].strip())
                        break
        
        if travel_info:
            info['travel_support'] = ' '.join(travel_info)[:200]  # Limit length
        
        # 3. AWARDS - Best paper, student awards, etc.
        award_patterns = [
            r'best\s+paper\s+award[s]?[:\s]*([^\n.]{0,150})',
            r'(?:award|prize)[s]?\s*(?:of|include|available)?[:\s]*\$?\d+[,\d]*',
            r'student\s+award[s]?[:\s]*([^\n.]{0,150})',
            r'(?:€|$|£)\s*\d+[,\d]*(?:\.\d{2})?\s+(?:prize|award)',
        ]
        for pattern in award_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                award_text = match.group(0).strip()
                info['awards'] = award_text[:200]  # Limit length
                break
        
        # 4. REGISTRATION FEES
        # Look for registration cost information
        reg_patterns = [
            r'registration\s+fee[s]?[:\s]*([^\n]{0,200})',
            r'(?:early|late|student|regular)\s+registration[:\s]*[€$£]\s*\d+',
            r'registration.*?[€$£]\s*\d+[,\d]*(?:\.\d{2})?',
        ]
        for pattern in reg_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                reg_text = match.group(0).strip()
                # Try to extract just the fee part
                fees = re.findall(r'[€$£]\s*\d+[,\d]*(?:\.\d{2})?', reg_text)
                if fees:
                    info['registration_fees'] = reg_text[:200]
                    break
        
        # 5. ACCEPTANCE RATE
        # Look for historical acceptance rates
        acceptance_patterns = [
            r'acceptance\s+rate[:\s]*\d+\.?\d*\s*%',
            r'\d+\.?\d*\s*%\s+accept(?:ance|ed)',
            r'accept(?:s|ed)\s+\d+\.?\d*\s*%',
        ]
        for pattern in acceptance_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                info['acceptance_rate'] = match.group(0).strip()
                break
        
        # 6. REVIEW PROCESS
        # Look for single blind, double blind, open peer review
        review_patterns = [
            r'(?:single|double)\s+blind\s+review',
            r'open\s+(?:peer\s+)?review',
            r'(?:anonymous|blind)\s+review\s*(?:process)?',
            r'review\s+process[:\s]*(?:single|double)\s+blind',
        ]
        for pattern in review_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                info['review_process'] = match.group(0).strip()
                break
        
        # 7. ADDITIONAL USEFUL INFO - Smart extraction
        # Look for page limits, templates, special notes
        additional_notes = []
        
        # Page limits
        page_limit = re.search(r'\d+\s+page[s]?\s+(?:limit|maximum|max)', text, re.IGNORECASE)
        if page_limit:
            additional_notes.append(page_limit.group(0).strip())
        
        # Templates/formats
        template_match = re.search(r'(?:latex|rtf|word)\s+template', text, re.IGNORECASE)
        if template_match:
            additional_notes.append(template_match.group(0).strip())
        
        # Visa support
        visa_match = re.search(r'visa\s+support(?:\s+available)?', text, re.IGNORECASE)
        if visa_match:
            additional_notes.append("Visa support available")
        
        if additional_notes:
            existing_info = info.get('additional_info', '')
            combined = (existing_info + ' | ' + ' | '.join(additional_notes)).strip(' |')
            info['additional_info'] = combined[:300]  # Limit length
        
        return info
    
    def find_additional_pages(self, html: str, base_url: str) -> List[str]:
        """Find links to additional relevant pages, prioritizing CFP and dates."""
        soup = BeautifulSoup(html, 'lxml')
        
        # Priority keywords - most important pages first
        priority_keywords = [
            ('call for paper', 'cfp', 'call-for-paper'),
            ('important date', 'key date', 'deadline'),
            ('submission', 'author guideline', 'author instruction'),
        ]
        
        secondary_keywords = ['venue', 'location', 'program', 'schedule', 'topic', 'track']
        
        priority_urls = []
        secondary_urls = []
        
        for link in soup.find_all('a', href=True):
            href = link.get('href', '')
            link_text = link.get_text(strip=True).lower()
            href_lower = href.lower()
            
            # Skip noise links
            if self._is_noise(link_text) or len(link_text) > 100:
                continue
            
            full_url = urljoin(base_url, href)
            
            # Only follow links on the same domain
            if not full_url.startswith('http') or urlparse(full_url).netloc != urlparse(base_url).netloc:
                continue
            
            # Check priority keywords
            is_priority = False
            for keywords in priority_keywords:
                if any(kw in link_text or kw in href_lower for kw in keywords):
                    if full_url not in priority_urls:
                        priority_urls.append(full_url)
                        is_priority = True
                        break
            
            # Check secondary keywords if not priority
            if not is_priority:
                if any(kw in link_text or kw in href_lower for kw in secondary_keywords):
                    if full_url not in secondary_urls and full_url not in priority_urls:
                        secondary_urls.append(full_url)
        
        # Return priority pages first, then secondary, limited to 5 total
        return (priority_urls[:3] + secondary_urls[:2])[:5]
    
    def scrape_conference(self, url: str, deep_scrape: bool = True) -> Dict:
        """Perform comprehensive conference scraping."""
        # Fetch main page
        html, error = self.fetch_page(url)
        if error:
            return {'error': error}
        
        # Extract info from main page
        info = self.extract_conference_info(html, url)
        
        # Deep scrape if enabled - follow relevant links
        if deep_scrape:
            additional_urls = self.find_additional_pages(html, url)
            for add_url in additional_urls:
                time.sleep(0.5)  # Be polite
                add_html, add_error = self.fetch_page(add_url)
                if add_html and not add_error:
                    add_info = self.extract_conference_info(add_html, add_url)
                    # Merge info, preferring non-empty values
                    for key, value in add_info.items():
                        if key == 'extracted_text':
                            continue  # Don't merge raw text
                        if value and not info.get(key):
                            info[key] = value
                        elif isinstance(value, list) and value:
                            if key in info and isinstance(info[key], list):
                                # Merge and deduplicate
                                combined = info[key] + value
                                info[key] = list(dict.fromkeys(combined))
                            else:
                                info[key] = value
        
        return info
