# 🤖 Conference Scraper Agent

An agentic system built with **LangGraph** that automatically searches for academic conferences/journals, scrapes their websites, and extracts important information into a structured CSV format.

## 🌟 Features

- **Agentic Workflow**: Built on LangGraph with distinct nodes for each task
- **Intelligent Search**: Uses DuckDuckGo to find official conference websites
- **Smart URL Selection**: Automatically selects the most relevant URL from search results
- **Deep Scraping**: Follows internal links to gather comprehensive information
- **Structured Output**: Exports data to CSV with consistent formatting
- **Optional LLM Enhancement**: Uses OpenAI GPT for improved extraction when API key is available
- **Interactive Mode**: Run multiple queries in a session
- **Batch Processing**: Process multiple conferences at once

## 📋 Information Extracted

| Field | Description |
|-------|-------------|
| Conference Name | Short name (e.g., ICML 2025) |
| Full Name | Complete conference title |
| URL | Official website URL |
| Conference Dates | When the conference takes place |
| Submission Deadline | Paper submission deadline |
| Notification Date | Author notification date |
| Camera Ready Deadline | Final version deadline |
| Location | City, Country |
| Venue | Specific venue/hotel |
| Main Tracks | Primary research tracks |
| Side Tracks | Secondary/special tracks |
| Workshops | Associated workshops |
| Tutorials | Tutorial sessions |
| Topics | Research topics of interest |
| Keynote Speakers | Invited speakers |
| Organizers | Conference committee |
| Contact | Contact email |

## 🚀 Installation

1. **Clone or navigate to the project directory**:
```bash
cd "Agent Scraper"
# deepscholar — Conference Finder

I built this small project to quickly find and extract key information about academic conferences. I call it the "deepscholar conference finder" — a lightweight scraper and extractor that saves structured conference data to CSV so I can analyze deadlines, dates, locations, and more without hunting through dozens of sites.

## What it does

- Searches the web for official conference pages
- Chooses the most relevant URL from search results
- Scrapes the conference site (follows internal links where helpful)
- Extracts structured fields (dates, deadlines, venue, tracks, etc.)
- Saves tidy CSVs to the `output/` folder
- Optional LLM-enhanced extraction if you provide API keys

## Extracted fields (typical)

- Conference short name (e.g., ICML 2025)
- Full conference title
- Official URL
- Year and conference dates
- Paper submission deadline
- Notification / camera-ready deadlines
- Location and venue
- Tracks, workshops, tutorials
- Topics and keynote speakers
- Contact / organizer info

## Quick install

From the project root:

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate
pip install -r requirements.txt
```

If you want LLM-powered extraction, copy `.env.example` to `.env` and add your `GEMINI_API_KEY` or `OPENAI_API_KEY`.

## How I use it (examples)

Single conference:

```bash
python main.py "NeurIPS 2025"
```

Save to a custom file:

```bash
python main.py "NeurIPS 2025" --output my_neurips.csv
```

Interactive mode (enter names one-by-one):

```bash
python main.py --interactive
```

Batch mode:

```bash
python main.py --batch "ICML 2025" "CVPR 2025" "NeurIPS 2025"
```

Show internal workflow graph:

```bash
python main.py --show-graph
```

## Notes on configuration

- If `GEMINI_API_KEY` is present in `.env`, the code will prefer Gemini for LLM-assisted extraction.
- `OPENAI_API_KEY` is supported as an alternative.
- The tool works without any API keys using rule-based extraction (regex / heuristics), which is fully offline and free.

## Output

CSVs are written to the `output/` directory. Typical header looks like:

```csv
name,full_name,url,year,conference_dates,submission_deadline,notification_date,location,venue,...
```

I name files with the conference and a timestamp so I can keep track of multiple runs.

## Project layout

```
deepscholar/                # repo root (this project)
├── main.py                 # CLI entrypoint
├── requirements.txt
├── .env.example
├── README.md               # (this file)
├── agent/
│   ├── __init__.py
│   ├── state.py
│   ├── nodes.py
│   ├── graph.py
│   └── tools.py
├── utils/
│   ├── scraper.py
│   └── csv_handler.py
└── output/                 # generated CSVs
```

## Extending it (how I usually do it)

1. Add fields to `agent/state.py`'s `ConferenceInfo` dataclass
2. Update scraping/extraction logic in `utils/scraper.py`
3. Append columns in `utils/csv_handler.py`

If you want new search providers, add them to `agent/tools.py` and wire the node in `agent/graph.py`.

## Limitations and tips

- Some conference sites use dynamic JS; those pages may miss data unless content is server-rendered or accessible via linked pages.
- The rule-based extractor is fast and free but sometimes needs extra patterns for odd site layouts.
- Respect robots.txt and rate limits if you plan to run large batches.

## License

I use the MIT License for my personal projects — use and adapt freely.

---

If you want, I can also:

- Update references in other files to replace the old project name
- Add a short contributing guide or sample `.env` with masked keys

Enjoy — and tell me if you want the README more formal or shorter.
This enables LLM-powered extraction using Google's Gemini 1.5 Flash for better accuracy on complex pages.

