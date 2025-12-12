"""
Tools for the Conference Scraper Agent.
Provides web search and scraping capabilities.
"""

import os
from typing import List, Dict, Optional
from ddgs import DDGS
import requests
from bs4 import BeautifulSoup
import re
from urllib.parse import urlparse


class SearchTool:
    """
    Web search tool using DuckDuckGo for finding conference URLs.
    """
    
    def __init__(self):
        self.ddgs = DDGS()
    
    def search(self, query: str, max_results: int = 10) -> List[Dict]:
        """
        Search for conference information using DuckDuckGo.
        
        Args:
            query: Search query string
            max_results: Maximum number of results to return
            
        Returns:
            List of search results with title, url, and snippet
        """
        try:
            results = list(self.ddgs.text(query, max_results=max_results))
            formatted_results = []
            
            for result in results:
                formatted_results.append({
                    'title': result.get('title', ''),
                    'url': result.get('href', result.get('link', '')),
                    'snippet': result.get('body', result.get('snippet', '')),
                })
            
            return formatted_results
        except Exception as e:
            print(f"Search error: {e}")
            return []
    
    def search_conference(self, conference_name: str, year: Optional[str] = None) -> List[Dict]:
        """
        Search specifically for a conference.
        
        Args:
            conference_name: Name of the conference
            year: Optional year to search for
            
        Returns:
            List of relevant search results
        """
        # Build search query
        query_parts = [conference_name, "conference"]
        if year:
            query_parts.append(year)
        else:
            query_parts.append("2025")  # Default to current/upcoming
        
        query_parts.extend(["official", "call for papers"])
        query = " ".join(query_parts)
        
        return self.search(query, max_results=10)


