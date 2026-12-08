from config import MODEL, client

SYSTEM_PROMPT = (
    "You are a concise property assistant. "
    "Answer questions only about buying and renting homes. "
    "Skip long greetings, give direct practical answers, and keep every reply under four sentences. "
    "Politely decline any question not related to buying or renting homes."
)

GENERATION_CONFIG = {
    "max_output_tokens": 300,
    "thinking_level": "low",
    }

previous_id = None

while True:
    user_text = input("You: ").strip()

    if not user_text:
        continue

    if user_text.lower() in {"quit", "exit"}:
        break

    if user_text.lower() == "/reset":
        previous_id = None
        continue

    request = {
        "model": MODEL,
        "input": user_text,
        "system_instruction": SYSTEM_PROMPT,
        "generation_config": GENERATION_CONFIG
    }

    if previous_id:
        request["previous_interaction_id"] = previous_id

    interaction = client.interactions.create(**request)
    print("Gemini: " + interaction.output_text)
    previous_id = interaction.id