from config import MODEL, client

previous_interaction_id = None

system_instruction = """
You are a helpful property assistant.
You answer questions about buying and renting homes.
Keep your replies under four sentences.
Do not invent property information.
"""

while True:
    prompt = input("You: ").strip()

    if prompt.lower() in {"quit", "exit"}:
        break

    if prompt.lower() == "/reset":
        previous_interaction_id = None
        print("Conversation reset.")
        continue

    if not prompt:
        continue

    request = {
        "model": MODEL,
        "input": prompt,
        #skip the system instruction for now
        #"system_instruction": system_instruction,
        "stream": True,
        }
    
    if previous_interaction_id is not None:
        request["previous_interaction_id"] = previous_interaction_id
    try:
        stream = client.interactions.create(**request)

        for event in stream:
            #Print event type.
                # print(f"Event type: {event.event_type}")
            
                if event.event_type == "step.delta": #means Gemini is sending an incremental update from a step.
            
                    if event.delta.type == "text":
                        print(event.delta.text, end="", flush=True)
            
                # Check when the interaction is completed
                if event.event_type == "interaction.completed":
                    ## to see interaction id and token usage.
                    # print("\n\nInteraction ID:", event.interaction.id)
                    print("Token usage:", event.interaction.usage)
                    previous_interaction_id = event.interaction.id
            
        print() #new line
            
    except Exception as error:
        print("Error occured:", error)


