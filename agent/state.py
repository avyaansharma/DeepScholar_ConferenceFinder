"""
State definition for the Conference Scraper Agent.
Defines the typed state that flows through the LangGraph nodes.
"""

from typing import TypedDict, Optional, List, Annotated
from operator import add


class ConferenceInfo(TypedDict, total=False):
    """Structured conference information."""
    name: str
    full_name: str
    url: str
    year: str
    dates: str
    abstract_deadline: str
    submission_start: str
    submission_deadline: str
    notification_date: str
    camera_ready_deadline: str
    conference_dates: str
    registration_start: str
    location: str
    venue: str
    main_tracks: List[str]
    side_tracks: List[str]
    workshops: List[str]
    tutorials: List[str]
    topics: List[str]
    organizers: List[str]
    keynote_speakers: List[str]
    registration_info: str
    contact_email: str
    submission_portal: str
    travel_support: str
    awards: str
    registration_fees: str
    acceptance_rate: str
    review_process: str
    additional_info: str


class ConferenceState(TypedDict, total=False):
    """
    State schema for the Conference Scraper Agent.
    
    Attributes:
        conference_name: Input conference name from user
        search_query: Generated search query
        search_results: List of search results with URLs
        selected_url: The best URL selected for scraping
        raw_html: Raw HTML content from scraping
        extracted_text: Cleaned text from the page
        conference_info: Structured conference information
        csv_path: Path to the output CSV file
        error: Any error messages
        messages: List of status messages for tracking progress
    """
    conference_name: str
    search_query: str
    search_results: List[dict]
    selected_url: str
    raw_html: str
    extracted_text: str
    conference_info: ConferenceInfo
    csv_path: str
    error: Optional[str]
    messages: Annotated[List[str], add]

