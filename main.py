"""
Conference Scraper Agent - Main Entry Point

An agentic system built with LangGraph that scrapes conference information
from the web and exports it to CSV format.

Usage:
    python main.py "Conference Name"
    python main.py "ICML 2025"
    python main.py "NeurIPS 2024" --output my_output.csv
"""

import argparse
import sys
import os
from typing import Optional
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from dotenv import load_dotenv

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent.graph import create_conference_scraper_graph, visualize_graph
from agent.state import ConferenceState

# Load environment variables
load_dotenv()

# Fix Windows console encoding for emojis
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

# Initialize rich console with UTF-8 support
console = Console(force_terminal=True)


def display_results(state: dict) -> None:
    """Display the scraped results in a formatted table."""
    
    conference_info = state.get('conference_info', {})
    
    if not conference_info:
        console.print("[red]No conference information was extracted.[/red]")
        return
    
    # Create results table
    table = Table(title="Conference Information", show_header=True, header_style="bold magenta")
    table.add_column("Field", style="cyan", width=25)
    table.add_column("Value", style="green")
    
    # Add rows
    fields = [
        ('Name', 'name'),
        ('Full Name', 'full_name'),
        ('URL', 'url'),
        ('Year', 'year'),
        ('Conference Dates', 'conference_dates'),
        ('Submission Deadline', 'submission_deadline'),
        ('Notification Date', 'notification_date'),
        ('Camera Ready', 'camera_ready_deadline'),
        ('Location', 'location'),
        ('Venue', 'venue'),
        ('Contact', 'contact_email'),
    ]
    
    for display_name, key in fields:
        value = conference_info.get(key, '')
        if value:
            table.add_row(display_name, str(value)[:100])
    
    # Add list fields
    list_fields = [
        ('Main Tracks', 'main_tracks'),
        ('Side Tracks', 'side_tracks'),
        ('Workshops', 'workshops'),
        ('Tutorials', 'tutorials'),
        ('Topics', 'topics'),
        ('Keynote Speakers', 'keynote_speakers'),
        ('Organizers', 'organizers'),
    ]
    
    for display_name, key in list_fields:
        value = conference_info.get(key, [])
        if value:
            if isinstance(value, list):
                table.add_row(display_name, '; '.join(str(v)[:50] for v in value[:5]))
            else:
                table.add_row(display_name, str(value)[:100])
    
    console.print(table)
    
    # Display CSV path
    csv_path = state.get('csv_path')
    if csv_path:
        console.print(f"\n[green][OK] Data saved to:[/green] [bold]{csv_path}[/bold]")


def display_messages(messages: list) -> None:
    """Display progress messages."""
    for msg in messages:
        console.print(f"  {msg}")


def run_scraper(conference_name: str, output_file: Optional[str] = None) -> dict:
    """
    Run the conference scraper agent.
    
    Args:
        conference_name: Name of the conference to scrape
        output_file: Optional custom output file path
        
    Returns:
        Final state dictionary
    """
    console.print(Panel(
        f"[bold blue]Conference Scraper Agent[/bold blue]\n"
        f"Searching for: [green]{conference_name}[/green]",
        title="[AGENT] Started",
        border_style="blue"
    ))
    
    # Create the graph
    graph = create_conference_scraper_graph()
    
    # Initialize state
    initial_state: ConferenceState = {
        'conference_name': conference_name,
        'messages': []
    }
    
    # Run the graph with progress display
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("[cyan]Processing...", total=None)
        
        # Execute the graph
        final_state = graph.invoke(initial_state)
        
        progress.update(task, completed=True)
    
    # Display messages
    console.print("\n[bold]Process Log:[/bold]")
    display_messages(final_state.get('messages', []))
    
    # Display results
    console.print()
    display_results(final_state)
    
    return final_state


def run_interactive_mode():
    """Run the scraper in interactive mode."""
    console.print(Panel(
        "[bold]Welcome to the Conference Scraper Agent![/bold]\n\n"
        "Enter conference names to scrape their information.\n"
        "Type 'quit' or 'exit' to stop.\n"
        "Type 'graph' to see the workflow visualization.",
        title="[SEARCH] Interactive Mode",
        border_style="cyan"
    ))
    
    while True:
        try:
            conference_name = console.input("\n[bold cyan]Enter conference name:[/bold cyan] ").strip()
            
            if not conference_name:
                continue
            
            if conference_name.lower() in ['quit', 'exit', 'q']:
                console.print("[yellow]Goodbye![/yellow]")
                break
            
            if conference_name.lower() == 'graph':
                graph = create_conference_scraper_graph()
                console.print(visualize_graph(graph))
                continue
            
            run_scraper(conference_name)
            
        except KeyboardInterrupt:
            console.print("\n[yellow]Interrupted. Goodbye![/yellow]")
            break
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")


def run_batch_mode(conferences: list, output_file: Optional[str] = None):
    """Run the scraper for multiple conferences."""
    from utils.csv_handler import CSVHandler
    
    console.print(Panel(
        f"[bold]Batch Processing Mode[/bold]\n"
        f"Processing {len(conferences)} conferences",
        title="[BATCH] Mode",
        border_style="green"
    ))
    
    all_results = []
    
    for i, conf_name in enumerate(conferences, 1):
        console.print(f"\n[bold]━━━ Conference {i}/{len(conferences)}: {conf_name} ━━━[/bold]")
        
        try:
            result = run_scraper(conf_name)
            if result.get('conference_info'):
                all_results.append(result['conference_info'])
        except Exception as e:
            console.print(f"[red]Failed to process {conf_name}: {e}[/red]")
    
    # Save combined results
    if all_results:
        csv_handler = CSVHandler()
        combined_path = csv_handler.save_multiple(all_results, output_file)
        console.print(f"\n[green][OK] All results saved to:[/green] [bold]{combined_path}[/bold]")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Conference Scraper Agent - Scrape conference information from the web",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py "ICML 2025"
  python main.py "NeurIPS 2024" --output neurips.csv
  python main.py --interactive
  python main.py --batch "ICML 2025" "NeurIPS 2024" "CVPR 2025"
  python main.py --show-graph
        """
    )
    
    parser.add_argument(
        'conference',
        nargs='?',
        help='Name of the conference to scrape'
    )
    
    parser.add_argument(
        '-o', '--output',
        help='Output CSV file path'
    )
    
    parser.add_argument(
        '-i', '--interactive',
        action='store_true',
        help='Run in interactive mode'
    )
    
    parser.add_argument(
        '-b', '--batch',
        nargs='+',
        help='Process multiple conferences in batch mode'
    )
    
    parser.add_argument(
        '--show-graph',
        action='store_true',
        help='Display the workflow graph visualization'
    )
    
    args = parser.parse_args()
    
    # Show graph visualization
    if args.show_graph:
        graph = create_conference_scraper_graph()
        console.print(visualize_graph(graph))
        return
    
    # Interactive mode
    if args.interactive:
        run_interactive_mode()
        return
    
    # Batch mode
    if args.batch:
        run_batch_mode(args.batch, args.output)
        return
    
    # Single conference mode
    if args.conference:
        run_scraper(args.conference, args.output)
        return
    
    # No arguments - show help or run interactive
    parser.print_help()
    console.print("\n[yellow]Tip: Use --interactive for interactive mode[/yellow]")


if __name__ == "__main__":
    main()

