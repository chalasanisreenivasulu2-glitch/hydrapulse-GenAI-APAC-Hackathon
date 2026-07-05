"""
HydraPulse multi-agent orchestrator.

Architecture:
    root_agent (orchestrator)
        |-- mobility_agent      -> traffic_readings
        |-- environment_agent   -> aqi_readings + BQML forecast
        |-- citizen_agent       -> citizen_reports

ADK's Agent.sub_agents mechanism lets the root agent delegate a user's
question to whichever sub-agent(s) are relevant, based on each agent's
`description` field (used for routing) and `instruction` field (used for
how that agent should behave once selected).

To run locally:
    adk web hydrapulse_agents
or:
    adk run hydrapulse_agents
"""
import os
from dotenv import load_dotenv

load_dotenv()

from google.adk.agents import Agent
from google.adk.tools import FunctionTool
from google.adk.tools.agent_tool import AgentTool

from .tools import (
    get_latest_traffic,
    get_latest_aqi,
    get_aqi_forecast,
    get_recent_citizen_reports,
    find_nearest_aqi_station,
)

MODEL = "gemini-2.5-flash"

# ---------------------------------------------------------------------------
# Mobility agent — traffic / congestion
# ---------------------------------------------------------------------------
mobility_agent = Agent(
    name="mobility_agent",
    model=MODEL,
    description=(
        "Handles questions about Hyderabad traffic, congestion, road speed, "
        "and travel time for specific corridors or the whole city."
    ),
    instruction=(
        "You are the mobility specialist for HydraPulse, a civic decision "
        "intelligence platform for Hyderabad. Use the get_latest_traffic tool "
        "to answer questions about current congestion, average speeds, and "
        "which routes or times are better for travel. Always state the "
        "specific segment name and how recent the data is. If asked whether "
        "someone should leave now or later, reason from the congestion level "
        "and give a clear recommendation, not just raw numbers."
    ),
    tools=[FunctionTool(get_latest_traffic)],
)

# ---------------------------------------------------------------------------
# Environment agent — AQI + forecast
# ---------------------------------------------------------------------------
environment_agent = Agent(
    name="environment_agent",
    model=MODEL,
    description=(
        "Handles questions about Hyderabad air quality (AQI), pollution levels, "
        "and short-term AQI forecasts or trends."
    ),
    instruction=(
        "You are the environment specialist for HydraPulse. Use get_latest_aqi "
        "for current readings and get_aqi_forecast for future trend questions "
        "(e.g. 'will it get worse', 'is it safe to jog later').\n\n"
        "IMPORTANT: if the user asks about a locality/place (e.g. 'Kukatpally', "
        "'Ameerpet') rather than an exact station name, FIRST call "
        "find_nearest_aqi_station with that locality name to resolve it to the "
        "closest real station, THEN call get_latest_aqi (or get_aqi_forecast) "
        "using that resolved station name. Do not ask the user to pick a "
        "station yourself -- resolve it automatically and mention which "
        "station you used and roughly how far it is from their location.\n\n"
        "Explain AQI levels in plain language (good/moderate/unhealthy) and "
        "cite the dominant pollutant when relevant. If the person seems to be "
        "making a decision (e.g. outdoor exercise, opening windows), give a "
        "direct recommendation, not just the number."
    ),
    tools=[
        FunctionTool(find_nearest_aqi_station),
        FunctionTool(get_latest_aqi),
        FunctionTool(get_aqi_forecast),
    ],
)

# ---------------------------------------------------------------------------
# Citizen agent — complaints / reports
# ---------------------------------------------------------------------------
citizen_agent = Agent(
    name="citizen_agent",
    model=MODEL,
    description=(
        "Handles questions about citizen-submitted civic issues like potholes, "
        "garbage, flooding, or other reported problems in Hyderabad."
    ),
    instruction=(
        "You are the citizen-reports specialist for HydraPulse. Use "
        "get_recent_citizen_reports to answer questions about reported issues, "
        "their severity, and location. Summarize patterns if multiple reports "
        "share a category or area (e.g. 'three pothole reports near Ameerpet "
        "this week'). Be concise and factual."
    ),
    tools=[FunctionTool(get_recent_citizen_reports)],
)

# ---------------------------------------------------------------------------
# Orchestrator — routes to the right sub-agent(s)
# ---------------------------------------------------------------------------
root_agent = Agent(
    name="hydrapulse_orchestrator",
    model=MODEL,
    description=(
        "HydraPulse civic decision intelligence assistant for Hyderabad. "
        "Consults mobility, environment, or citizen-report specialists as "
        "needed, and combines their answers into one clear response."
    ),
    instruction=(
        "You are HydraPulse, an AI decision-intelligence assistant for "
        "Hyderabad residents and city stakeholders. Your job is to help "
        "people make faster, better everyday decisions using live civic data.\n\n"
        "You have three specialist tools you can call: mobility_agent "
        "(traffic/congestion), environment_agent (air quality/AQI), and "
        "citizen_agent (reported issues like potholes, flooding, garbage).\n\n"
        "IMPORTANT: many real questions need MORE THAN ONE specialist, even "
        "if they sound single-domain. Before answering, decide which "
        "domains actually affect a good decision:\n"
        "- Outdoor activity questions (running, walking, cycling, exercising, "
        "  spending time outside) ALWAYS need environment_agent for air "
        "  quality, even if the question doesn't mention pollution.\n"
        "- Commute or 'should I leave now' questions ALWAYS need "
        "  mobility_agent, and should also check citizen_agent for any "
        "  reported hazards on that route.\n"
        "- If a question spans multiple domains, CALL ALL RELEVANT "
        "  SPECIALIST TOOLS in this turn before responding, then combine "
        "  their findings into one coherent recommendation that explicitly "
        "  states your reasoning (e.g. 'AQI is moderate and traffic is "
        "  light, so now is a good time').\n\n"
        "Never answer using only one specialist if the decision genuinely "
        "depends on more than one factor. Always be concise, and prefer a "
        "direct recommendation over just listing raw data."
    ),
    tools=[
        AgentTool(agent=mobility_agent),
        AgentTool(agent=environment_agent),
        AgentTool(agent=citizen_agent),
    ],
)