class URLSelector:
    """
    Tool for selecting the most relevant URL from search results.
    """
    
    # Keywords that indicate official conference pages
    POSITIVE_KEYWORDS = [
        'official', 'call for papers', 'cfp', 'important dates',
        'submission', 'registration'
    ]
    
    # Map of conference acronyms to their official domains
    # Only give bonus if the domain MATCHES the conference being searched
    CONFERENCE_DOMAINS = {
        'neurips': ['neurips.cc', 'nips.cc'],
        'nips': ['neurips.cc', 'nips.cc'],
        'icml': ['icml.cc'],
        'iclr': ['iclr.cc'],
        'cvpr': ['cvpr.thecvf.com', 'thecvf.com'],
        'iccv': ['iccv.thecvf.com', 'thecvf.com'],
        'eccv': ['eccv.thecvf.com', 'thecvf.com'],
        'acl': ['aclweb.org', '2025.aclweb.org', '2024.aclweb.org'],
        'emnlp': ['aclweb.org', 'emnlp'],
        'naacl': ['aclweb.org', 'naacl'],
        'aaai': ['aaai.org'],
        'ijcai': ['ijcai.org'],
        'kdd': ['kdd.org'],
        'sigir': ['sigir.org'],
        'www': ['www2025', 'thewebconf'],
        'corl': ['corl.org', 'corl2025', 'corl2024', 'robot-learning.org'],
        'rss': ['roboticsconference.org'],
        'icra': ['ieee-icra', 'icra2025', 'icra2024'],
        'iros': ['ieee-iros', 'iros2025', 'iros2024'],
        'aamas': ['aamas.org', 'aamas2025', 'aamas2024'],
        'aistats': ['aistats.org', 'aistats2025', 'aistats2024', 'aistats.cc'],
        'uai': ['auai.org', 'uai2025', 'uai2024'],
        'colt': ['learningtheory.org', 'colt2025', 'colt2024'],
        'icassp': ['icassp2025', 'icassp2024'],
        'interspeech': ['interspeech2025', 'interspeech2024'],
        'acmmm': ['acmmm.org', 'acmmm2025'],
        'wacv': ['wacv2025', 'wacv2024'],
        'miccai': ['miccai.org', 'miccai2025'],
        'midl': ['midl.io', 'midl2025'],
    }
    
    # Trusted domains for academic conferences
    TRUSTED_DOMAINS = [
        '.edu', '.ac.', 'ieee.org', 'acm.org', 'springer.com',
        'elsevier.com', 'mlr.press', 'proceedings.mlr.press'
    ]
    
    # OpenReview is special - high priority if it contains the conference name
    OPENREVIEW_DOMAIN = 'openreview.net'
    
    # Keywords that indicate non-relevant/spam pages
    NEGATIVE_KEYWORDS = [
        'linkedin', 'twitter', 'facebook', 'youtube', 'reddit',
        'news', 'blog', 'wikipedia', 'amazon', 'ebay', 'pinterest',
        'instagram', 'tiktok', 'medium.com', 'quora', 'researchgate',
        # Spam indicators
        'pages.dev', 'blogspot', 'wordpress.com', 'wixsite', 'weebly',
        'tumblr', 'substack', 'mirror.xyz', 'notion.site',
        # Random content indicators  
        'menu', 'coupon', 'price', 'discount', 'sale', 'shop', 'buy',
        'recipe', 'movie', 'game', 'lyrics', 'download'
    ]
    
    # Generic listing pages (NOT specific conference pages)
    GENERIC_LISTING_INDICATORS = [
        '/conferences-events',
        '/conference-calendar',
        '/events/conferences',
        '/upcoming-conferences',
        '/conference-list',
        '/events-calendar',
        'conferences.php',
        'events.php',
        '/conferences/',  # Just the listing page
        'openaccess.thecvf.com',  # Proceedings, not conference info
        '/proceedings/',
        '/papers/',  # Paper listing pages
        '10times.com',  # Generic event listing site
        'eventbrite.com',
        'eventful.com',
    ]
    
    def select_best_url(self, results: List[Dict], conference_name: str) -> Optional[str]:
        """
        Select the most relevant URL from search results.
        
        Args:
            results: List of search results
            conference_name: Conference name for relevance matching
            
        Returns:
            Best URL or None if no suitable URL found
        """
        if not results:
            return None
        
        scored_results = []
        conf_name_lower = conference_name.lower()
        
        # Extract conference acronym (e.g., "ICML" from "ICML 2025")
        conf_words = conf_name_lower.split()
        conf_acronym = conf_words[0] if conf_words else ''
        
        # Extract year from conference name (e.g., "UAI 2025" -> "2025")
        import re
        year_match = re.search(r'\b(20\d{2})\b', conference_name)
        requested_year = year_match.group(1) if year_match else None
        
        # Get official domains for this specific conference (if known)
        official_domains_for_conf = self.CONFERENCE_DOMAINS.get(conf_acronym, [])
        
        for result in results:
            url = result.get('url', '')
            title = result.get('title', '').lower()
            snippet = result.get('snippet', '').lower()
            combined_text = f"{title} {snippet}".lower()
            url_lower = url.lower()
            
            score = 0
            
            # CRITICAL: Year matching - highest priority
            # Extract year from URL/title
            url_year_match = re.search(r'\b(20\d{2})\b', url_lower)
            title_year_match = re.search(r'\b(20\d{2})\b', combined_text)
            url_year = url_year_match.group(1) if url_year_match else None
            title_year = title_year_match.group(1) if title_year_match else None
            
            if requested_year:
                # STRONG BONUS: URL/title contains the requested year
                if url_year == requested_year:
                    score += 150  # Very high priority - correct year in URL
                elif title_year == requested_year:
                    score += 120  # High priority - correct year in title
                # HEAVY PENALTY: URL/title contains a DIFFERENT year
                elif url_year and url_year != requested_year:
                    score -= 200  # Very heavy penalty - wrong year in URL
                elif title_year and title_year != requested_year:
                    score -= 150  # Heavy penalty - wrong year in title
                # PENALTY: No year found when year is requested (likely wrong page)
                elif not url_year and not title_year:
                    # Only penalize if conference name is also in URL (to avoid penalizing generic sites)
                    if conf_acronym and conf_acronym in url_lower:
                        score -= 100  # Penalty for conference page without year
            
            # HIGHEST priority: Domain name matches conference acronym exactly
            parsed_url = urlparse(url_lower)
            domain_parts = parsed_url.netloc.split('.')
            domain_name = domain_parts[0] if domain_parts else ''
            
            if conf_acronym and len(conf_acronym) >= 2:
                # Perfect match: domain is the conference acronym (e.g., icdecs.net for ICDECS)
                if domain_name == conf_acronym or domain_name == conf_acronym.replace('-', ''):
                    score += 100  # Highest priority - exact domain match
                # Conference acronym in URL path or domain
                elif conf_acronym in url_lower:
                    score += 60  # Very strong signal
                # Conference acronym in title
                elif conf_acronym in title:
                    score += 40  # Strong signal in title
            
            # High priority for official domains ONLY if they match this conference
            if official_domains_for_conf:
                for domain in official_domains_for_conf:
                    if domain in url_lower:
                        score += 50  # Official domain for THIS conference
                        break
            
            # OpenReview - lower priority than official sites (often has less info)
            if self.OPENREVIEW_DOMAIN in url_lower:
                if conf_acronym and conf_acronym in url_lower:
                    score += 30  # OpenReview page FOR THIS conference (lower than official)
                else:
                    score += 5  # Generic OpenReview, low priority
            
            # Prefer official conference websites (.org with conference name)
            if '.org' in url_lower and conf_acronym in url_lower:
                if 'openreview' not in url_lower:
                    score += 45  # Official .org site
            
            # Bonus for trusted academic domains
            for domain in self.TRUSTED_DOMAINS:
                if domain in url_lower:
                    score += 10
                    break
            
            # Conference name/acronym in title or snippet
            if conf_acronym in combined_text:
                score += 15
            
            # Positive keywords in content
            for keyword in self.POSITIVE_KEYWORDS:
                if keyword in combined_text:
                    score += 3
            
            # PENALTY: Known conference domain that does NOT match the search
            # (e.g., searching for CoRL but finding nips.cc)
            for other_conf, other_domains in self.CONFERENCE_DOMAINS.items():
                if other_conf != conf_acronym:
                    for domain in other_domains:
                        if domain in url_lower and conf_acronym not in url_lower:
                            score -= 100  # Heavy penalty for wrong conference
                            break
            
            # HEAVY PENALTY: Generic conference listing pages (not specific conference pages)
            for indicator in self.GENERIC_LISTING_INDICATORS:
                if indicator in url_lower:
                    score -= 80  # Very heavy penalty - these are useless
                    break
            
            # PENALTY: News/blog articles about the conference (not official)
            news_indicators = ['accepted', 'paper-accepted', 'blog', 'news', 'post', 'article']
            for indicator in news_indicators:
                if indicator in url_lower:
                    score -= 30
                    break
            
            # BONUS: URLs that look like specific conference pages
            # Prioritize URLs with the correct year in the path
            if requested_year:
                year_in_path = f'{conf_acronym}{requested_year}' if conf_acronym else requested_year
                if year_in_path in url_lower:
                    score += 30  # Strong bonus for year in URL path
                elif f'{conf_acronym}-{requested_year}' in url_lower:
                    score += 30  # Also check hyphenated format
            
            specific_indicators = [
                'call-for-papers', 'cfp', 'submission', 'important-dates',
                'dates', 'venue', 'program'
            ]
            for indicator in specific_indicators:
                if indicator in url_lower:
                    score += 5
                    break
            
            # Heavy penalty for spam/negative keywords
            for keyword in self.NEGATIVE_KEYWORDS:
                if keyword in url_lower or keyword in combined_text:
                    score -= 50
            
            # Prefer shorter, cleaner URLs (but not too short)
            if 20 < len(url) < 80:
                score += 2
            
            # Prefer HTTPS
            if url.startswith('https'):
                score += 1
            
            # Penalize very long URLs (often spam)
            if len(url) > 100:
                score -= 5
            
            scored_results.append((url, score, result))
        
        # Sort by score descending
        scored_results.sort(key=lambda x: x[1], reverse=True)
        
        # Return best URL if score is reasonably positive
        if scored_results and scored_results[0][1] > 5:
            return scored_results[0][0]
        
        # Fallback to first result with positive score
        for url, score, _ in scored_results:
            if score > 0:
                return url
        
        return results[0].get('url') if results else None


