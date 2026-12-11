from __future__ import annotations

import base64
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st
from pydantic import BaseModel, Field, ValidationError

from config import MODEL, client


# ============================================================
# EBS GEMINI CHATBOT - STREAMLIT FRONTEND FOR LEVELS 1 TO 10
# ============================================================

APP_DIR = Path(__file__).resolve().parent
HISTORY_DIR = APP_DIR / "chat_history"
HISTORY_DIR.mkdir(exist_ok=True)

DEFAULT_PERSONA = """You are a helpful property assistant.
Help users with property buying and renting questions, land-area conversions,
and general real-estate information. Be accurate, clear, and practical.
Do not invent property listings, prices, legal rules, or market facts.
When information is uncertain, clearly say so."""


# ------------------------------------------------------------
# Level 5: Structured output schema
# ------------------------------------------------------------

class PropertyAnalysis(BaseModel):
    property_type: str = Field(description="Type of property")
    location: str = Field(description="Location mentioned or inferred from the prompt")
    area_sqft: float | None = Field(default=None, description="Area in square feet, if available")
    bedrooms: int | None = Field(default=None, description="Number of bedrooms, if available")
    bathrooms: int | None = Field(default=None, description="Number of bathrooms, if available")
    estimated_price_npr: float | None = Field(default=None, description="Price in NPR, only if given or explicitly estimated")
    features: list[str] = Field(default_factory=list, description="Important property features")
    missing_information: list[str] = Field(default_factory=list, description="Information that is not supplied")


PROPERTY_RESPONSE_FORMAT = {
    "type": "text",
    "mime_type": "application/json",
    "schema": PropertyAnalysis.model_json_schema(),
}


# ------------------------------------------------------------
# Level 6: Local function tools
# ------------------------------------------------------------

# Conversion factors are square feet per unit.
AREA_TO_SQFT = {
    "sqft": 1.0,
    "square feet": 1.0,
    "sqm": 10.7639104167,
    "square meters": 10.7639104167,
    "aana": 342.25,
    "ropani": 5476.0,
    "paisa": 85.5625,
    "daam": 21.390625,
    "kattha": 3645.0,
    "bigha": 72900.0,
}

# These are fictional examples to demonstrate the Level 6 function.
# Replace this list with the dataset from your own 06_tools.py file.
DEMO_PROPERTIES = [
    {
        "id": "DEMO-001",
        "location": "Kathmandu",
        "property_type": "Apartment",
        "price_npr": 8500000,
        "area_sqft": 900,
        "bedrooms": 2,
    },
    {
        "id": "DEMO-002",
        "location": "Lalitpur",
        "property_type": "House",
        "price_npr": 18500000,
        "area_sqft": 1500,
        "bedrooms": 4,
    },
    {
        "id": "DEMO-003",
        "location": "Bhaktapur",
        "property_type": "Land",
        "price_npr": 6500000,
        "area_sqft": 1200,
        "bedrooms": 0,
    },
    {
        "id": "DEMO-004",
        "location": "Kathmandu",
        "property_type": "House",
        "price_npr": 22000000,
        "area_sqft": 1800,
        "bedrooms": 4,
    },
    {
        "id": "DEMO-005",
        "location": "Pokhara",
        "property_type": "Land",
        "price_npr": 4800000,
        "area_sqft": 1000,
        "bedrooms": 0,
    },
]


def convert_area(value: float, from_unit: str, to_unit: str) -> dict[str, Any]:
    """Convert an area value between supported Nepali and metric units."""
    source = from_unit.strip().lower()
    target = to_unit.strip().lower()

    if source not in AREA_TO_SQFT:
        return {"error": f"Unsupported source unit: {from_unit}"}
    if target not in AREA_TO_SQFT:
        return {"error": f"Unsupported target unit: {to_unit}"}
    if value < 0:
        return {"error": "Area cannot be negative."}

    square_feet = float(value) * AREA_TO_SQFT[source]
    converted = square_feet / AREA_TO_SQFT[target]
    return {
        "input": {"value": value, "unit": source},
        "result": round(converted, 4),
        "unit": target,
        "square_feet": round(square_feet, 4),
    }


def search_properties(location: str, max_price: float | None = None) -> dict[str, Any]:
    """Search the fictional demo property list by location and optional budget."""
    location_query = location.strip().lower()
    matches = []

    for property_item in DEMO_PROPERTIES:
        location_matches = (
            not location_query
            or location_query in property_item["location"].lower()
        )
        price_matches = (
            max_price is None
            or property_item["price_npr"] <= float(max_price)
        )
        if location_matches and price_matches:
            matches.append(property_item)

    return {
        "notice": "These are fictional demo records, not real property listings.",
        "count": len(matches),
        "properties": matches,
    }


