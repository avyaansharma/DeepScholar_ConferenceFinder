"""
LangGraph Nodes for the Conference Scraper Agent.
Each node represents a step in the scraping workflow.
"""

import os
from typing import Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage

from .state import ConferenceState, ConferenceInfo
from .tools import SearchTool, URLSelector, generate_search_query
from utils.scraper import WebScraper
from utils.csv_handler import CSVHandler


def get_llm():
    """Get the LLM based on available API keys. Prefers Gemini, falls back to OpenAI."""
    if os.getenv('GEMINI_API_KEY'):
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model="gemini-1.5-flash",
            google_api_key=os.getenv('GEMINI_API_KEY'),
            temperature=0
        )
    elif os.getenv('OPENAI_API_KEY'):
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model="gpt-4o-mini", temperature=0)
    return None


# Initialize tools
search_tool = SearchTool()
url_selector = URLSelector()
web_scraper = WebScraper()
csv_handler = CSVHandler()


def input_node(state: ConferenceState) -> Dict[str, Any]:
    """
    Input node - validates and prepares the conference name for searching.
    
    Args:
        state: Current graph state
        
    Returns:
        Updated state with search query
    """
    conference_name = state.get('conference_name', '')
    
    if not conference_name:
        return {
            'error': 'No conference name provided',
            'messages': ['[ERROR] No conference name provided']
        }
    
    # Generate optimized search query
    search_query = generate_search_query(conference_name)
    
    return {
        'search_query': search_query,
        'messages': [f'[SEARCH] Searching for: {conference_name}', f'[QUERY] {search_query}']
    }


def search_node(state: ConferenceState) -> Dict[str, Any]:
    """
    Search node - searches the web for conference information.
    
    Args:
        state: Current graph state
        
    Returns:
        Updated state with search results
    """
    search_query = state.get('search_query', '')
    conference_name = state.get('conference_name', '')
    
    if not search_query:
        return {
            'error': 'No search query available',
            'messages': ['[ERROR] No search query generated']
        }
    
    # Perform search
    results = search_tool.search(search_query, max_results=10)
    
    if not results:
        # Try alternative search
        alt_query = f"{conference_name} conference 2025"
        results = search_tool.search(alt_query, max_results=10)
    
    if not results:
        return {
            'error': 'No search results found',
            'messages': ['[ERROR] No search results found for the conference']
        }
    
    return {
        'search_results': results,
        'messages': [f'[OK] Found {len(results)} search results']
    }


def select_url_node(state: ConferenceState) -> Dict[str, Any]:
    """
    URL Selection node - selects the best URL from search results.
    
    Args:
        state: Current graph state
        
    Returns:
        Updated state with selected URL
    """
    results = state.get('search_results', [])
    conference_name = state.get('conference_name', '')
    
    if not results:
        return {
            'error': 'No search results to select from',
            'messages': ['[ERROR] No URLs available for selection']
        }
    
    # Select best URL
    selected_url = url_selector.select_best_url(results, conference_name)
    
    if not selected_url:
        return {
            'error': 'Could not select a suitable URL',
            'messages': ['[ERROR] Could not find a relevant conference URL']
        }
    
    return {
        'selected_url': selected_url,
        'messages': [f'[TARGET] Selected URL: {selected_url}']
    }


def scrape_node(state: ConferenceState) -> Dict[str, Any]:
    """
    Scraping node - scrapes the conference website for information.
    
    Args:
        state: Current graph state
        
    Returns:
        Updated state with scraped data
    """
    url = state.get('selected_url', '')
    
    if not url:
        return {
            'error': 'No URL to scrape',
            'messages': ['[ERROR] No URL available for scraping']
        }
    
    # Scrape the conference page
    try:
        scraped_data = web_scraper.scrape_conference(url, deep_scrape=True)
        
        if 'error' in scraped_data:
            return {
                'error': scraped_data['error'],
                'messages': [f'[ERROR] Scraping error: {scraped_data["error"]}']
            }
        
        return {
            'raw_html': scraped_data.get('extracted_text', ''),
            'extracted_text': scraped_data.get('extracted_text', ''),
            'messages': ['[WEB] Successfully scraped conference page']
        }
    except Exception as e:
        return {
            'error': str(e),
            'messages': [f'[ERROR] Scraping failed: {str(e)}']
        }


