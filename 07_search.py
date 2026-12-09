from config import MODEL, client

# Declare google search tool
google_search_tool = {
    "type": "google_search" #tells gemini that Google search is available.
}

def ask_gemini(prompt, use_search=False):

    #preparing the request
    request = {
        "model": MODEL,
        "input": prompt,
    }

    # use google search if requested
    if use_search:
        request["tools"] = [google_search_tool]

    # send request to gemini
    try:
        interaction = client.interactions.create(**request)
    except Exception as e:
        print("Error occurred while sending request to gemini:", e)
        return

    #print gemini ans
    print("Gemini: " + interaction.output_text)

    # print steps performed by gemini
    print("\n--- Steps ---")

    for step in interaction.steps:
        print("Step type:", step.type)

### comment only
# Gemini's interaction contains different steps.
# For example
# - thought
# - google_search_call
# - google_search_result
# - model_output

        # what gemini sent to google search
        if step.type == "google_search_call":
            print("Google search query:", step.arguments["query"])
# This checks whether Gemini actually requested a Google Search.
# If yes, it prints the queries Gemini used.

        # extracting and printing the source citations.
        if step.type == "model_output":

            for content_block in step.content:

                if content_block.type == "text" and content_block.annotations:

                    print("Sources: ")

                    for annotation in content_block.annotations:

                        if annotation.type == "url_citation":
                            print("Title:", annotation.title)
                            print("Link:", annotation.url)
                            print()

def main():

    # Ask the same recent-information question twice
    prompt = input("Ask a question about recent information: ")

    print("\n========== WITHOUT GOOGLE SEARCH ==========")
    ask_gemini(prompt, use_search=False)

    print("\n========== WITH GOOGLE SEARCH ==========")
    ask_gemini(prompt, use_search=True)

if __name__ == "__main__":
    main()