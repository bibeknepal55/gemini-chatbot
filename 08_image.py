import base64 # converts image bytes into Base64 text

from pathlib import Path #Helps locate and check the image file.

from pydantic import BaseModel, ValidationError #Basemodel defines expected json structure
#ValidationError handles invalid structured responses.

from config import MODEL, client


# Define the structure of Gemini's response.
class RoomAnalysis(BaseModel):
    room_type: str
    main_features: list[str]
    suggested_caption: str
#this tells what fields to expect from gemini.


# Locate the image in the same folder as this Python file.
IMAGE_PATH = Path(__file__).resolve().parent / "room.jpg"
# file__ tells location of current python file.
# resolve() gets its full path
# .parent gets its containing folder.
# /room.jpg" adds the filename of the image.
#this mean this script looks for room.jpg in the same folder.

def main():

    # Check whether the image exists.
    if not IMAGE_PATH.is_file():
        print("Error: room.jpg was not found in the project folder.")
        return

    # Check whether the image is a JPEG.
    if IMAGE_PATH.suffix.lower() not in {".jpg", ".jpeg"}:
        print("Error: Please use a JPEG image.")
        return

    # Check whether the image is under 1 MB.
    if IMAGE_PATH.stat().st_size >= 1_000_000:
        print("Error: Image must be smaller than 1 MB.")
        return

    # Read the image in binary mode.
    with open(IMAGE_PATH, "rb") as image_file: #rb : read binary
        image_bytes = image_file.read()

    # Convert image bytes into a Base64 string.
    image_base64 = base64.b64encode(image_bytes).decode("utf-8")
    
    # 1. base64.b64encode(image_bytes) converts the image bytes into Base64 bytes.
    # 2. .decode("utf-8") converts those bytes into a normal Python string.

    # Preparing the question for Gemini
    prompt = """
    Analyze this room or building image for a real-estate listing.

    Return these three fields:

    1. room_type: Identify the type of room or building.
    2. main_features: List the main features clearly visible.
    3. suggested_caption: Write a property listing description
       in exactly three sentences.

    Only describe things visible in the image.
    Do not invent or assume information.
    """

    # Send the question and image together.
    interaction = client.interactions.create(
        model=MODEL,
        input=[
            {
                "type": "text", #my qn to gemini
                "text": prompt
            },
            {
                "type": "image", #photo
                "data": image_base64, #base64 encoded image
                "mime_type": "image/jpeg" #tells image format to gemini.
            }
        ],
        # request structured JSON.
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": RoomAnalysis.model_json_schema() # automatically generates the json schema from pydantic class.
        }
    )

    # Display Gemini's raw response.
    print("\nGemini's raw response:")
    print(interaction.output_text)

    # Validate Gemini's JSON using Pydantic.
    try:
        result = RoomAnalysis.model_validate_json(
            interaction.output_text
        )
        
        sentence_count = result.suggested_caption.count(".")

        if sentence_count != 3:
            print("Warning: Caption may not contain exactly three sentences.")

        print("\nThree-sentence property description:")
        print(result.suggested_caption)

        print("\nValidated structured JSON:")
        print(result.model_dump_json(indent=2))

    except ValidationError as error:
        print("\nThe response did not match the expected structure.")
        print(error)

if __name__ == "__main__":
    main()