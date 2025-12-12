"""
LangGraph Workflow Definition for the Conference Scraper Agent.
Defines the agentic workflow with nodes and edges.
"""

from langgraph.graph import StateGraph, END
from typing import Literal

from .state import ConferenceState
from .nodes import (
    input_node,
    search_node,
    select_url_node,
    scrape_node,
    extract_node,
    output_node,
    error_handler_node,
)


def create_conference_scraper_graph() -> StateGraph:
    """
    Create and compile the conference scraper workflow graph.
    
    The workflow follows this pattern:
    1. Input Node: Validates input and generates search query
    2. Search Node: Searches the web for conference URLs
    3. Select URL Node: Selects the best URL from results
    4. Scrape Node: Scrapes the conference website
    5. Extract Node: Extracts structured information
    6. Output Node: Saves data to CSV
    
    Returns:
        Compiled StateGraph ready for execution
    """
    # Initialize the graph with state schema
    workflow = StateGraph(ConferenceState)
    
    # Add nodes
    workflow.add_node("input", input_node)
    workflow.add_node("search", search_node)
    workflow.add_node("select_url", select_url_node)
    workflow.add_node("scrape", scrape_node)
    workflow.add_node("extract", extract_node)
    workflow.add_node("output", output_node)
    workflow.add_node("error_handler", error_handler_node)
    
    # Define conditional routing function
    def route_after_input(state: ConferenceState) -> Literal["search", "error_handler"]:
        if state.get('error'):
            return "error_handler"
        return "search"
    
    def route_after_search(state: ConferenceState) -> Literal["select_url", "error_handler"]:
        if state.get('error'):
            return "error_handler"
        return "select_url"
    
    def route_after_select(state: ConferenceState) -> Literal["scrape", "error_handler"]:
        if state.get('error'):
            return "error_handler"
        return "scrape"
    
    def route_after_scrape(state: ConferenceState) -> Literal["extract", "error_handler"]:
        if state.get('error'):
            return "error_handler"
        return "extract"
    
    def route_after_extract(state: ConferenceState) -> Literal["output", "error_handler"]:
        if state.get('error'):
            return "error_handler"
        return "output"
    
    # Set entry point
    workflow.set_entry_point("input")
    
    # Add conditional edges
    workflow.add_conditional_edges(
        "input",
        route_after_input,
        {
            "search": "search",
            "error_handler": "error_handler"
        }
    )
    
    workflow.add_conditional_edges(
        "search",
        route_after_search,
        {
            "select_url": "select_url",
            "error_handler": "error_handler"
        }
    )
    
    workflow.add_conditional_edges(
        "select_url",
        route_after_select,
        {
            "scrape": "scrape",
            "error_handler": "error_handler"
        }
    )
    
    workflow.add_conditional_edges(
        "scrape",
        route_after_scrape,
        {
            "extract": "extract",
            "error_handler": "error_handler"
        }
    )
    
    workflow.add_conditional_edges(
        "extract",
        route_after_extract,
        {
            "output": "output",
            "error_handler": "error_handler"
        }
    )
    
    # Add edges to END
    workflow.add_edge("output", END)
    workflow.add_edge("error_handler", END)
    
    # Compile and return
    return workflow.compile()


def visualize_graph(graph: StateGraph) -> str:
    """
    Generate ASCII visualization of the graph.
    
    Args:
        graph: The compiled StateGraph
        
    Returns:
        ASCII representation of the graph
    """
    visualization = """
    ┌─────────────────────────────────────────────────────────┐
    │           Conference Scraper Agent Workflow             │
    └─────────────────────────────────────────────────────────┘
    
                         ┌─────────┐
                         │  START  │
                         └────┬────┘
                              │
                              ▼
                       ┌──────────────┐
                       │    INPUT     │
                       │   (validate) │
                       └──────┬───────┘
                              │
                    ┌─────────┴─────────┐
                    │                   │
                    ▼                   ▼
             ┌──────────────┐    ┌─────────────┐
             │    SEARCH    │    │    ERROR    │
             │   (web)      │    │   HANDLER   │──────┐
             └──────┬───────┘    └─────────────┘      │
                    │                                  │
                    ▼                                  │
             ┌──────────────┐                          │
             │  SELECT URL  │                          │
             │   (best)     │                          │
             └──────┬───────┘                          │
                    │                                  │
                    ▼                                  │
             ┌──────────────┐                          │
             │    SCRAPE    │                          │
             │  (content)   │                          │
             └──────┬───────┘                          │
                    │                                  │
                    ▼                                  │
             ┌──────────────┐                          │
             │   EXTRACT    │                          │
             │   (info)     │                          │
             └──────┬───────┘                          │
                    │                                  │
                    ▼                                  │
             ┌──────────────┐                          │
             │    OUTPUT    │                          │
             │    (CSV)     │                          │
             └──────┬───────┘                          │
                    │                                  │
                    └───────────────┬──────────────────┘
                                    │
                                    ▼
                              ┌─────────┐
                              │   END   │
                              └─────────┘
    """
    return visualization