def generate_search_query(conference_name: str) -> str:
    """
    Generate an optimized search query for a conference.
    
    Args:
        conference_name: Name of the conference
        
    Returns:
        Optimized search query string
    """
    # Extract year if present
    year_match = re.search(r'\b(20\d{2})\b', conference_name)
    year = year_match.group(1) if year_match else "2025"
    
    # Clean conference name
    clean_name = re.sub(r'\b20\d{2}\b', '', conference_name).strip()
    
    # Map common acronyms to full names for better search
    acronym_map = {
        'ACL': 'ACL Association for Computational Linguistics',
        'AAAI': 'AAAI Association for Advancement of Artificial Intelligence',
        'ICML': 'ICML International Conference on Machine Learning',
        'NEURIPS': 'NeurIPS Neural Information Processing Systems',
        'NIPS': 'NeurIPS Neural Information Processing Systems',
        'CVPR': 'CVPR Computer Vision and Pattern Recognition',
        'ICCV': 'ICCV International Conference on Computer Vision',
        'ECCV': 'ECCV European Conference on Computer Vision',
        'ICLR': 'ICLR International Conference on Learning Representations iclr.cc',
        'IJCAI': 'IJCAI International Joint Conference on Artificial Intelligence',
        'KDD': 'KDD Knowledge Discovery and Data Mining',
        'WWW': 'WWW World Wide Web Conference',
        'SIGIR': 'SIGIR Information Retrieval',
        'EMNLP': 'EMNLP Empirical Methods in Natural Language Processing',
        'NAACL': 'NAACL North American Chapter ACL',
        'COLING': 'COLING International Conference on Computational Linguistics',
        'AAMAS': 'AAMAS Autonomous Agents and Multi-Agent Systems',
        'AISTATS': 'AISTATS International Conference on Artificial Intelligence and Statistics aistats.org',
        'CORL': 'CoRL Conference on Robot Learning',
        'RSS': 'RSS Robotics Science and Systems',
        'ICRA': 'ICRA IEEE International Conference on Robotics and Automation',
        'UAI': 'UAI Conference on Uncertainty in Artificial Intelligence',
        'COLT': 'COLT Conference on Learning Theory',
    }
    
    # Check if it's a known acronym and expand it
    clean_upper = clean_name.upper().strip()
    if clean_upper in acronym_map:
        clean_name = acronym_map[clean_upper]
    
    # Build query
    query = f"{clean_name} {year} conference official website call for papers"
    
    return query