def extract_node(state: ConferenceState) -> Dict[str, Any]:
    """
    Extraction node - extracts structured information from scraped content.
    Uses LLM as PRIMARY method when API key is available for better accuracy.
    
    Args:
        state: Current graph state
        
    Returns:
        Updated state with structured conference info
    """
    url = state.get('selected_url', '')
    conference_name = state.get('conference_name', '')
    
    if not url:
        return {
            'error': 'No URL available for extraction',
            'messages': ['[ERROR] No URL for extraction']
        }
    
    # Re-scrape to get full structured data
    try:
        scraped_data = web_scraper.scrape_conference(url, deep_scrape=True)
        extracted_text = scraped_data.get('extracted_text', '') or state.get('extracted_text', '')
        
        # Initialize conference info with basic data
        conference_info: ConferenceInfo = {
            'name': conference_name,
            'full_name': scraped_data.get('full_name', conference_name),
            'url': url,
            'year': _extract_year(conference_name, scraped_data),
        }
        
        # PRIMARY METHOD: Use LLM extraction if API key is available
        # LLM is much better at understanding context and finding data
        llm_info = {}
        has_api_key = bool(os.getenv('GEMINI_API_KEY') or os.getenv('OPENAI_API_KEY'))
        
        if has_api_key and extracted_text:
            # Try LLM extraction - this should be the primary method
            llm_info = _extract_with_llm(extracted_text, conference_name)
        
        # Merge LLM extracted info (primary) with rule-based scraped info (fallback)
        fields_to_extract = [
            'abstract_deadline', 'submission_start', 'submission_deadline', 
            'notification_date', 'camera_ready_deadline', 'conference_dates',
            'registration_start', 'location', 'venue', 'main_tracks', 'side_tracks', 'workshops', 
            'tutorials', 'topics', 'organizers', 'keynote_speakers',
            'contact_email', 'submission_portal', 'travel_support', 
            'awards', 'registration_fees', 'acceptance_rate', 'review_process',
            'additional_info'
        ]
        
        for field in fields_to_extract:
            # Prefer LLM extracted data, fall back to rule-based
            if llm_info.get(field):
                conference_info[field] = llm_info[field]
            elif scraped_data.get(field):
                conference_info[field] = scraped_data[field]
            else:
                conference_info[field] = '' if field not in ['main_tracks', 'side_tracks', 'workshops', 'tutorials', 'topics', 'organizers', 'keynote_speakers'] else []
        
        return {
            'conference_info': conference_info,
            'messages': ['[DATA] Extracted conference information']
        }
    except Exception as e:
        return {
            'error': str(e),
            'messages': [f'[ERROR] Extraction failed: {str(e)}']
        }


def _extract_year(conference_name: str, scraped_data: Dict) -> str:
    """Extract year from conference name or scraped data."""
    import re
    # Try conference name first
    year_match = re.search(r'\b(20\d{2})\b', conference_name)
    if year_match:
        return year_match.group(1)
    
    # Try scraped data
    full_name = scraped_data.get('full_name', '')
    year_match = re.search(r'\b(20\d{2})\b', full_name)
    if year_match:
        return year_match.group(1)
    
    return ''


