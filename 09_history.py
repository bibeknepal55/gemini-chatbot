import argparse # library that allows to accept arguments when running python from terminal.
import json
from datetime import datetime
from pathlib import Path # helps to work with files and folders.

from config import MODEL, client

# Folder where conversations will be saved
CHAT_FOLDER = Path(__file__).resolve().parent / "chat_history"
#__file__ represents the current python file location.
# Path(__file__).resolve() gets absolute path of file.
# .parent gets the folder containing that file.

def save_history(history):

    # Create chats folder if it doesn't exist
    CHAT_FOLDER.mkdir(exist_ok=True)

    # Create a filename using the current date and time.
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    #strftime() converts date and time into a string format.

    file_path = CHAT_FOLDER / f"chat_{timestamp}.json"

    # saving the conversation history as json file.
    with open(file_path, "w", encoding="utf-8") as file: # open() creates/opens a file.
        #encoding="utf-8" supports different characters.

        #save history to json
        json.dump(history, file, indent=2, ensure_ascii=False)
        # history: data we want to save
        # file: destination file
        # indent=2: make json easier to read
        # ensure_ascii=False: keeps unicode chars readable instead of escaping them.

    # print the saved location.
    print(f"\nConversation history saved to {file_path}")

# receiving a previously saved conversation.
def load_history(file_path): # accepts a path of existing json file.

    # Load an existing conversation history from a JSON file.
    with open(file_path, "r", encoding="utf-8") as file:
        history = json.load(file) #reads json and converts it back into python data.

    print(f"\nLoaded conversation history from {file_path}")

    # return the loaded history. 
    return history

def main():

    # Read optional resume argument from the terminal.
    parser = argparse.ArgumentParser() # helps python understand additional info passed through terminal
    # e.g. --resume path/file

    parser.add_argument("--resume", help="Path to a saved conversation")
    # expect to provide a file path when program runs with --resume.

    # reads arguments supplied when program starts.
    args = parser.parse_args()

    # Start with an empty history.
    history = []

    # Load old history if a file was provided.
    if args.resume: # check whether the user want to resume.
        history = load_history(args.resume) # loads old json conversation and puts in history list.

    # Running token total for this program session.
    session_total_tokens = 0 #tracks total tokens used during the current program session.

    print("\nGemini Chatbot")
    print("Type 'quit' to save and exit.\n")

    try:
        while True:

            # Get a message from the user.
            user_message = input("You: ").strip()

            if not user_message:
                continue

            if user_message.lower() in ["quit", "exit"]:
                break

            # Add the user's message to conversation history.
            history.append({
                "type": "user_input",
                "content": [
                    {
                        "type": "text",
                        "text": user_message
                    }
                ]
            })

            # Send the complete history to Gemini.
            interaction = client.interactions.create(
                model=MODEL,
                input=history,
                store=False # doesnot store conversatioin on gemini server.
            )

            # Display Gemini's response.
            print("\nGemini:", interaction.output_text)

            # Add every returned step to our local history.
            for step in interaction.steps:
                history.append(step.model_dump()) # converts step obj into py dict.

            # Read token usage.
            usage = interaction.usage #include information like how many tokens used.
            usage_data = usage.model_dump(exclude_none=True) # converts usage data in py dict.

            # reads input and output tokens.
            input_tokens = usage_data.get("total_input_tokens", 0)
            output_tokens = usage_data.get("total_output_tokens", 0)
            turn_tokens = usage_data.get(
                "total_tokens",
                input_tokens + output_tokens #calculates total tokens.
            )

            # Add this turn's tokens to the running total.
            session_total_tokens += turn_tokens

            # display the results
            print("\nToken usage for this turn:")
            print("Input tokens:", input_tokens)
            print("Output tokens:", output_tokens)
            print("Total tokens:", turn_tokens)

            print("Session total tokens:", session_total_tokens)

            # Show all usage fields returned by the API.
            print("Usage fields:", usage_data)

            print("-" * 40)

    except KeyboardInterrupt:
        print("\nConversation interrupted.")

    except Exception as error:
        print("\nAn error occurred:", error)

    finally:
        # Save history when the program exits.
        if history:
            save_history(history)

        print("Chat ended.")


if __name__ == "__main__":
    main()

#     Important distinction:
# - json.dump() writes JSON directly into a file.
# - json.dumps() converts Python data into a JSON string.