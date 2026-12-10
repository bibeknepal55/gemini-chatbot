# Gemini Chatbot

## Setup:
- Explored documentation: Gemini Chatbot Levels (GCB-0731)
- Completed folder and environment setups
- Created Gemini API key and stored in .env
- Created config.py and defined MODEL(gemini-3.5-flash-lite) and client

## Level 1: First API Request(hello.py)
 - file name: `01_hello.py`
 - Gives the response to the prompt
 - Does not record/remember earlier conversations

## Level 2: Chat Loop with Memory
- file name: `02_chat_loop.py`
- Remembers the previous conversatioins
- Used try except for API error

## Level 3: Persona and Settings
- file name: `03_persona.py`
- Created property assistant with custom instructions
- adjusted thinking level and max tokens to test various questions

- System instructions:
- 1. SYSTEM_PROMPT = ("You are a concise property assistant."
   - tries to talk on properties until diverted
- 2. SYSTEM_PROMPT = (
    "You are a concise property assistant. "
    "Answer questions about buying and renting homes. "
    "Skip long greetings, give direct practical answers, and keep every reply under four sentences. ")
    - Talks about properties but doesnot decline off-topic questions
- 3. SYSTEM_PROMPT = (
    "You are a concise property assistant. "
    "Answer questions only about buying and renting homes. "
    "Skip long greetings, give direct practical answers, and keep every reply under four sentences. "
   "Politely decline any question not related to buying or renting homes."
    )
    - ignores/declines off-topic questions

## Level 4: Streaming Responses
- file name: `04_streaming.py`
- Streaming responses using `stream=True`
- Reading events from the Gemini Interactions API
- Prints interaction id and token usage
- Event types that were received: (Event type: interaction.created
Event type: interaction.status_update
Event type: step.start
Event type: step.delta
Event type: step.stop
Event type: step.start
Event type: step.delta)

## Level 5: Structured JSON
- file name: `05_structured.py`
- Converts listings into valid Property objects
- Missing value returns None


## Level 6: Property Assistant
- file name: `06_tools.py`
- Convert land measurements, and search property listing from db(list)
- Property question is answered from the list
- Off topic message doesnot call functions

## Level 7: Google search grounding
- file name: `07_search.py`
- Without and with google search response made
- Google Search grounding is not available on the current API key's free-tier quota and returned: `google.genai._interactions_errors.RateLimitError: Error code: 429 - {'error': {'message': 'You exceeded your current quota, please check your plan and billing details.', 'code': 'too_many_requests'}}`

## Level 8: Image Input
- file name: `08_image.py`
- Read jpg image in binary mode and encode the img using Base64
- Gives the image's detail in JSON. (with three fields)
- Tested using free stock image.

## Level 9: History and Token
- file name: `09_history.py`
- Remembers earlier turns from the chat_history, not from the gemini server.
- Shows the token count.
- example of token count:
    Read token usage.
    
            usage = interaction.usage 
            usage_data = usage.model_dump(exclude_none=True) 

            input_tokens = usage_data.get("total_input_tokens", 0)
            output_tokens = usage_data.get("total_output_tokens", 0)
            turn_tokens = usage_data.get(
                "total_tokens",
                input_tokens + output_tokens #calculates total tokens.
            )
- usage: stores the interaction details like token usage.
- usage_data: converts usage data in python dictionary.
- input_rokens, output_tokens: reads input and output tokens.
- turn tokens: prints total tokens in a session.