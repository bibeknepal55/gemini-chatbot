
import json
import runpy #allows to run another py file and access its variables and functions.
from pathlib import Path # helps to work with file and folder paths.

from config import MODEL, client

# 1. load tools from 06_tools.py

level6 = runpy.run_path(
    str(Path(__file__).resolve().parent / "06_tools.py")
) #__file__ represents the path of current py file.
# resolve- gets its absolute path, parent- gets the parent directory of the file, / "06_tools.py"- appends the filename to the path.

convert_area = level6["convert_area"] # retrieve the actual py func from the dictionary.
search_properties = level6["search_properties"]

area_tool = level6["area_tool"] #retrieve tool declaration.
property_tool = level6["property_tool"]

# creating function mapping.
available_tools = {
    "convert_area": convert_area,
    "search_properties": search_properties
} # this dict connects the func names gemini can request with the actual py functions.

TOOLS = [area_tool, property_tool] # listed to send gemini to tell which tools are available.


# 2. personaa

SYSTEM_INSTRUCTION = """
You are a helpful property assistant.
You answer questions about buying and renting homes.

Keep your replies under four sentences.

If someone asks an unrelated question,
politely explain that you only help with
property buying and renting.

Do not invent property information.
If you do not know something, say so.
"""

# 3. session variables.

previous_interaction_id = None
session_total_tokens = 0

# 4. Track tokens.

def track_usage(usage):

    global session_total_tokens

    if usage is None:
        print("\nToken usage information unavailable.")
        return

    #converts usage object into a py dictionary.
    usage_data = usage.model_dump(exclude_none=True)

    #extract token values.
    input_tokens = usage_data.get("total_input_tokens", 0)
    output_tokens = usage_data.get("total_output_tokens", 0)
    total_tokens = usage_data.get(
        "total_tokens",
        input_tokens + output_tokens
    )

    session_total_tokens += total_tokens

    print("\n\nToken usage:")
    print("Input tokens:", input_tokens)
    print("Output tokens:", output_tokens)
    print("Total tokens:", total_tokens)
    print("Session total:", session_total_tokens)

    print("Usage fields:", usage_data)


# 5.. execute requested py function.

def execute_function(function_name, arguments):

    if function_name not in available_tools:
        return {"error": "Unknown function"}

    try:
        function = available_tools[function_name]

        result = function(**arguments)

        return result

    except Exception as error:
        return {"error": str(error)}

# 6. Sending a function result back to Gemini.

def send_function_results(interaction_id, function_calls):

    function_results = []

    # handles each requested function.
    for call in function_calls:

        function_name = call["name"]
        arguments = call["arguments"]

        print(f"\nExecuting tool: {function_name}")

        #execute the func. this calls section 6
        result = execute_function(function_name, arguments)

        # results preparation.
        function_results.append({
            "type": "function_result",
            "name": function_name,
            "call_id": call["call_id"],
            "result": {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(result, default=str)
                    }
                ]
            }
        })

    # send results back to gemini
    return client.interactions.create(
        model=MODEL,
        input=function_results, #sends the tool results.
        previous_interaction_id=interaction_id,
        system_instruction=SYSTEM_INSTRUCTION,
        tools=TOOLS,
        stream=True
    )


# 7. Print replied text and handle function calls.

def print_streamed_reply(stream):

    interaction_id = None
    function_calls = {} #stores func calls received from gemini.

    for event in stream:

        if event.event_type == "interaction.created":
            interaction_id = event.interaction.id

        elif event.event_type == "step.start":

            step = event.step

            if step.type == "function_call":

                # store the func call.
                function_calls[event.index] = {
                    "call_id": step.id,
                    "name": step.name,
                    "arguments": ""
                }

        # receive the streamed text.
        elif event.event_type == "step.delta": #a text delta contains a small part of gemini response. a function call delta contains a small part of the gemini's response.

            delta = event.delta

            if delta.type == "text":
                print(delta.text, end="", flush=True)

            elif delta.type == "arguments_delta":

                call = function_calls.get(event.index)

                if call:
                    call["arguments"] += delta.arguments

        elif event.event_type == "interaction.completed":

            interaction = event.interaction

            interaction_id = interaction.id

            track_usage(interaction.usage)

    # convert arguments into a dictionary.
    completed_calls = []

    for call in function_calls.values():

        try:
            call["arguments"] = json.loads(call["arguments"]) # json.loads() to convert json string to py dictionary.
            completed_calls.append(call)

        except json.JSONDecodeError:
            print("\nCould not read function arguments.")

    return interaction_id, completed_calls



# 8. Sending one user turn.


def send_turn(user_message): # receives latest msg typed by user.

    global previous_interaction_id

    request = {
        "model": MODEL,
        "input": user_message,
        "system_instruction": SYSTEM_INSTRUCTION,
        "tools": TOOLS,
        "stream": True
    }

    if previous_interaction_id:
        request["previous_interaction_id"] = previous_interaction_id

    stream = client.interactions.create(**request)

    print("\nGemini: ", end="", flush=True)

    # reads the response and returns the interaction id and any requested function calls.
    interaction_id, function_calls = print_streamed_reply(stream)

    # Handle function calls repeatedly.
    while function_calls:

        # process gemini next response. this repeats until there are no more func calls.
        stream = send_function_results(
            interaction_id,
            function_calls
        )

        print("\nGemini: ", end="", flush=True)

        interaction_id, function_calls = print_streamed_reply(stream)

    previous_interaction_id = interaction_id

    print("\n")


# 9. Main chat loop.


def main():

    global previous_interaction_id

    print("\n================================")
    print("       PROPERTY ASSISTANT")
    print("================================")

    print("Ask questions about properties.")
    print("Commands: /reset, /usage, /quit")

    while True:

        try:

            user_message = input("\nYou: ").strip()

            if not user_message:
                continue

            # Exit the program.
            if user_message.lower() == "/quit":
                break

            # Start a new conversation.
            if user_message.lower() == "/reset":

                previous_interaction_id = None

                print("\nConversation reset.")

                continue

            # Display session token usage.
            if user_message.lower() == "/usage":

                print("\nSession total tokens:", session_total_tokens)

                continue

            # Send the message to Gemini.
            send_turn(user_message)

        except KeyboardInterrupt:

            print("\n\nUse /quit to exit.")

        except Exception as error:

            print("\nRequest failed.")

            print("Error:", error)

            print("You can try again.")

    print("\nFinal session token total:", session_total_tokens)
    print("Assistant closed.")


# 10. Program entry point.

if __name__ == "__main__":
    main() # tells python to execute main() when run this program, directly.
