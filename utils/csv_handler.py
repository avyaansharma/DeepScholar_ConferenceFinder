"""
CSV Handler for Conference Information Output.
Handles saving scraped conference data to CSV format.
"""

import csv
import os
from datetime import datetime
from typing import Dict, List, Optional
import pandas as pd


class CSVHandler:
    """
    Handles CSV operations for conference data.
    """
    
    # Define the columns for the CSV output
    COLUMNS = [
        'name',
        'full_name',
        'url',
        'year',
        'conference_dates',
        'registration_start',
        'abstract_deadline',
        'submission_start',
        'submission_deadline',
        'notification_date',
        'camera_ready_deadline',
        'location',
        'venue',
        'main_tracks',
        'side_tracks',
        'workshops',
        'tutorials',
        'topics',
        'keynote_speakers',
        'organizers',
        'submission_portal',
        'travel_support',
        'awards',
        'registration_fees',
        'acceptance_rate',
        'review_process',
        'registration_info',
        'contact_email',
        'additional_info',
        'scraped_at'
    ]
    
    def __init__(self, output_dir: str = "output"):
        """
        Initialize CSV handler.
        
        Args:
            output_dir: Directory to save CSV files
        """
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
    
    def _flatten_value(self, value) -> str:
        """
        Flatten a value for CSV output.
        
        Args:
            value: Value to flatten (can be string, list, or dict)
            
        Returns:
            String representation suitable for CSV
        """
        if value is None:
            return ""
        elif isinstance(value, list):
            # Join list items with semicolons
            return "; ".join(str(item) for item in value if item)
        elif isinstance(value, dict):
            # Convert dict to key=value pairs
            return "; ".join(f"{k}={v}" for k, v in value.items() if v)
        else:
            return str(value)
    
    def _prepare_row(self, conference_info: Dict) -> Dict:
        """
        Prepare a conference info dictionary for CSV output.
        
        Args:
            conference_info: Raw conference information
            
        Returns:
            Dictionary with flattened values ready for CSV
        """
        row = {}
        for col in self.COLUMNS:
            if col == 'scraped_at':
                row[col] = datetime.now().isoformat()
            else:
                value = conference_info.get(col)
                row[col] = self._flatten_value(value)
        return row
    
    def save_single(self, conference_info: Dict, filename: Optional[str] = None) -> str:
        """
        Save a single conference's information to CSV.
        
        Args:
            conference_info: Conference information dictionary
            filename: Optional custom filename
            
        Returns:
            Path to the saved CSV file
        """
        if filename is None:
            # Generate filename from conference name
            conf_name = conference_info.get('name', 'conference')
            safe_name = "".join(c if c.isalnum() or c in (' ', '-', '_') else '_' for c in conf_name)
            safe_name = safe_name.replace(' ', '_')[:50]
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"{safe_name}_{timestamp}.csv"
        
        filepath = os.path.join(self.output_dir, filename)
        
        row = self._prepare_row(conference_info)
        
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=self.COLUMNS)
            writer.writeheader()
            writer.writerow(row)
        
        return filepath
    
    def save_multiple(self, conferences: List[Dict], filename: Optional[str] = None) -> str:
        """
        Save multiple conferences' information to a single CSV.
        
        Args:
            conferences: List of conference information dictionaries
            filename: Optional custom filename
            
        Returns:
            Path to the saved CSV file
        """
        if filename is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"conferences_{timestamp}.csv"
        
        filepath = os.path.join(self.output_dir, filename)
        
        rows = [self._prepare_row(conf) for conf in conferences]
        
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=self.COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        
        return filepath
    
    def append_to_existing(self, conference_info: Dict, filepath: str) -> str:
        """
        Append a conference to an existing CSV file.
        
        Args:
            conference_info: Conference information dictionary
            filepath: Path to existing CSV file
            
        Returns:
            Path to the updated CSV file
        """
        row = self._prepare_row(conference_info)
        
        file_exists = os.path.exists(filepath)
        
        with open(filepath, 'a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=self.COLUMNS)
            if not file_exists:
                writer.writeheader()
            writer.writerow(row)
        
        return filepath
    
    def load_existing(self, filepath: str) -> List[Dict]:
        """
        Load existing conference data from CSV.
        
        Args:
            filepath: Path to CSV file
            
        Returns:
            List of conference dictionaries
        """
        if not os.path.exists(filepath):
            return []
        
        df = pd.read_csv(filepath)
        return df.to_dict('records')
    
    def generate_summary_report(self, filepath: str) -> str:
        """
        Generate a summary report from a CSV file.
        
        Args:
            filepath: Path to CSV file
            
        Returns:
            Summary report as string
        """
        if not os.path.exists(filepath):
            return "No data file found."
        
        df = pd.read_csv(filepath)
        
        report = []
        report.append(f"Conference Data Summary")
        report.append("=" * 50)
        report.append(f"Total conferences: {len(df)}")
        report.append(f"")
        
        for idx, row in df.iterrows():
            report.append(f"Conference {idx + 1}: {row.get('name', 'N/A')}")
            report.append(f"  Full Name: {row.get('full_name', 'N/A')}")
            report.append(f"  URL: {row.get('url', 'N/A')}")
            report.append(f"  Dates: {row.get('conference_dates', 'N/A')}")
            report.append(f"  Location: {row.get('location', 'N/A')}")
            report.append(f"  Submission Deadline: {row.get('submission_deadline', 'N/A')}")
            report.append("")
        
        return "\n".join(report)

