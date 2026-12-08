from pydantic import BaseModel # is the foundation we use to create structured data models.
from typing import Literal #Restricts a field to spectific values.
from pydantic import ValidationError 

from config import MODEL, client

class Property(BaseModel): # defining a model called Property. It represents one property listing.
    title: str
    location: str
    bedrooms: int | None = None
    price_npr: int | None = None
    land_area_aana: float | None = None
    property_type: Literal["house", "apartment", "land"] 

# The property description Gemini will analyze.

listings = [input("Describe the property details like title, location, bedrooms, price, land area, and property type (house, apartment, or land): ")]


for index, listing in enumerate(listings, start=1):

    print(f"\n--- Listing {index} ---")

    raw_text = ""

    try:
        interaction = client.interactions.create(
            model=MODEL,
            input=f"""
            Extract the property details from this listing:

            {listing}

            Rules:
            - Convert prices into NPR integers.
            - If price is missing, return null.
            - If bedrooms are missing or not applicable, return null.
            - Never invent missing information.
            - property_type must be house, apartment, or land.
            - Extract land area in aana as a number.
            """,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": Property.model_json_schema(),
            },
        )

        raw_text = interaction.output_text #rawtext preserves Gemini's original response.

        property_data = Property.model_validate_json(raw_text)

        print(property_data)

    except ValidationError as error: #catches problems with the data structure or field values.
        print("Validation failed: Gemini returned invalid data.")
        print("Raw output:", raw_text)
        print("Details:", error)

    except Exception as error:
        print("Could not process listing:", error)


interaction = client.interactions.create(
    model=MODEL,
    input=f"""
        Extract the property details from this listing: {listing}

        Rules:
        - Convert all prices into NPR as integers.
        - If the price is missing, return null.
        - Never invent or estimate missing information.
        - Classify property_type as house, apartment, or land.
        - Extract land area in aana as a number.
        """,
    response_format={ # Tells Gemini to return JSON matching our schema.
        "type": "text",
        "mime_type": "application/json",
        "schema": Property.model_json_schema() #Generates the required JSON structure.
    },
)

property_data = Property.model_validate_json(interaction.output_text) 
# Converts Gemini's JSON response into a validated Python Property object.

print(property_data)