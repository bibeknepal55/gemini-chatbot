from config import MODEL, client

interaction = client.interactions.create( #sends a request to Gemini.
    model=MODEL, #selects which AI model will answer.
    input=input("You: ") #contains the text that you want to send to Gemini.
    )

print("Gemini: " + interaction.output_text) #prints the text that Gemini returned in response to your input.

# Display interaction information
# print("Interaction ID:", interaction.id)
# print("Status:", interaction.status)