# The Adaptive Cognitive TutorVision - Psychology Engine (Mockup)

This repository contains the standalone hackathon mockup for **Pillar B: The Psychological Engine**.

## Architecture Setup

### Prerequisites
1. **Python 3.10+** installed.
2. **PostgreSQL** running locally on port 5432.
3. **Ollama** installed locally with the `gemma:2b` or `gemma:7b` (or 3/4b if supported) model pulled.
   - Run: `ollama run gemma:2b` to ensure it's available.

### Setup Instructions
1. Navigate to this directory: `cd c:\Users\ASUS\OneDrive\Bureau\404\psychology-engine`
2. Ensure your virtual environment is activated: `.\venv\Scripts\activate` (or recreate using `python -m venv venv && pip install -r requirements.txt`)
3. Install dependencies if not already done: `pip install Flask Flask-SQLAlchemy psycopg2-binary python-dotenv requests mcp`
4. Create the target PostgreSQL database using pgAdmin or psql:
   ```sql
   CREATE DATABASE cognitive_tutor_db;
   ```
5. Update `.env` with your actual Postgres credentials if they differ from the default (`postgres:postgres`).

### Running the Services
Since this is a decoupled architecture, you run these pieces as independent services:

**1. The Receiver API (Flask)**
Receives the interaction events from the frontend and acts as the short-term memory processor.
```bash
python app.py
```

**2. The Frontend Mock (Simulated user interactions)**
- Open `frontend/index.html` in any web browser.
- Scroll around, wait on specific paragraphs, open new tabs to generate realistic behavioral data.
- Watch your browser console and the Flask terminal to verify the 5-second JSON batches are hitting the database.

**3. The Psychological Agent Loop (Ollama integration)**
Reads the short-term aggregated memory from the DB and queries the Gemma model to infer cognitive states (FATIGUE, CONFUSION, etc.)
```bash
python agent_loop.py
```

**4. The MCP Server (The Handshake)**
Exposes the tools to your teammate's application.
```bash
python mcp_server.py
```
This script uses `fastmcp` which implements the standard Model Context Protocol interface.

## Hackathon Pitch Highlights
- **Privacy First**: 100% of event tracking and LLM inference is handled completely locally on-device. No external API calls.
- **Efficient Compute**: Uses Javascript debouncing and Flask aggregation heuristics (velocity = math) to calculate fast data, reserving the LLM only for high-level cognitive determination to ensure $\le$ 5B model stability.
- **Standardized Handshake**: Utilizes MCP to neatly sever the UI layer from the AI brain.