def _extract_with_llm(text: str, conference_name: str) -> Dict:
    """Use LLM (Gemini or OpenAI) to extract structured information from text."""
    try:
        llm = get_llm()
        if llm is None:
            return {}
        
        # Truncate text intelligently - keep more relevant content
        if len(text) > 8000:
            text = text[:8000]
        
        prompt = f"""You are an expert at extracting comprehensive conference information from webpages.
Extract ALL useful information about "{conference_name}" from the text below.

EXTRACTION PHILOSOPHY:
- Be thorough and smart - extract EVERYTHING that would be useful to researchers
- Look for financial information (fellowships, travel support, registration fees)
- Look for awards and recognitions (best paper, student awards)
- Look for submission details (portals, requirements, review process)
- Look for any other helpful information (page limits, acceptance rates, special programs)

EXTRACTION RULES:
1. Extract ONLY information explicitly stated in the text (no guessing)
2. Location = City, Country (e.g., "Vienna, Austria") - NOT person names
3. Dates = Full dates (e.g., "January 15, 2025", "May 3-6, 2025")
4. Topics = Research areas (e.g., "Machine Learning, NLP, Computer Vision")
5. Be intelligent about what's useful vs what's noise

CORE FIELDS:

1. abstract_deadline: Abstract submission deadline
2. submission_start: When submission portal opens
3. submission_deadline: Final paper deadline
4. notification_date: Decision notification date
5. camera_ready_deadline: Final version deadline
6. conference_dates: When conference happens - THIS IS CRITICAL! Look for date ranges like "April 23-27, 2026" or "May 3-6, 2025". This is when the actual conference event takes place, NOT submission deadlines.
7. registration_start: When registration opens (e.g., "December 20, 2025" or "Dec 20, 2025")
8. location: City, Country - MUST include FULL city name (e.g., "Rio de Janeiro, Brazil" NOT just "Janeiro, Brazil")
8. venue: Hotel/convention center name
9. main_tracks: Main conference tracks (comma-separated)
10. side_tracks: Workshops/tutorials/special sessions (comma-separated)
11. topics: Research areas (comma-separated, max 10 most important)
12. contact_email: Contact email address
13. organizers: Program chairs/organizers (names)

ADDITIONAL USEFUL INFO (extract if present):

14. submission_portal: URL to submission system (CMT, EasyChair, OpenReview, etc.)
15. travel_support: Travel grants/fellowships (e.g., "€500 for Europe, €1000 worldwide")
16. awards: Awards offered (e.g., "Best Paper Award $1000", "Student Travel Grants")
17. registration_fees: Registration costs (e.g., "Early: $500, Student: $200")
18. acceptance_rate: Historical acceptance rate if mentioned (e.g., "25% acceptance rate")
19. review_process: Review type (e.g., "Double blind", "Single blind", "Open peer review")
20. additional_info: Any OTHER useful details (page limits, templates, funding, special notes)

Text from webpage:
---
{text}
---

OUTPUT FORMAT (one field per line, extract everything useful):
abstract_deadline: [date or NOT_FOUND]
submission_start: [date or NOT_FOUND]
submission_deadline: [date or NOT_FOUND]
notification_date: [date or NOT_FOUND]
camera_ready_deadline: [date or NOT_FOUND]
conference_dates: [date range like "April 23-27, 2026" or NOT_FOUND]
registration_start: [date or NOT_FOUND]
location: [FULL City, Country like "Rio de Janeiro, Brazil" or NOT_FOUND]
venue: [name or NOT_FOUND]
main_tracks: [topics or NOT_FOUND]
side_tracks: [workshops or NOT_FOUND]
topics: [areas or NOT_FOUND]
contact_email: [email or NOT_FOUND]
organizers: [names or NOT_FOUND]
submission_portal: [URL or NOT_FOUND]
travel_support: [details or NOT_FOUND]
awards: [awards info or NOT_FOUND]
registration_fees: [costs or NOT_FOUND]
acceptance_rate: [rate or NOT_FOUND]
review_process: [type or NOT_FOUND]
additional_info: [other useful info or NOT_FOUND]
"""
        
        response = llm.invoke([HumanMessage(content=prompt)])
        
        # Parse response - be more lenient
        extracted = {}
        list_fields = ['topics', 'workshops', 'organizers', 'main_tracks', 'side_tracks', 'tutorials', 'keynote_speakers']
        
        # All fields we're looking for
        expected_fields = [
            'abstract_deadline', 'submission_start', 'submission_deadline', 
            'notification_date', 'camera_ready_deadline', 'conference_dates',
            'registration_start', 'location', 'venue', 'main_tracks', 'side_tracks', 'topics',
            'contact_email', 'organizers', 'submission_portal', 'travel_support',
            'awards', 'registration_fees', 'acceptance_rate', 'review_process',
            'additional_info'
        ]
        
        response_text = response.content
        lines = response_text.split('\n')
        
        for line in lines:
            line = line.strip()
            if not line or not ':' in line:
                continue
            
            # Split only on first colon
            parts = line.split(':', 1)
            if len(parts) != 2:
                continue
                
            key, value = parts
            key = key.strip().lower()
            value = value.strip()
            
            # Skip empty/placeholder values
            skip_values = ['not_found', 'not found', 'n/a', '[value or not_found]', '[date or not_found]', 
                          '[dates or not_found]', '[city, country or not_found]', '[topics or not_found]',
                          '[workshops or not_found]', '[names or not_found]', '[email or not_found]']
            if not value or value.lower() in skip_values or len(value) < 2:
                continue
            
            # Clean key name
            key = key.replace(' ', '_').replace('-', '_').strip('*').strip('#')
            
            # Remove markdown formatting and brackets
            value = value.strip('[]"\'*#`')
            
            # Handle list fields
            if key in list_fields:
                # Split by comma, semicolon, or newline
                items = []
                for separator in [',', ';', '\n']:
                    if separator in value:
                        items = [item.strip() for item in value.split(separator) if item.strip() and len(item.strip()) > 2]
                        break
                if not items and value:
                    items = [value]
                if items:
                    extracted[key] = items[:10]  # Limit to 10 items
            else:
                # Clean up date/text values
                if 'deadline' in key or 'date' in key:
                    value = ' '.join(value.split())  # Normalize whitespace
                if len(value) > 0 and len(value) < 500:  # Reasonable length
                    extracted[key] = value
        
        return extracted
        
    except Exception as e:
        print(f"[ERROR] LLM extraction failed: {e}")
        return {}


def output_node(state: ConferenceState) -> Dict[str, Any]:
    """
    Output node - saves the extracted information to CSV.
    
    Args:
        state: Current graph state
        
    Returns:
        Updated state with CSV path
    """
    conference_info = state.get('conference_info', {})
    
    if not conference_info:
        return {
            'error': 'No conference information to save',
            'messages': ['[ERROR] No data to save to CSV']
        }
    
    try:
        # Save to CSV
        csv_path = csv_handler.save_single(conference_info)
        
        return {
            'csv_path': csv_path,
            'messages': [f'[SAVE] Saved to: {csv_path}', '[OK] Conference scraping complete!']
        }
    except Exception as e:
        return {
            'error': str(e),
            'messages': [f'[ERROR] Failed to save CSV: {str(e)}']
        }


def should_continue(state: ConferenceState) -> str:
    """
    Conditional edge function to determine next node.
    
    Args:
        state: Current graph state
        
    Returns:
        Next node name or END
    """
    if state.get('error'):
        return 'error_handler'
    return 'continue'


def error_handler_node(state: ConferenceState) -> Dict[str, Any]:
    """
    Error handler node - handles errors gracefully.
    
    Args:
        state: Current graph state
        
    Returns:
        Updated state with error handling
    """
    error = state.get('error', 'Unknown error')
    
    return {
        'messages': [f'[WARN] Process encountered an error: {error}', '[RETRY] Please try again with a different conference name']
    }

