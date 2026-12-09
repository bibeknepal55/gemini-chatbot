from config import MODEL, client

#store previous interaction ID.     
previous_id = None

while True:
    user_text = input("You: ").strip()
    if user_text.lower() in {"quit", "exit"}:
        break

    request = {"model": MODEL, "input": user_text}

# Continue previous conversation if one exists
    if previous_id: # check if there is a previous interaction ID
        request["previous_interaction_id"] = previous_id # connect the current request to the previous interaction

    try:
        interaction = client.interactions.create(**request) # 
        print("Gemini: " + interaction.output_text)
        previous_id = interaction.id
    except Exception as e:
        print("An error occurred: ", e)
