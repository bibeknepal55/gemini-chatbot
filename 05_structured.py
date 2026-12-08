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

listings = [
    "3 BHK house for sale in Bhaisepati, Lalitpur. 4 aana land. Price: 3 crore 20 lakh.",

    "A spacious apartment in Baneshwor, Kathmandu with 2 bedrooms. 1.5 crore. Land area: 2.5 aana.",

    "Beautiful 5 BHK residential house located in Budhanilkantha. Built on 8 aana land. Asking price NPR 4,50,00,000.",

    "Residential land available in Tokha, Kathmandu. Area: 6 aana. Price NPR 90 lakh.",

    "Modern 3-bedroom apartment available in Lalitpur. Land area 2 aana. Contact for details."
]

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