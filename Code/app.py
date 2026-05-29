import streamlit as st
import json
import os
from datetime import date, datetime, timedelta
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from anthropic import Anthropic

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Vitality",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;600&family=DM+Mono:wght@400;500&display=swap');

  html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }

  .main { background: #0e0e11; }
  .block-container { padding: 2rem 3rem 3rem; max-width: 1100px; }

  /* Header */
  .vitality-header { 
    display: flex; align-items: baseline; gap: 14px; margin-bottom: 2rem; 
    border-bottom: 0.5px solid #2a2a30; padding-bottom: 1.25rem;
  }
  .vitality-title { font-size: 28px; font-weight: 600; color: #f0f0f5; letter-spacing: -0.5px; }
  .vitality-sub { font-size: 14px; color: #666; font-weight: 400; }

  /* Metric cards */
  .metric-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 1.5rem; }
  .metric-card {
    background: #16161c; border: 0.5px solid #2a2a30;
    border-radius: 12px; padding: 1rem 1.25rem;
  }
  .metric-label { font-size: 11px; color: #666; font-weight: 500; letter-spacing: 0.06em; text-transform: uppercase; margin-bottom: 4px; }
  .metric-value { font-size: 26px; font-weight: 600; color: #f0f0f5; }
  .metric-unit { font-size: 12px; color: #555; margin-top: 2px; }

  /* Section titles */
  .section-title { font-size: 11px; font-weight: 600; color: #555; letter-spacing: 0.08em; text-transform: uppercase; margin-bottom: 0.75rem; }

  /* AI insight box */
  .ai-box {
    background: #16161c; border: 0.5px solid #2a2a30;
    border-left: 2px solid #378ADD; border-radius: 12px; padding: 1.25rem 1.5rem;
    margin: 1rem 0;
  }
  .ai-header { font-size: 10px; font-weight: 600; color: #378ADD; letter-spacing: 0.08em; text-transform: uppercase; margin-bottom: 8px; }
  .ai-body { font-size: 14px; color: #c0c0cc; line-height: 1.7; }

  /* Correlation bars */
  .corr-item { display: flex; align-items: flex-start; gap: 12px; margin-bottom: 14px; }
  .corr-badge { 
    padding: 3px 10px; border-radius: 20px; font-size: 12px; font-weight: 600; 
    min-width: 48px; text-align: center; flex-shrink: 0; margin-top: 2px;
  }
  .badge-green { background: #0f2e1a; color: #4ade80; }
  .badge-red { background: #2e0f0f; color: #f87171; }
  .corr-label { font-size: 13px; color: #c0c0cc; font-weight: 500; }
  .corr-sub { font-size: 12px; color: #555; }

  /* Streaks */
  .streak-box { 
    background: #16161c; border: 0.5px solid #2a2a30; border-radius: 12px; 
    padding: 1rem 1.25rem; text-align: center; 
  }
  .streak-num { font-size: 40px; font-weight: 700; color: #f0f0f5; }
  .streak-label { font-size: 12px; color: #666; }

  /* Report */
  .report-section { 
    background: #16161c; border: 0.5px solid #2a2a30; border-radius: 12px;
    padding: 1.25rem 1.5rem; margin-bottom: 10px;
  }
  .report-tag { font-size: 10px; font-weight: 600; color: #888; letter-spacing: 0.06em; text-transform: uppercase; margin-bottom: 6px; }
  .report-text { font-size: 14px; color: #c0c0cc; line-height: 1.7; }

  /* Streamlit overrides */
  .stSlider > div > div > div { background: #2a2a30 !important; }
  div[data-testid="stSlider"] label { color: #aaa !important; }
  .stSelectbox label, .stRadio label { color: #aaa !important; font-size: 13px !important; }
  .stButton > button {
    background: #f0f0f5 !important; color: #0e0e11 !important;
    border: none !important; border-radius: 10px !important;
    font-weight: 600 !important; font-family: 'DM Sans' !important;
    padding: 0.6rem 1.5rem !important; font-size: 14px !important;
    width: 100%;
  }
  .stButton > button:hover { background: #d0d0d8 !important; }
  div[data-testid="stTabs"] button { color: #888 !important; font-family: 'DM Sans' !important; }
  div[data-testid="stTabs"] button[aria-selected="true"] { color: #f0f0f5 !important; }
  .stTextArea textarea { background: #16161c !important; color: #c0c0cc !important; border: 0.5px solid #2a2a30 !important; }
  hr { border-color: #2a2a30 !important; }
  p, li { color: #c0c0cc; }
</style>
""", unsafe_allow_html=True)

# ── Data helpers ───────────────────────────────────────────────────────────────
DATA_FILE = "vitality_logs.json"

def load_logs():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE) as f:
            return json.load(f)
    return []

def save_logs(logs):
    with open(DATA_FILE, "w") as f:
        json.dump(logs, f, indent=2)

def logs_to_df(logs):
    if not logs:
        return pd.DataFrame()
    df = pd.DataFrame(logs)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")
    return df

def avg_or_none(vals):
    vals = [v for v in vals if v is not None]
    return round(sum(vals)/len(vals), 1) if vals else None

# ── Claude helpers ────────────────────────────────────────────────────────────
def get_client():
    key = os.environ.get("ANTHROPIC_API_KEY") or st.session_state.get("api_key", "")
    if not key:
        return None
    return Anthropic(api_key=key)

def build_insight_prompt(logs_subset, include_sexual=True):
    lines = []
    for l in logs_subset:
        line = (f"{l['date']}: sleep={l['sleep']}h energy={l['energy']}/10 "
                f"focus={l['focus']}/10 mood={l['mood']}/10 stress={l['stress']}/10 "
                f"exercise={l['exercise']} nutrition={l['nutrition']}")
        if include_sexual:
            line += f" sexual_activity={l['sexual_activity']}"
            if l['sexual_activity'] == 'Yes':
                line += f" frequency={l.get('frequency','1x')} post_feeling={l.get('post_feeling','neutral')}"
        syms = l.get("symptoms", [])
        if syms:
            line += f" symptoms=[{', '.join(syms)}]"
        lines.append(line)

    return (
        "You are a wellness pattern analyst. Analyze this person's daily health log and "
        "identify meaningful correlations and patterns. Be specific, data-driven, and empathetic. "
        "Focus on: energy levels, sleep quality, focus, mood, stress, and how sexual activity may "
        "correlate with next-day energy/focus/mood. Treat sexual activity as a neutral health variable "
        "like exercise — no moralizing. Give 3-4 concise, actionable insights as short paragraphs. "
        "No markdown headers, no bullet points.\n\nData:\n" + "\n".join(lines)
    )

def build_report_prompt(logs_subset, include_sexual=True):
    lines = []
    for l in logs_subset:
        line = (f"{l['date']}: sleep={l['sleep']}h energy={l['energy']} "
                f"focus={l['focus']} mood={l['mood']} stress={l['stress']} "
                f"exercise={l['exercise']} nutrition={l['nutrition']}")
        if include_sexual:
            line += f" sexual_activity={l['sexual_activity']}"
            if l['sexual_activity'] == 'Yes':
                line += f" post_feeling={l.get('post_feeling','neutral')}"
        syms = l.get("symptoms", [])
        if syms:
            line += f" symptoms=[{', '.join(syms)}]"
        lines.append(line)

    sexual_section = ", 4) Sexual health patterns and correlation with energy/mood" if include_sexual else ""
    return (
        f"You are a medical documentation assistant. Generate a concise wellness summary report "
        f"for a doctor's appointment based on {len(logs_subset)} days of self-tracked data. "
        f"Use clear clinical language. Include: 1) Sleep, energy, mood, and focus trends, "
        f"2) Notable symptoms and frequency, 3) Lifestyle factors (exercise, nutrition)"
        f"{sexual_section}. End with 2-3 suggested discussion points. "
        f"Format as short labeled paragraphs (no markdown). Under 350 words.\n\nData:\n" + "\n".join(lines)
    )

# ── Plotly theme ──────────────────────────────────────────────────────────────
PLOT_BG = "#0e0e11"
PAPER_BG = "#0e0e11"
GRID_COLOR = "#1e1e24"
TEXT_COLOR = "#888"

def base_layout(title=""):
    return dict(
        plot_bgcolor=PLOT_BG,
        paper_bgcolor=PAPER_BG,
        font=dict(family="DM Sans", color=TEXT_COLOR, size=12),
        title=dict(text=title, font=dict(size=13, color="#aaa"), x=0),
        margin=dict(l=0, r=0, t=30 if title else 10, b=0),
        xaxis=dict(gridcolor=GRID_COLOR, showline=False, tickcolor="#444"),
        yaxis=dict(gridcolor=GRID_COLOR, showline=False, tickcolor="#444"),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=12)),
    )

# ── Session state init ────────────────────────────────────────────────────────
if "logs" not in st.session_state:
    st.session_state.logs = load_logs()
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

logs = st.session_state.logs
df = logs_to_df(logs)

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="vitality-header">
  <span class="vitality-title">⚡ Vitality</span>
  <span class="vitality-sub">Your full-picture wellness tracker</span>
</div>
""", unsafe_allow_html=True)

# ── API key (sidebar) ─────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### Settings")
    api_key_input = st.text_input("Anthropic API Key", type="password",
                                   value=st.session_state.get("api_key", ""),
                                   placeholder="sk-ant-...")
    if api_key_input:
        st.session_state["api_key"] = api_key_input
    st.markdown("---")
    st.markdown("**Data**")
    if st.button("🗑 Clear all logs"):
        st.session_state.logs = []
        save_logs([])
        st.rerun()
    st.markdown(f"*{len(logs)} entries logged*")

# ── Tabs ──────────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5 = st.tabs(["📝 Check-in", "📊 Insights", "🧠 AI Chat", "📅 History", "📄 Report"])

# ═══════════════════════════════════════════════════════════════
# TAB 1 — CHECK-IN
# ═══════════════════════════════════════════════════════════════
with tab1:
    st.markdown("#### Daily Check-in")
    today_str = str(date.today())
    existing = next((l for l in logs if l["date"] == today_str), None)

    col1, col2 = st.columns(2)

    with col1:
        st.markdown('<div class="section-title">Vitals</div>', unsafe_allow_html=True)
        sleep = st.slider("😴 Sleep (hours)", 0.0, 12.0,
                          float(existing["sleep"]) if existing else 7.0, step=0.5)
        energy = st.slider("⚡ Energy", 1, 10, existing["energy"] if existing else 7)
        focus = st.slider("🧠 Focus", 1, 10, existing["focus"] if existing else 7)
        mood = st.slider("😊 Mood", 1, 10, existing["mood"] if existing else 7)
        stress = st.slider("😰 Stress", 1, 10, existing["stress"] if existing else 3)

        st.markdown('<div class="section-title" style="margin-top:1rem;">Lifestyle</div>', unsafe_allow_html=True)
        exercise = st.radio("Exercise today?", ["Yes", "No"],
                            index=0 if (existing and existing.get("exercise")=="Yes") else 1,
                            horizontal=True)
        nutrition = st.radio("Nutrition quality", ["Good", "Average", "Poor"],
                             index=["Good","Average","Poor"].index(existing.get("nutrition","Average")) if existing else 1,
                             horizontal=True)

    with col2:
        st.markdown('<div class="section-title">Symptoms (select all that apply)</div>', unsafe_allow_html=True)
        SYMPTOMS = ["Headache", "Fatigue", "Brain fog", "Low libido", "Anxiety",
                    "Irritability", "Insomnia", "Low motivation", "Body aches", "Poor memory"]
        prev_syms = existing.get("symptoms", []) if existing else []
        selected_syms = []
        scols = st.columns(2)
        for i, sym in enumerate(SYMPTOMS):
            with scols[i % 2]:
                if st.checkbox(sym, value=(sym in prev_syms), key=f"sym_{sym}"):
                    selected_syms.append(sym)

        st.markdown('<div class="section-title" style="margin-top:1rem;">🔒 Sexual Health <span style="font-size:10px;color:#555;">(private)</span></div>', unsafe_allow_html=True)
        sexual_activity = st.radio("Sexual activity / masturbation today?", ["Yes", "No"],
                                   index=0 if (existing and existing.get("sexual_activity")=="Yes") else 1,
                                   horizontal=True)
        freq = "N/A"
        post_feeling = "N/A"
        if sexual_activity == "Yes":
            freq = st.radio("Frequency", ["1×", "2×", "3+×"], horizontal=True,
                            index=["1×","2×","3+×"].index(existing.get("frequency","1×")) if existing and existing.get("frequency") else 0)
            post_feeling = st.radio("How did you feel after?", ["Energized", "Neutral", "Drained"],
                                    index=["Energized","Neutral","Drained"].index(existing.get("post_feeling","Neutral")) if existing and existing.get("post_feeling") else 1,
                                    horizontal=True)
        st.markdown('<div style="margin-top:0.5rem;font-size:11px;color:#555;">Tracked to find energy & mood correlations. Never shared.</div>', unsafe_allow_html=True)

    st.markdown("---")
    if st.button("✅ Save today's check-in"):
        entry = {
            "date": today_str,
            "sleep": sleep, "energy": energy, "focus": focus,
            "mood": mood, "stress": stress,
            "exercise": exercise, "nutrition": nutrition,
            "sexual_activity": sexual_activity,
            "frequency": freq, "post_feeling": post_feeling,
            "symptoms": selected_syms,
        }
        st.session_state.logs = [l for l in logs if l["date"] != today_str] + [entry]
        save_logs(st.session_state.logs)
        st.success("✓ Check-in saved!")
        st.rerun()

# ═══════════════════════════════════════════════════════════════
# TAB 2 — INSIGHTS
# ═══════════════════════════════════════════════════════════════
with tab2:
    if not logs:
        st.info("Complete your first check-in to see insights.")
    else:
        recent = [l for l in logs[-14:]]
        rdf = logs_to_df(recent)

        # Metric cards
        e_avg = avg_or_none([l["energy"] for l in recent])
        s_avg = avg_or_none([l["sleep"] for l in recent])
        f_avg = avg_or_none([l["focus"] for l in recent])
        active = sum(1 for l in recent if l.get("exercise")=="Yes")

        st.markdown(f"""
        <div class="metric-row">
          <div class="metric-card"><div class="metric-label">Avg Energy</div><div class="metric-value">{e_avg or '—'}</div><div class="metric-unit">out of 10</div></div>
          <div class="metric-card"><div class="metric-label">Avg Sleep</div><div class="metric-value">{s_avg or '—'}</div><div class="metric-unit">hours/night</div></div>
          <div class="metric-card"><div class="metric-label">Avg Focus</div><div class="metric-value">{f_avg or '—'}</div><div class="metric-unit">out of 10</div></div>
          <div class="metric-card"><div class="metric-label">Active Days</div><div class="metric-value">{active}</div><div class="metric-unit">of last {len(recent)}</div></div>
        </div>
        """, unsafe_allow_html=True)

        # Charts
        col1, col2 = st.columns(2)
        with col1:
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=rdf["date"], y=rdf["energy"], name="Energy",
                                      line=dict(color="#378ADD", width=2), mode="lines+markers"))
            fig.add_trace(go.Scatter(x=rdf["date"], y=rdf["focus"], name="Focus",
                                      line=dict(color="#1D9E75", width=2, dash="dot"), mode="lines+markers"))
            fig.add_trace(go.Scatter(x=rdf["date"], y=rdf["mood"], name="Mood",
                                      line=dict(color="#D4537E", width=2, dash="dash"), mode="lines+markers"))
            fig.update_layout(**base_layout("Energy · Focus · Mood"), yaxis_range=[0,10], height=250)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            fig2 = go.Figure()
            fig2.add_trace(go.Bar(x=rdf["date"], y=rdf["sleep"], name="Sleep",
                                   marker_color="#7F77DD", opacity=0.8))
            fig2.add_hrect(y0=7, y1=9, fillcolor="#1D9E75", opacity=0.08, line_width=0)
            fig2.update_layout(**base_layout("Sleep hours (green = optimal)"), yaxis_range=[0,12], height=250)
            st.plotly_chart(fig2, use_container_width=True)

        # Sexual activity overlay
        if any(l.get("sexual_activity") == "Yes" for l in recent):
            st.markdown("#### Sexual activity vs energy/focus")
            sa_days = rdf[rdf["sexual_activity"] == "Yes"]
            no_sa_days = rdf[rdf["sexual_activity"] == "No"]

            fig3 = go.Figure()
            fig3.add_trace(go.Scatter(x=rdf["date"], y=rdf["energy"],
                                       name="Energy", line=dict(color="#378ADD", width=1.5), mode="lines"))
            if not sa_days.empty:
                fig3.add_trace(go.Scatter(x=sa_days["date"], y=sa_days["energy"],
                                           mode="markers", name="Active day",
                                           marker=dict(color="#D4537E", size=10, symbol="circle")))
            if not no_sa_days.empty:
                fig3.add_trace(go.Scatter(x=no_sa_days["date"], y=no_sa_days["energy"],
                                           mode="markers", name="Rest day",
                                           marker=dict(color="#1D9E75", size=8, symbol="diamond")))
            fig3.update_layout(**base_layout("Energy with active (●) vs rest (◆) days"), yaxis_range=[0,10], height=220)
            st.plotly_chart(fig3, use_container_width=True)

        # Correlations
        st.markdown("#### Correlations")
        corr_html = []
        sa_yes = [l for l in recent if l.get("sexual_activity")=="Yes"]
        sa_no  = [l for l in recent if l.get("sexual_activity")=="No"]
        if sa_yes and sa_no:
            ey = avg_or_none([l["energy"] for l in sa_yes])
            en = avg_or_none([l["energy"] for l in sa_no])
            fy = avg_or_none([l["focus"]  for l in sa_yes])
            fn = avg_or_none([l["focus"]  for l in sa_no])
            diff_e = round(en - ey, 1)
            diff_f = round(fn - fy, 1)
            badge_e = f'<span class="corr-badge {"badge-green" if diff_e>0 else "badge-red"}">{("+" if diff_e>0 else "")}{diff_e}</span>'
            badge_f = f'<span class="corr-badge {"badge-green" if diff_f>0 else "badge-red"}">{("+" if diff_f>0 else "")}{diff_f}</span>'
            corr_html.append(f'<div class="corr-item">{badge_e}<div><div class="corr-label">Rest days → Energy</div><div class="corr-sub">Avg {en} on abstinent days vs {ey} on active days</div></div></div>')
            corr_html.append(f'<div class="corr-item">{badge_f}<div><div class="corr-label">Rest days → Focus</div><div class="corr-sub">Avg {fn} on abstinent days vs {fy} on active days</div></div></div>')

        good_sleep = [l for l in recent if l["sleep"] >= 7]
        poor_sleep = [l for l in recent if l["sleep"] < 7]
        if good_sleep and poor_sleep:
            eg = avg_or_none([l["energy"] for l in good_sleep])
            ep = avg_or_none([l["energy"] for l in poor_sleep])
            diff_s = round(eg - ep, 1)
            badge_s = f'<span class="corr-badge {"badge-green" if diff_s>0 else "badge-red"}">{("+" if diff_s>0 else "")}{diff_s}</span>'
            corr_html.append(f'<div class="corr-item">{badge_s}<div><div class="corr-label">Sleep ≥7h → Energy</div><div class="corr-sub">Avg {eg} with good sleep vs {ep} with poor sleep</div></div></div>')

        if corr_html:
            st.markdown("".join(corr_html), unsafe_allow_html=True)
        else:
            st.markdown('<div style="color:#555;font-size:13px;">Need varied data to compute correlations — keep logging!</div>', unsafe_allow_html=True)

        # AI Insights
        st.markdown("#### AI Pattern Analysis")
        client = get_client()
        if not client:
            st.markdown('<div class="ai-box"><div class="ai-header">AI analysis</div><div class="ai-body">Add your Anthropic API key in the sidebar to unlock AI insights.</div></div>', unsafe_allow_html=True)
        elif len(logs) < 2:
            st.markdown('<div class="ai-box"><div class="ai-header">AI analysis</div><div class="ai-body">Log at least 2 days to unlock AI pattern detection.</div></div>', unsafe_allow_html=True)
        else:
            if st.button("🔍 Analyze my patterns"):
                with st.spinner("Analyzing..."):
                    prompt = build_insight_prompt(recent)
                    response = client.messages.create(
                        model="claude-sonnet-4-20250514",
                        max_tokens=1000,
                        messages=[{"role": "user", "content": prompt}]
                    )
                    insight_text = response.content[0].text
                    st.session_state["last_insight"] = insight_text

            if "last_insight" in st.session_state:
                st.markdown(f'<div class="ai-box"><div class="ai-header">⚡ AI analysis</div><div class="ai-body">{st.session_state["last_insight"]}</div></div>', unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════
# TAB 3 — AI CHAT
# ═══════════════════════════════════════════════════════════════
with tab3:
    st.markdown("#### Chat with your wellness data")
    st.markdown('<div style="color:#555;font-size:13px;margin-bottom:1rem;">Ask anything about your health patterns. Claude has full context of your logs.</div>', unsafe_allow_html=True)

    client = get_client()
    if not client:
        st.info("Add your Anthropic API key in the sidebar to use AI chat.")
    elif not logs:
        st.info("Log some data first, then come chat about your patterns!")
    else:
        # Build system prompt with all log data
        log_summary = "\n".join([
            f"{l['date']}: sleep={l['sleep']}h energy={l['energy']} focus={l['focus']} mood={l['mood']} "
            f"stress={l['stress']} exercise={l['exercise']} nutrition={l['nutrition']} "
            f"sexual_activity={l['sexual_activity']}"
            + (f" freq={l.get('frequency','')} post={l.get('post_feeling','')}" if l.get('sexual_activity')=='Yes' else "")
            + (f" symptoms=[{', '.join(l.get('symptoms',[]))}]" if l.get('symptoms') else "")
            for l in logs
        ])
        system_msg = (
            "You are Vitality, a personal wellness AI assistant. You have access to the user's "
            "complete health log. Be conversational, empathetic, and data-driven. When discussing "
            "sexual health patterns, treat them as neutral health variables — no moralizing. "
            "Give specific insights referencing actual dates and numbers from their data.\n\n"
            f"User's complete log:\n{log_summary}"
        )

        # Display chat history
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                st.write(msg["content"])

        # Input
        if user_input := st.chat_input("Ask about your health patterns..."):
            st.session_state.chat_history.append({"role": "user", "content": user_input})
            with st.chat_message("user"):
                st.write(user_input)

            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    messages = [{"role": m["role"], "content": m["content"]}
                                for m in st.session_state.chat_history]
                    response = client.messages.create(
                        model="claude-sonnet-4-20250514",
                        max_tokens=800,
                        system=system_msg,
                        messages=messages
                    )
                    reply = response.content[0].text
                    st.write(reply)
                    st.session_state.chat_history.append({"role": "assistant", "content": reply})

        if st.session_state.chat_history:
            if st.button("Clear chat"):
                st.session_state.chat_history = []
                st.rerun()

# ═══════════════════════════════════════════════════════════════
# TAB 4 — HISTORY
# ═══════════════════════════════════════════════════════════════
with tab4:
    st.markdown("#### Log History")
    if not logs:
        st.info("No entries yet. Complete your first check-in!")
    else:
        # Heatmap-style table
        display_df = pd.DataFrame([{
            "Date": l["date"],
            "Sleep": l["sleep"],
            "Energy": l["energy"],
            "Focus": l["focus"],
            "Mood": l["mood"],
            "Stress": l["stress"],
            "Exercise": "✓" if l.get("exercise")=="Yes" else "—",
            "Sexual activity": "●" if l.get("sexual_activity")=="Yes" else "○",
            "Symptoms": ", ".join(l.get("symptoms",[])) or "—",
        } for l in reversed(logs)])

        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Energy": st.column_config.ProgressColumn("Energy", min_value=0, max_value=10, format="%d"),
                "Focus":  st.column_config.ProgressColumn("Focus",  min_value=0, max_value=10, format="%d"),
                "Mood":   st.column_config.ProgressColumn("Mood",   min_value=0, max_value=10, format="%d"),
                "Stress": st.column_config.ProgressColumn("Stress", min_value=0, max_value=10, format="%d"),
                "Sleep":  st.column_config.NumberColumn("Sleep", format="%.1f h"),
            }
        )

        # Streak counter
        st.markdown("---")
        st.markdown("#### Streaks")
        scol1, scol2, scol3 = st.columns(3)
        today = date.today()
        log_dates = {l["date"] for l in logs}

        def calc_streak(condition_fn):
            streak = 0
            d = today
            while True:
                ds = str(d)
                entry = next((l for l in logs if l["date"] == ds), None)
                if entry and condition_fn(entry):
                    streak += 1
                    d -= timedelta(days=1)
                else:
                    break
            return streak

        logging_streak = calc_streak(lambda l: True)
        exercise_streak = calc_streak(lambda l: l.get("exercise") == "Yes")
        abstain_streak  = calc_streak(lambda l: l.get("sexual_activity") == "No")

        with scol1:
            st.markdown(f'<div class="streak-box"><div class="streak-num">{logging_streak}</div><div class="streak-label">📝 Logging streak (days)</div></div>', unsafe_allow_html=True)
        with scol2:
            st.markdown(f'<div class="streak-box"><div class="streak-num">{exercise_streak}</div><div class="streak-label">💪 Exercise streak (days)</div></div>', unsafe_allow_html=True)
        with scol3:
            st.markdown(f'<div class="streak-box"><div class="streak-num">{abstain_streak}</div><div class="streak-label">🔒 Abstain streak (days)</div></div>', unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════
# TAB 5 — REPORT
# ═══════════════════════════════════════════════════════════════
with tab5:
    st.markdown("#### Doctor Report Generator")
    st.markdown('<div style="color:#555;font-size:13px;margin-bottom:1rem;">AI-generated wellness summary for your healthcare provider. You control what gets included.</div>', unsafe_allow_html=True)

    if not logs:
        st.info("Log some data first to generate a report.")
    else:
        col1, col2 = st.columns([1, 2])
        with col1:
            days_back = st.selectbox("Time period", [7, 14, 30], format_func=lambda x: f"Last {x} days")
            include_sexual = st.checkbox("Include sexual health data", value=True)
            st.markdown('<div style="font-size:11px;color:#555;margin-top:4px;">You control what your doctor sees.</div>', unsafe_allow_html=True)

        with col2:
            client = get_client()
            if not client:
                st.info("Add your Anthropic API key in the sidebar to generate reports.")
            else:
                if st.button("📄 Generate report"):
                    recent_for_report = logs[-days_back:]
                    with st.spinner("Generating report..."):
                        prompt = build_report_prompt(recent_for_report, include_sexual)
                        response = client.messages.create(
                            model="claude-sonnet-4-20250514",
                            max_tokens=1200,
                            messages=[{"role": "user", "content": prompt}]
                        )
                        report_text = response.content[0].text
                        st.session_state["last_report"] = report_text

        if "last_report" in st.session_state:
            report = st.session_state["last_report"]
            st.markdown("---")
            st.markdown(f"**Generated:** {datetime.now().strftime('%B %d, %Y')}")

            paras = [p.strip() for p in report.split("\n") if p.strip()]
            for p in paras:
                st.markdown(f'<div class="report-section"><div class="report-text">{p}</div></div>', unsafe_allow_html=True)

            st.markdown('<div style="font-size:11px;color:#555;margin-top:1rem;">This is a self-tracked wellness summary, not a medical diagnosis. Share with your doctor for context only.</div>', unsafe_allow_html=True)

            # Download
            st.download_button(
                "⬇ Download as .txt",
                data=f"VITALITY WELLNESS REPORT\nGenerated: {datetime.now().strftime('%B %d, %Y')}\n\n{report}",
                file_name=f"vitality_report_{date.today()}.txt",
                mime="text/plain"
            )
