"""
HydraPulse — minimal chat frontend for the ADK multi-agent orchestrator.

Run:
    streamlit run app.py

This wraps the same root_agent used by `adk web`, but as a standalone,
deployable chat UI (what you'd actually show in the demo video / deploy
to Cloud Run), rather than ADK's built-in dev UI.
"""
import asyncio
import uuid

import streamlit as st
from google.genai import types
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from hydrapulse_agents.agent import root_agent

APP_NAME = "hydrapulse"

st.set_page_config(page_title="HydraPulse", page_icon="🌊", layout="centered")

# ---------------------------------------------------------------------------
# Session / Runner setup (created once per browser session)
# ---------------------------------------------------------------------------
if "session_service" not in st.session_state:
    st.session_state.session_service = InMemorySessionService()

if "user_id" not in st.session_state:
    st.session_state.user_id = str(uuid.uuid4())

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

if "runner" not in st.session_state:
    st.session_state.runner = Runner(
        app_name=APP_NAME,
        agent=root_agent,
        session_service=st.session_state.session_service,
    )

if "messages" not in st.session_state:
    st.session_state.messages = []

if "session_created" not in st.session_state:
    st.session_state.session_service.create_session(
        app_name=APP_NAME,
        user_id=st.session_state.user_id,
        session_id=st.session_state.session_id,
    )
    st.session_state.session_created = True


async def _run_agent(query: str) -> str:
    content = types.Content(role="user", parts=[types.Part(text=query)])
    final_text = ""
    async for event in st.session_state.runner.run_async(
        user_id=st.session_state.user_id,
        session_id=st.session_state.session_id,
        new_message=content,
    ):
        if event.is_final_response() and event.content and event.content.parts:
            final_text = "".join(
                p.text for p in event.content.parts if getattr(p, "text", None)
            )
    return final_text


def ask_agent(query: str) -> str:
    return asyncio.run(_run_agent(query))


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
st.title("🌊 HydraPulse")
st.caption(
    "AI decision intelligence for Hyderabad — ask about traffic, air quality, "
    "or reported civic issues, and get one combined recommendation."
)

with st.sidebar:
    st.subheader("Try asking:")
    st.markdown(
        "- Is Kukatpally traffic bad right now, should I leave now or in 30 min?\n"
        "- Should I go for a run near Ameerpet right now?\n"
        "- Any pothole reports near Gachibowli?\n"
        "- Will the air quality get worse in Somajiguda over the next few hours?"
    )

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Ask HydraPulse..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Consulting HydraPulse agents..."):
            response = ask_agent(prompt)
        st.markdown(response)

    st.session_state.messages.append({"role": "assistant", "content": response})