PROPERTY_FUNCTION_TOOLS = [
    {
        "type": "function",
        "name": "convert_area",
        "description": "Convert land or property area between supported units such as aana, ropani, paisa, daam, sqft, sqm, kattha, and bigha.",
        "parameters": {
            "type": "object",
            "properties": {
                "value": {"type": "number", "description": "Area value to convert"},
                "from_unit": {"type": "string", "description": "Original unit, for example aana"},
                "to_unit": {"type": "string", "description": "Target unit, for example sqft"},
            },
            "required": ["value", "from_unit", "to_unit"],
        },
    },
    {
        "type": "function",
        "name": "search_properties",
        "description": "Search the local fictional demo property dataset by location and optional maximum price in NPR. Clearly tell the user that results are demo records.",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {"type": "string", "description": "Location to search, such as Kathmandu"},
                "max_price": {"type": "number", "description": "Optional maximum price in NPR"},
            },
            "required": ["location"],
        },
    },
]


def execute_local_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Execute only the two explicitly registered local tools."""
    if name == "convert_area":
        return convert_area(
            value=float(arguments["value"]),
            from_unit=str(arguments["from_unit"]),
            to_unit=str(arguments["to_unit"]),
        )
    if name == "search_properties":
        return search_properties(
            location=str(arguments.get("location", "")),
            max_price=arguments.get("max_price"),
        )
    return {"error": f"Unknown tool: {name}"}


# ------------------------------------------------------------
# Shared state, history, and usage helpers
# ------------------------------------------------------------


def init_state() -> None:
    defaults = {
        "usage_totals": {
            "input": 0,
            "output": 0,
            "total": 0,
            "cached": 0,
            "tool": 0,
            "requests": 0,
        },
        "level3_persona": DEFAULT_PERSONA,
        "level10_persona": DEFAULT_PERSONA,
        "level10_use_functions": True,
        "level10_use_search": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

    for chat_key in ["level2", "level3", "level4", "level6", "level7", "level10"]:
        init_chat(chat_key)


def init_chat(key: str) -> None:
    if f"{key}_messages" not in st.session_state:
        st.session_state[f"{key}_messages"] = []
    if f"{key}_previous_id" not in st.session_state:
        st.session_state[f"{key}_previous_id"] = None


def reset_chat(key: str) -> None:
    st.session_state[f"{key}_messages"] = []
    st.session_state[f"{key}_previous_id"] = None


def add_message(key: str, role: str, content: str) -> None:
    st.session_state[f"{key}_messages"].append(
        {"role": role, "content": content}
    )


def show_messages(key: str) -> None:
    for message in st.session_state[f"{key}_messages"]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])


def get_attr(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def read_usage(usage: Any) -> dict[str, int]:
    return {
        "input": int(get_attr(usage, "total_input_tokens", 0) or 0),
        "output": int(get_attr(usage, "total_output_tokens", 0) or 0),
        "total": int(get_attr(usage, "total_tokens", 0) or 0),
        "cached": int(get_attr(usage, "total_cached_tokens", 0) or 0),
        "tool": int(get_attr(usage, "total_tool_use_tokens", 0) or 0),
    }


def add_usage(usage: Any) -> None:
    values = read_usage(usage)
    totals = st.session_state.usage_totals
    for field, value in values.items():
        totals[field] += value
    totals["requests"] += 1


def usage_metrics() -> None:
    totals = st.session_state.usage_totals
    c1, c2, c3 = st.columns(3)
    c1.metric("Input tokens", f"{totals['input']:,}")
    c2.metric("Output tokens", f"{totals['output']:,}")
    c3.metric("Total tokens", f"{totals['total']:,}")
    st.caption(
        f"Requests tracked: {totals['requests']} · "
        f"Cached tokens: {totals['cached']:,} · "
        f"Tool-use tokens: {totals['tool']:,}"
    )


def call_interaction(
    input_content: Any,
    *,
    chat_key: str | None = None,
    system_instruction: str | None = None,
    tools: list[dict[str, Any]] | None = None,
    response_format: dict[str, Any] | None = None,
) -> Any:
    """Make one non-streaming Interactions API request."""
    request: dict[str, Any] = {
        "model": MODEL,
        "input": input_content,
        "store": True,
    }
    if chat_key:
        previous_id = st.session_state[f"{chat_key}_previous_id"]
        if previous_id:
            request["previous_interaction_id"] = previous_id
    if system_instruction:
        request["system_instruction"] = system_instruction
    if tools:
        request["tools"] = tools
    if response_format:
        request["response_format"] = response_format

    response = client.interactions.create(**request)

    if chat_key:
        st.session_state[f"{chat_key}_previous_id"] = get_attr(response, "id")
    add_usage(get_attr(response, "usage"))
    return response


def save_chat_to_disk(chat_key: str) -> Path:
    messages = st.session_state[f"{chat_key}_messages"]
    payload = {
        "saved_at": datetime.now().astimezone().isoformat(),
        "model": MODEL,
        "chat_key": chat_key,
        "messages": messages,
        "usage_totals": st.session_state.usage_totals,
    }
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = HISTORY_DIR / f"{chat_key}_{timestamp}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_saved_chat(path: Path) -> list[dict[str, str]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    messages = payload.get("messages", [])
    if not isinstance(messages, list):
        raise ValueError("The saved file does not contain a valid messages list.")
    cleaned = []
    for message in messages:
        if (
            isinstance(message, dict)
            and message.get("role") in {"user", "assistant"}
            and isinstance(message.get("content"), str)
        ):
            cleaned.append(
                {"role": message["role"], "content": message["content"]}
            )
    return cleaned


# ------------------------------------------------------------
# Shared chat interface for Levels 2, 3, and 7
# ------------------------------------------------------------


def basic_chat_page(
    chat_key: str,
    *,
    persona: str | None = None,
    tools: list[dict[str, Any]] | None = None,
    title: str,
    placeholder: str = "Type your message...",
) -> None:
    st.subheader(title)
    show_messages(chat_key)

    prompt = st.chat_input(placeholder, key=f"{chat_key}_chat_input")
    if prompt:
        add_message(chat_key, "user", prompt)
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Gemini is thinking..."):
                try:
                    response = call_interaction(
                        prompt,
                        chat_key=chat_key,
                        system_instruction=persona,
                        tools=tools,
                    )
                    answer = get_attr(response, "output_text", "") or "The model returned no text output."
                    st.markdown(answer)
                    add_message(chat_key, "assistant", answer)
                except Exception as error:
                    st.error(f"Gemini request failed: {error}")


def show_chat_controls(chat_key: str) -> None:
    left, right = st.columns(2)
    with left:
        if st.button("New chat", key=f"{chat_key}_reset", use_container_width=True):
            reset_chat(chat_key)
            st.rerun()
    with right:
        if st.button("Save chat", key=f"{chat_key}_save", use_container_width=True):
            if not st.session_state[f"{chat_key}_messages"]:
                st.warning("There are no messages to save yet.")
            else:
                saved_path = save_chat_to_disk(chat_key)
                st.success(f"Saved locally: {saved_path.name}")


# ------------------------------------------------------------
# Level 4 and Level 10: streaming interaction engine
# ------------------------------------------------------------


def stream_interaction(
    input_content: Any,
    *,
    chat_key: str,
    system_instruction: str,
    tools: list[dict[str, Any]] | None = None,
    execute_functions: bool = False,
    max_tool_rounds: int = 5,
) -> tuple[str, list[str]]:
    """Stream text and, when enabled, handle local function calls.

    The function-call flow follows the Interactions API sequence:
    function_call step -> local execution -> function_result input.
    """
    previous_id = st.session_state[f"{chat_key}_previous_id"]
    current_input = input_content
    combined_text = ""
    tool_activity: list[str] = []
    usage_seen_for_interaction_ids: set[str] = set()
    response_placeholder = st.empty()

    for round_number in range(max_tool_rounds + 1):
        request: dict[str, Any] = {
            "model": MODEL,
            "input": current_input,
            "stream": True,
            "store": True,
            "system_instruction": system_instruction,
        }
        if previous_id:
            request["previous_interaction_id"] = previous_id
        if tools:
            request["tools"] = tools

        stream = client.interactions.create(**request)

        created_id = None
        completed_interaction = None
        status = None
        calls_by_index: dict[int, dict[str, Any]] = {}
        local_text = ""

        for event in stream:
            event_type = get_attr(event, "event_type", "")

            if event_type == "error":
                error_object = get_attr(event, "error", {})
                message = get_attr(error_object, "message", "Gemini streaming error")
                raise RuntimeError(message)

            if event_type == "interaction.created":
                interaction_object = get_attr(event, "interaction", {})
                created_id = get_attr(interaction_object, "id") or created_id

            elif event_type == "step.start":
                step = get_attr(event, "step", {})
                if get_attr(step, "type") == "function_call":
                    index = int(get_attr(event, "index", len(calls_by_index)))
                    initial_arguments = get_attr(step, "arguments", {}) or {}
                    if not isinstance(initial_arguments, dict):
                        initial_arguments = {}
                    calls_by_index[index] = {
                        "call_id": get_attr(step, "id"),
                        "name": get_attr(step, "name"),
                        "initial_arguments": initial_arguments,
                        "arguments_delta": "",
                    }

            elif event_type == "step.delta":
                delta = get_attr(event, "delta", {})
                delta_type = get_attr(delta, "type")
                index = int(get_attr(event, "index", -1))

                if delta_type == "text":
                    text_chunk = get_attr(delta, "text", "") or ""
                    local_text += text_chunk
                    combined_text += text_chunk
                    response_placeholder.markdown(combined_text)

                elif delta_type == "arguments_delta" and index in calls_by_index:
                    calls_by_index[index]["arguments_delta"] += (
                        get_attr(delta, "arguments", "") or ""
                    )

            elif event_type == "interaction.completed":
                completed_interaction = get_attr(event, "interaction", {})
                status = get_attr(completed_interaction, "status")
                response_id = get_attr(completed_interaction, "id")
                if response_id:
                    previous_id = response_id
                elif created_id:
                    previous_id = created_id

                usage = get_attr(completed_interaction, "usage")
                usage_key = response_id or created_id or f"round-{round_number}"
                if usage is not None and usage_key not in usage_seen_for_interaction_ids:
                    add_usage(usage)
                    usage_seen_for_interaction_ids.add(usage_key)

        if not previous_id:
            previous_id = created_id

        # No local function call is waiting: the model turn is complete.
        if status != "requires_action" or not calls_by_index:
            break

        if not execute_functions:
            tool_activity.append(
                "Gemini requested a local function, but local function execution is disabled."
            )
            break

        if round_number == max_tool_rounds:
            tool_activity.append("Stopped after reaching the tool-call safety limit.")
            break

        function_results = []
        for call in calls_by_index.values():
            function_name = call["name"]
            call_id = call["call_id"]
            delta_string = call["arguments_delta"]

            if delta_string.strip():
                try:
                    arguments = json.loads(delta_string)
                except json.JSONDecodeError as error:
                    raise ValueError(
                        f"Could not parse arguments for {function_name}: {error}"
                    ) from error
            else:
                arguments = call["initial_arguments"]

            if not isinstance(arguments, dict):
                raise ValueError(f"Arguments for {function_name} were not a JSON object.")

            result = execute_local_tool(str(function_name), arguments)
            tool_activity.append(
                f"Executed `{function_name}` with arguments `{json.dumps(arguments, ensure_ascii=False)}`."
            )
            function_results.append(
                {
                    "type": "function_result",
                    "name": function_name,
                    "call_id": call_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(result, ensure_ascii=False),
                            }
                        ]
                    },
                }
            )

        # Continue the same interaction by returning the local function results.
        current_input = function_results
        if previous_id is None:
            raise RuntimeError("Gemini did not return an interaction ID for the tool result.")

    st.session_state[f"{chat_key}_previous_id"] = previous_id
    if not combined_text:
        combined_text = "The model completed the request without returning text."
        response_placeholder.markdown(combined_text)
    return combined_text, tool_activity


def stream_chat_page(
    chat_key: str,
    *,
    persona: str,
    tools: list[dict[str, Any]] | None = None,
    execute_functions: bool = False,
    image_bytes: bytes | None = None,
    image_mime_type: str | None = None,
) -> None:
    show_messages(chat_key)
    prompt = st.chat_input("Ask your assistant...", key=f"{chat_key}_stream_input")

    if not prompt:
        return

    add_message(chat_key, "user", prompt)
    with st.chat_message("user"):
        st.markdown(prompt)
        if image_bytes:
            st.image(image_bytes, caption="Attached image", use_container_width=True)

    if image_bytes and image_mime_type:
        input_content = [
            {"type": "text", "text": prompt},
            {
                "type": "image",
                "data": base64.b64encode(image_bytes).decode("utf-8"),
                "mime_type": image_mime_type,
            },
        ]
    else:
        input_content = prompt

    with st.chat_message("assistant"):
        try:
            with st.spinner("Connecting to Gemini..."):
                answer, activity = stream_interaction(
                    input_content,
                    chat_key=chat_key,
                    system_instruction=persona,
                    tools=tools,
                    execute_functions=execute_functions,
                )
            add_message(chat_key, "assistant", answer)
            if activity:
                with st.expander("Tool activity"):
                    for item in activity:
                        st.write(item)
        except Exception as error:
            st.error(f"Gemini request failed: {error}")


# ------------------------------------------------------------
# Level 7: Extract Google Search citations where available
# ------------------------------------------------------------


def show_search_citations(response: Any) -> None:
    citations: list[tuple[str, str]] = []
    for step in get_attr(response, "steps", []) or []:
        if get_attr(step, "type") != "model_output":
            continue
        for content in get_attr(step, "content", []) or []:
            if get_attr(content, "type") != "text":
                continue
            for annotation in get_attr(content, "annotations", []) or []:
                if get_attr(annotation, "type") == "url_citation":
                    title = get_attr(annotation, "title", "Source") or "Source"
                    url = get_attr(annotation, "url", "") or ""
                    if url and (title, url) not in citations:
                        citations.append((title, url))

    if citations:
        st.markdown("**Sources returned by Google Search**")
        for title, url in citations:
            st.markdown(f"- [{title}]({url})")
    else:
        st.caption("No URL citation annotations were returned for this response.")


# ============================================================
# APP LAYOUT
# ============================================================

st.set_page_config(
    page_title="Gemini Chatbot Learning Lab",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_state()

with st.sidebar:
    st.title("🏠 Gemini Chatbot")
    st.caption("Levels 1–10 · Streamlit Learning Lab")
    st.divider()

    pages = [
        "Overview",
        "Level 1 · First API request",
        "Level 2 · Chat memory",
        "Level 3 · Persona and settings",
        "Level 4 · Streaming",
        "Level 5 · Structured JSON",
        "Level 6 · Function calling",
        "Level 7 · Google Search",
        "Level 8 · Image input",
        "Level 9 · History and tokens",
        "Level 10 · Complete assistant",
    ]
    selected_page = st.radio("Navigate", pages, label_visibility="collapsed")

    st.divider()
    st.caption(f"**Configured model:** `{MODEL}`")
    st.caption("Uses the API client from your existing `config.py`.")


st.title("Gemini Chatbot Learning Lab")
st.caption("A browser interface for trying the concepts from all ten Python levels.")


# ------------------------------------------------------------
# OVERVIEW
# ------------------------------------------------------------

if selected_page == "Overview":
    st.subheader("Your ten-level project in one interface")
    st.write(
        "Use the navigation menu to open each level. Level 10 brings the main "
        "features together into one assistant."
    )

    level_descriptions = [
        ("Level 1", "First API request", "Send one prompt to Gemini and view its response."),
        ("Level 2", "Chat memory", "Continue a stateful conversation using an interaction ID."),
        ("Level 3", "Persona and settings", "Change the assistant's instructions and test its behaviour."),
        ("Level 4", "Streaming", "See response text arrive in chunks."),
        ("Level 5", "Structured JSON", "Ask Gemini to return data matching a Pydantic schema."),
        ("Level 6", "Function calling", "Let Gemini request local area-conversion and property-search functions."),
        ("Level 7", "Google Search", "Ground an answer using Google's search tool and returned citations."),
        ("Level 8", "Image input", "Upload an image and ask Gemini to analyse it."),
        ("Level 9", "History and tokens", "Save chat transcripts locally and inspect usage counts."),
        ("Level 10", "Complete assistant", "Combine persona, streaming, memory, functions, search, image input, and history."),
    ]

    for level, name, description in level_descriptions:
        with st.container(border=True):
            col1, col2 = st.columns([1, 5])
            col1.markdown(f"**{level}**")
            col2.markdown(f"**{name}**  \n{description}")

    st.warning(
        "The property records in this app are fictional demo data. Replace them "
        "with your approved Level 6 dataset before using property search for real work."
    )


# ------------------------------------------------------------
# LEVEL 1
# ------------------------------------------------------------

elif selected_page == "Level 1 · First API request":
    st.subheader("Level 1 · First API request")
    st.write("Send one prompt to Gemini. This page does not continue earlier requests.")

    prompt = st.text_area(
        "Prompt",
        value="Explain what a property assistant can help with in three bullet points.",
        height=120,
        key="level1_prompt",
    )

    if st.button("Send to Gemini", type="primary", key="level1_send"):
        if not prompt.strip():
            st.warning("Enter a prompt first.")
        else:
            try:
                with st.spinner("Sending request..."):
                    response = call_interaction(prompt)
                st.markdown("### Gemini response")
                st.markdown(get_attr(response, "output_text", "") or "No text output returned.")
                st.caption(f"Interaction ID: {get_attr(response, 'id', 'not returned')}")
                st.json(read_usage(get_attr(response, "usage")))
            except Exception as error:
                st.error(f"Gemini request failed: {error}")


# ------------------------------------------------------------
# LEVEL 2
# ------------------------------------------------------------

elif selected_page == "Level 2 · Chat memory":
    st.subheader("Level 2 · Chat loop with memory")
    st.info("This page uses `previous_interaction_id` so Gemini can continue the same conversation.")
    show_chat_controls("level2")
    basic_chat_page(
        "level2",
        persona=DEFAULT_PERSONA,
        title="Conversation",
        placeholder="Continue your conversation...",
    )


# ------------------------------------------------------------
# LEVEL 3
# ------------------------------------------------------------

elif selected_page == "Level 3 · Persona and settings":
    st.subheader("Level 3 · Persona and settings")
    st.write("Edit the instruction that guides Gemini's role and response style.")

    edited_persona = st.text_area(
        "System instruction / persona",
        value=st.session_state.level3_persona,
        height=170,
        key="level3_persona_editor",
    )
    if st.button("Apply persona and start a fresh chat", type="primary"):
        if not edited_persona.strip():
            st.warning("The persona cannot be empty.")
        else:
            st.session_state.level3_persona = edited_persona
            reset_chat("level3")
            st.success("Persona applied. A new conversation has started.")

    show_chat_controls("level3")
    basic_chat_page(
        "level3",
        persona=st.session_state.level3_persona,
        title="Test your persona",
    )


# ------------------------------------------------------------
# LEVEL 4
# ------------------------------------------------------------

elif selected_page == "Level 4 · Streaming":
    st.subheader("Level 4 · Streaming response")
    st.info("Gemini sends text deltas while it is generating the answer.")
    show_chat_controls("level4")
    stream_chat_page(
        "level4",
        persona=DEFAULT_PERSONA,
    )


# ------------------------------------------------------------
# LEVEL 5
# ------------------------------------------------------------

elif selected_page == "Level 5 · Structured JSON":
    st.subheader("Level 5 · Structured JSON output")
    st.write(
        "Describe a property. Gemini will return JSON that is checked against "
        "the `PropertyAnalysis` Pydantic model."
    )

    property_prompt = st.text_area(
        "Property description",
        value=(
            "A two-bedroom apartment in Lalitpur, 950 square feet, with two "
            "bathrooms, parking, and a balcony. The asking price is NPR 12,000,000."
        ),
        height=120,
        key="level5_property_prompt",
    )

    if st.button("Generate structured JSON", type="primary"):
        if not property_prompt.strip():
            st.warning("Enter a property description first.")
        else:
            try:
                with st.spinner("Generating structured output..."):
                    response = call_interaction(
                        "Extract the property information from this description. "
                        "Do not invent missing values. Description: " + property_prompt,
                        system_instruction="Return only data supported by the supplied description.",
                        response_format=PROPERTY_RESPONSE_FORMAT,
                    )
                raw_json = get_attr(response, "output_text", "") or "{}"
                st.markdown("### JSON returned by Gemini")
                try:
                    parsed = PropertyAnalysis.model_validate_json(raw_json)
                    st.json(parsed.model_dump())
                    st.success("The response passed Pydantic validation.")
                except (ValidationError, json.JSONDecodeError) as validation_error:
                    st.error(f"The response could not be validated: {validation_error}")
                    st.code(raw_json, language="json")
            except Exception as error:
                st.error(f"Gemini request failed: {error}")


# ------------------------------------------------------------
# LEVEL 6
# ------------------------------------------------------------

elif selected_page == "Level 6 · Function calling":
    st.subheader("Level 6 · Function calling")
    st.write(
        "Gemini can request one of the local Python functions. Your application "
        "executes it and sends the result back to Gemini."
    )
    st.warning(
        "Property search uses fictional demo records in this file. It is not a "
        "live property database. Replace `DEMO_PROPERTIES` with your own "
        "approved Level 6 dataset."
    )

    with st.expander("Functions available to Gemini"):
        st.code("convert_area(value, from_unit, to_unit)", language="python")
        st.code("search_properties(location, max_price=None)", language="python")
        st.write("Supported area units:", ", ".join(AREA_TO_SQFT.keys()))
        st.dataframe(DEMO_PROPERTIES, use_container_width=True, hide_index=True)

    show_chat_controls("level6")
    stream_chat_page(
        "level6",
        persona=DEFAULT_PERSONA,
        tools=PROPERTY_FUNCTION_TOOLS,
        execute_functions=True,
    )


# ------------------------------------------------------------
# LEVEL 7
# ------------------------------------------------------------

elif selected_page == "Level 7 · Google Search":
    st.subheader("Level 7 · Google Search grounding")
    st.write(
        "The Google Search tool is executed by the Gemini API. It is different "
        "from your own local Python functions."
    )

    search_prompt = st.text_area(
        "Question to research",
        value="What are the main factors a buyer should check before purchasing land in Nepal?",
        height=110,
        key="level7_prompt",
    )
    if st.button("Search with Gemini", type="primary"):
        if not search_prompt.strip():
            st.warning("Enter a question first.")
        else:
            try:
                with st.spinner("Searching and preparing an answer..."):
                    response = call_interaction(
                        search_prompt,
                        system_instruction=(
                            DEFAULT_PERSONA
                            + " Use Google Search for current or factual information. "
                            "Distinguish general information from legal advice."
                        ),
                        tools=[{"type": "google_search"}],
                    )
                st.markdown("### Gemini response")
                st.markdown(get_attr(response, "output_text", "") or "No text output returned.")
                show_search_citations(response)
            except Exception as error:
                st.error(f"Google Search request failed: {error}")


# ------------------------------------------------------------
# LEVEL 8
# ------------------------------------------------------------

elif selected_page == "Level 8 · Image input":
    st.subheader("Level 8 · Image input")
    st.write("Upload a property or room image and ask Gemini a question about it.")

    uploaded_image = st.file_uploader(
        "Choose an image",
        type=["jpg", "jpeg", "png", "webp"],
        key="level8_image",
    )
    image_question = st.text_area(
        "What should Gemini analyse?",
        value="Describe the visible features of this room. Do not guess details that cannot be seen.",
        height=100,
        key="level8_question",
    )

    if uploaded_image:
        image_bytes = uploaded_image.getvalue()
        st.image(image_bytes, caption=uploaded_image.name, use_container_width=True)

    if st.button("Analyse image", type="primary"):
        if not uploaded_image:
            st.warning("Upload an image first.")
        elif not image_question.strip():
            st.warning("Enter a question about the image.")
        else:
            try:
                mime_type = uploaded_image.type or "image/jpeg"
                image_content = [
                    {"type": "text", "text": image_question},
                    {
                        "type": "image",
                        "data": base64.b64encode(uploaded_image.getvalue()).decode("utf-8"),
                        "mime_type": mime_type,
                    },
                ]
                with st.spinner("Analysing image..."):
                    response = call_interaction(
                        image_content,
                        system_instruction=(
                            "Analyse only what is visible in the image. "
                            "Do not identify people or infer private or sensitive traits. "
                            "Clearly state uncertainty."
                        ),
                    )
                st.markdown("### Image analysis")
                st.markdown(get_attr(response, "output_text", "") or "No text output returned.")
            except Exception as error:
                st.error(f"Image analysis failed: {error}")


# ------------------------------------------------------------
# LEVEL 9
# ------------------------------------------------------------

elif selected_page == "Level 9 · History and tokens":
    st.subheader("Level 9 · Your own history and token usage")
    st.write(
        "This page shows token counts recorded by this Streamlit session and "
        "lets you save or reload chat transcripts as JSON files."
    )

    usage_metrics()
    st.divider()

    st.markdown("### Save a conversation")
    chat_choice = st.selectbox(
        "Choose a conversation",
        ["level10", "level2", "level3", "level4", "level6", "level7"],
        format_func=lambda item: {
            "level10": "Level 10 · Complete assistant",
            "level2": "Level 2 · Chat memory",
            "level3": "Level 3 · Persona",
            "level4": "Level 4 · Streaming",
            "level6": "Level 6 · Function calling",
            "level7": "Level 7 · Google Search",
        }[item],
    )

    selected_messages = st.session_state[f"{chat_choice}_messages"]
    st.caption(f"Messages in selected conversation: {len(selected_messages)}")
    if st.button("Save selected conversation to chat_history/", type="primary"):
        if not selected_messages:
            st.warning("There are no messages to save.")
        else:
            try:
                saved_file = save_chat_to_disk(chat_choice)
                st.success(f"Saved locally to `{saved_file}`")
            except Exception as error:
                st.error(f"Could not save chat: {error}")

    if selected_messages:
        export_payload = {
            "model": MODEL,
            "chat_key": chat_choice,
            "messages": selected_messages,
        }
        st.download_button(
            "Download selected conversation as JSON",
            data=json.dumps(export_payload, ensure_ascii=False, indent=2),
            file_name=f"{chat_choice}_conversation.json",
            mime="application/json",
        )

    st.divider()
    st.markdown("### Load a previously saved transcript")
    uploaded_history = st.file_uploader(
        "Upload a JSON transcript",
        type=["json"],
        key="level9_history_upload",
    )
    target_chat = st.selectbox(
        "Load transcript into",
        ["level10", "level2", "level3", "level4", "level6", "level7"],
        key="level9_load_target",
    )
    if st.button("Load transcript", disabled=uploaded_history is None):
        try:
            payload = json.loads(uploaded_history.getvalue().decode("utf-8"))
            transcript = payload.get("messages", [])
            if not isinstance(transcript, list):
                raise ValueError("JSON must contain a messages list.")
            valid_messages = []
            for item in transcript:
                if (
                    isinstance(item, dict)
                    and item.get("role") in {"user", "assistant"}
                    and isinstance(item.get("content"), str)
                ):
                    valid_messages.append(
                        {"role": item["role"], "content": item["content"]}
                    )
            st.session_state[f"{target_chat}_messages"] = valid_messages
            # A downloaded transcript is not automatically Gemini's server-side context.
            st.session_state[f"{target_chat}_previous_id"] = None
            st.success(
                f"Loaded {len(valid_messages)} transcript messages. "
                "Start a new API turn; Gemini's server-side context was not restored."
            )
        except Exception as error:
            st.error(f"Could not load transcript: {error}")

    st.divider()
    st.caption(
        "Token totals are accumulated only during the current Streamlit session. "
        "The downloaded transcript does not include or restore the API's internal context."
    )


# ------------------------------------------------------------
# LEVEL 10
# ------------------------------------------------------------

elif selected_page == "Level 10 · Complete assistant":
    st.subheader("Level 10 · Complete property assistant")
    st.write(
        "This combines the main concepts: persona, streaming, server-side chat "
        "memory, local function calling, optional Google Search, optional image input, "
        "and token tracking."
    )

    with st.expander("Assistant configuration", expanded=True):
        persona10 = st.text_area(
            "Assistant persona",
            value=st.session_state.level10_persona,
            height=130,
            key="level10_persona_editor",
        )
        use_functions = st.checkbox(
            "Enable local property functions (Level 6)",
            value=st.session_state.level10_use_functions,
            key="level10_functions_checkbox",
        )
        use_search = st.checkbox(
            "Enable Google Search grounding (Level 7)",
            value=st.session_state.level10_use_search,
            key="level10_search_checkbox",
        )
        if st.button("Apply settings and start a fresh conversation"):
            if not persona10.strip():
                st.warning("The persona cannot be empty.")
            else:
                st.session_state.level10_persona = persona10
                st.session_state.level10_use_functions = use_functions
                st.session_state.level10_use_search = use_search
                reset_chat("level10")
                st.success("Settings applied and conversation reset.")
                st.rerun()

    st.caption(
        "Current tools: "
        + ("local property functions " if st.session_state.level10_use_functions else "")
        + ("Google Search" if st.session_state.level10_use_search else "")
        if (st.session_state.level10_use_functions or st.session_state.level10_use_search)
        else "No tools enabled. The assistant will answer using the model only."
    )

    image_for_chat = st.file_uploader(
        "Optional image attachment for your next message",
        type=["jpg", "jpeg", "png", "webp"],
        key="level10_image",
    )
    image_bytes_for_chat = image_for_chat.getvalue() if image_for_chat else None
    image_mime_for_chat = image_for_chat.type if image_for_chat else None
    if image_for_chat:
        st.image(image_bytes_for_chat, caption=image_for_chat.name, width=260)

    controls1, controls2, controls3 = st.columns(3)
    with controls1:
        if st.button("New conversation", key="level10_reset", use_container_width=True):
            reset_chat("level10")
            st.rerun()
    with controls2:
        if st.button("Save transcript", key="level10_save", use_container_width=True):
            if not st.session_state.level10_messages:
                st.warning("There are no messages to save.")
            else:
                saved_file = save_chat_to_disk("level10")
                st.success(f"Saved: {saved_file.name}")
    with controls3:
        st.metric("Tokens used this session", f"{st.session_state.usage_totals['total']:,}")

    if st.session_state.level10_messages:
        show_messages("level10")
    else:
        st.markdown(
            "**Try asking:**  \n"
            "- Convert 2.5 aana into square feet.  \n"
            "- Search demo properties in Kathmandu below NPR 10,000,000.  \n"
            "- Explain what I should check before renting a house."
        )

    prompt10 = st.chat_input(
        "Ask the complete property assistant...",
        key="level10_chat_input",
    )

    if prompt10:
        add_message("level10", "user", prompt10)
        with st.chat_message("user"):
            st.markdown(prompt10)
            if image_bytes_for_chat:
                st.image(image_bytes_for_chat, caption="Attached image", use_container_width=True)

        if image_bytes_for_chat and image_mime_for_chat:
            request_input10 = [
                {"type": "text", "text": prompt10},
                {
                    "type": "image",
                    "data": base64.b64encode(image_bytes_for_chat).decode("utf-8"),
                    "mime_type": image_mime_for_chat,
                },
            ]
        else:
            request_input10 = prompt10

        tools10: list[dict[str, Any]] = []
        if st.session_state.level10_use_functions:
            tools10.extend(PROPERTY_FUNCTION_TOOLS)
        if st.session_state.level10_use_search:
            tools10.append({"type": "google_search"})

        with st.chat_message("assistant"):
            try:
                with st.spinner("Starting the assistant..."):
                    answer10, activity10 = stream_interaction(
                        request_input10,
                        chat_key="level10",
                        system_instruction=st.session_state.level10_persona,
                        tools=tools10 or None,
                        execute_functions=st.session_state.level10_use_functions,
                    )
                add_message("level10", "assistant", answer10)
                if activity10:
                    with st.expander("Tool activity"):
                        for activity_item in activity10:
                            st.write(activity_item)
            except Exception as error:
                st.error(f"Assistant request failed: {error}")

    st.divider()
    usage_metrics()


# ------------------------------------------------------------
# GLOBAL FOOTER
# ------------------------------------------------------------

st.divider()
st.caption(
    "Learning/demo application. Keep API keys in `.env`, never hard-code them, "
    "and do not submit confidential company or customer information without approval."
)
