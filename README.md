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
```

2. **Create a virtual environment** (recommended):
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

3. **Install dependencies**:
```bash
pip install -r requirements.txt
```

4. **Set up environment variables** (optional):
```bash
# Copy the example env file
cp .env.example .env

# Edit .env and add your OpenAI API key if you want LLM-enhanced extraction
```

## 💻 Usage

### Single Conference

```bash
# Basic usage
python main.py "ICML 2025"

# With custom output file
python main.py "NeurIPS 2024" --output my_conference.csv
```

### Interactive Mode

```bash
python main.py --interactive
```

In interactive mode:
- Enter conference names one by one
- Type `graph` to see the workflow visualization
- Type `quit` or `exit` to stop

### Batch Processing

```bash
python main.py --batch "ICML 2025" "NeurIPS 2024" "CVPR 2025" "ICLR 2025"
```

### View Workflow Graph

```bash
python main.py --show-graph
```

## 🏗️ Architecture

The agent follows a LangGraph workflow with these nodes:

```
┌─────────┐
│  START  │
└────┬────┘
     │
     ▼
┌──────────────┐
│    INPUT     │  ← Validates input, generates search query
└──────┬───────┘
       │
       ▼
┌──────────────┐
│    SEARCH    │  ← Searches web for conference URLs
└──────┬───────┘
       │
       ▼
┌──────────────┐
│  SELECT URL  │  ← Selects best URL from results
└──────┬───────┘
       │
       ▼
┌──────────────┐
│    SCRAPE    │  ← Scrapes conference website
└──────┬───────┘
       │
       ▼
┌──────────────┐
│   EXTRACT    │  ← Extracts structured information
└──────┬───────┘
       │
       ▼
┌──────────────┐
│    OUTPUT    │  ← Saves to CSV
└──────┬───────┘
       │
       ▼
┌─────────┐
│   END   │
└─────────┘
```

## 📁 Project Structure

```
Agent Scraper/
├── main.py                 # Entry point
├── requirements.txt        # Dependencies
├── .env.example           # Environment variables template
├── README.md              # This file
├── agent/
│   ├── __init__.py
│   ├── state.py           # State definitions
│   ├── nodes.py           # LangGraph nodes
│   ├── graph.py           # Workflow definition
│   └── tools.py           # Search and selection tools
├── utils/
│   ├── __init__.py
│   ├── scraper.py         # Web scraping utilities
│   └── csv_handler.py     # CSV output handling
└── output/                # Generated CSV files
```

## 🔧 Configuration

### With Gemini API (Recommended - Enhanced Extraction)

Set your Gemini API key in `.env`:
```
GEMINI_API_KEY=your_gemini_api_key_here
```

This enables LLM-powered extraction using Google's Gemini 1.5 Flash for better accuracy on complex pages.

### With OpenAI API (Alternative)

If you prefer OpenAI, set your API key in `.env`:
```
OPENAI_API_KEY=sk-...
```

**Note:** The agent will prefer Gemini if both keys are present.

### Without API Key

The agent works without any API keys using rule-based extraction with regex patterns. This mode is:
- Completely free
- No external API dependencies
- Slightly less accurate on unusual page layouts

## 📊 Output Format

CSV files are saved to the `output/` directory with this structure:

```csv
name,full_name,url,year,conference_dates,submission_deadline,...
ICML 2025,"International Conference on Machine Learning",https://icml.cc,2025,"July 13-19, 2025","February 1, 2025",...
```

## 🛠️ Extending the Agent

### Adding New Extraction Fields

1. Update `ConferenceInfo` in `agent/state.py`
2. Add extraction logic in `utils/scraper.py`
3. Update `COLUMNS` in `utils/csv_handler.py`

### Adding New Search Providers

Modify `agent/tools.py` to add alternative search backends (Google, Bing, etc.)

### Custom Node Logic

Add new nodes in `agent/nodes.py` and update the graph in `agent/graph.py`

## ⚠️ Limitations

- Relies on consistent HTML structure of conference websites
- Some dynamically loaded content may not be captured
- Rate limiting applies to avoid overloading servers
- Search results depend on DuckDuckGo availability

## 📝 Example Output

```
📋 Conference Information
┏━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Field                ┃ Value                                        ┃
┡━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Name                 │ ICML 2025                                    │
│ Full Name            │ International Conference on Machine Learning │
│ URL                  │ https://icml.cc/2025                         │
│ Conference Dates     │ July 13-19, 2025                             │
│ Submission Deadline  │ February 1, 2025                             │
│ Location             │ Vancouver, Canada                            │
│ Main Tracks          │ Deep Learning; Reinforcement Learning; ...   │
└──────────────────────┴──────────────────────────────────────────────┘

✅ Data saved to: output/ICML_2025_20241212_143022.csv
```

## 🤝 Contributing

Feel free to extend and improve the agent! Key areas for contribution:
- Additional extraction patterns
- Support for more conference website layouts
- Alternative search providers
- Enhanced LLM prompts

## 📄 License

MIT License - Feel free to use and modify!

