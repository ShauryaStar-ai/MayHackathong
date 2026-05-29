# ⚡ Vitality — Full-Picture Wellness Tracker

A Streamlit app that tracks daily health metrics — including sexual health — and uses Claude AI to detect patterns and correlations over time.

## Features

- **Daily check-in** — sleep, energy, focus, mood, stress, exercise, nutrition, symptoms, and sexual health
- **AI Pattern Insights** — Claude analyzes your logs and finds correlations (e.g. "your focus is 23% higher on abstinent days")
- **Interactive Charts** — energy/focus/mood trends, sleep bars, sexual activity overlays
- **AI Chat** — ask questions about your data in natural language
- **Streak Tracker** — logging, exercise, and abstinence streaks
- **Doctor Report** — generate a shareable clinical summary with one click

## Setup

1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set your Anthropic API key** (one of these options):
   - Add it in the app sidebar after launching
   - Or set the environment variable:
     ```bash
     export ANTHROPIC_API_KEY=sk-ant-...
     ```

3. **Run the app**
   ```bash
   streamlit run app.py
   ```

4. Open [http://localhost:8501](http://localhost:8501) in your browser

## Data

All data is stored locally in `vitality_logs.json` — nothing leaves your machine except Claude API calls.
