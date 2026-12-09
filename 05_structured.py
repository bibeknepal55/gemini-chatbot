from pydantic import BaseModel # is the foundation we use to create structured data models.
from typing import Literal #Restricts a field to spectific values.
from pydantic import ValidationError 

from config import MODEL, client

class Property(BaseModel): # defining a model called Property. It represents one property listing.
    title: str
    location: str | None = None
    bedrooms: int | None = None
    price_npr: int | None = None
    land_area_aana: float | None = None
    property_type: Literal["house", "apartment", "land"] 

# The property description Gemini will analyze.
listings = [input("Describe the property details like title, location, bedrooms, price, land area, and property type (house, apartment, or land): ")]


for index, listing in enumerate(listings, start=1):

    print(f"\n--- Listings ---")

    raw_text = ""

    try:
        interaction = client.interactions.create(
            model=MODEL,
            input=f"""
            Extract the property details from this listing:

            {listing}

            Rules:
            - Convert prices into NPR integers (e.g., 4 cr -> 40000000, 90 lakh -> 9000000).
            - If location is missing, return null.
            - If price is missing, return null.
            - If bedrooms are missing or not applicable, return null.
            - If land area is missing, return null.
            - Never invent, guess, or assume missing information.
            - property_type must be house, apartment, or land.
            - Extract land area in aana as a number.
            - Do not duplicate information.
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



