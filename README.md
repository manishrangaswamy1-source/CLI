# RepoSentry

Autonomous local Git and codebase auditor CLI powered by `asyncio`, `rich`, and the raw `groq` SDK (`openai/gpt-oss-20b`).

## Quick Start

```bash
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env
# Add your GROQ_API_KEY to .env
python -m src.cli "Audit this repository for security risks, hardcoded secrets, and error-handling gaps."