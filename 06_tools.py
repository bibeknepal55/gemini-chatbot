from config import MODEL, client
import json

def convert_currency(amount, from_currency, to_currency):

    conversion_rates = {
        "usd": 1.0,  # Base currency
        "npr": 150.0,  # Example conversion rate: 1 USD
        "inr": 100.0,   # Example conversion rate: 1 USD
        "eur": 0.9,    # Example conversion rate: 1 USD
        "aud": 1.5,    # Example conversion rate: 1 USD
    }

    if from_currency not in conversion_rates or to_currency not in conversion_rates:
        raise ValueError("Invalid currency code")

    if amount <= 0:
        raise ValueError("Amount cannot be negative or zero.")

    usd_amount = amount / conversion_rates[from_currency]
    converted_amount = usd_amount * conversion_rates[to_currency]

    return round(converted_amount, 2)  # rounding to 2 decimal places for currency precision
    
def convert_area(value, from_unit, to_unit):

    conversion_factors = { # every unit in square feet.
        "aana": 342.25, # one aana is 342.25 square feet
        "ropani": 5476, # one ropani is 5476 square feet
        "sq_ft": 1, 
        "sq_m": 10.7639,
    }

    # Check if the provided units are valid.
    if from_unit not in conversion_factors:
        raise ValueError("Invalid source unit")

    if to_unit not in conversion_factors:
        raise ValueError("Invalid target unit")

    if value <= 0:
        raise ValueError("Area value cannot be negative or zero.")

    # Convert the original value into sq feet.
    square_feet = value * conversion_factors[from_unit]

    #converting sq feet into the target unit.
    result = square_feet / conversion_factors[to_unit]

    return round(result, 4)  # rounding to 4 decimal places for precision

# small property listings database for demonstration. hard coded (sample property db)
properties = [
    {"title": "3 BHK House", "location": "Bhaisepati", "price": 32000000},
    {"title": "2 BHK Apartment", "location": "Baneshwor", "price": 15000000},
    {"title": "5 BHK House", "location": "Budhanilkantha", "price": 45000000},
    {"title": "Residential Land", "location": "Tokha", "price": 9000000},
    {"title": "2 BHK Apartment", "location": "Lalitpur", "price": 12000000},
    {"title": "4 BHK House", "location": "Kathmandu", "price": 28000000},
    {"title": "Residential Land", "location": "Bhaktapur", "price": 7000000},
    {"title": "3 BHK Apartment", "location": "Patan", "price": 18000000},
    {"title": "2 BHK House", "location": "Kirtipur", "price": 11000000},
    {"title": "Commercial Land", "location": "Chabahil", "price": 25000000}
]

#Property search function.
def search_properties(location, max_price):

    results = []

    # Check every property in list(database).
    for property in properties:

        location_matches = (
            location.strip().lower()
            in property["location"].strip().lower()
        )

        price_matches = property["price"] <= max_price

        if location_matches and price_matches:
            results.append(property)

    return results

#area conversion tool declaration
area_tool = {
    "type": "function",
    "name": "convert_area",
    "description": ("Convert land area between aana, ropani,"
                    "and square feet or square meters."
                    "Use this function whenever the user asks"
                    "for an area unit conversion."
                    ),
    "parameters": {
        "type": "object",
        "properties": {
            "value": {
                "type": "number",
                "description": "The numeric value of the area to convert.",
            },
            "from_unit": {
                "type": "string",
                "enum": ["aana", "ropani", "sq_ft", "sq_m"],
                "description": "The unit of the input area value.",
            },
            "to_unit": {
                "type": "string",
                "enum": ["aana", "ropani", "sq_ft", "sq_m"],
                "description": "The unit to convert the area value to.",
            }
        },
        "required": ["value", "from_unit", "to_unit"],
    }
}

#property search tool declaration
property_tool = {
    "type": "function",
    "name": "search_properties",
    "description": (
        "Search the available property listings by location "
        "and maximum price. Use this function when the user "
        "asks to find properties in a particular location "
        "within a budget."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "location": {
                "type": "string",
                "description": "The location to search for."
            },
            "max_price": {
                "type": "integer",
                "description": "Maximum property price in NPR."
            }
        },
        "required": ["location", "max_price"]
    }
}

currency_tool = {
    "type": "function",
    "name": "convert_currency",
    "description": (
        "Convert currency between USD, NPR, INR, EUR, and AUD."
        "Use this function whenever the user asks"
        "for a currency conversion."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "amount": {
                "type": "number",
                "description": "The amount of money to convert.",
            },
            "from_currency": {
                "type": "string",
                "enum": ["usd", "npr", "inr", "eur", "aud"],
                "description": "The currency code to convert from.",
            },
            "to_currency": {
                "type": "string",
                "enum": ["usd", "npr", "inr", "eur", "aud"],
                "description": "The currency code to convert to.",
            }
        },
        "required": ["amount", "from_currency", "to_currency"],
    }
}

# connecting tool name to python functions
available_tools = {
    "convert_area": convert_area,
    "search_properties": search_properties,
    "convert_currency": convert_currency
}

# main function calling
def main():

    prompt = input("Ask questions: ")

    current_input = prompt

    previous_id = None

    try:
        while True:
            request = {
                "model": MODEL,
                "input": current_input,
                "tools": [area_tool, property_tool, currency_tool],
            }

            if previous_id is not None:
                request["previous_interaction_id"] = previous_id

            interaction = client.interactions.create(**request)

            function_results = []

            for step in interaction.steps:
                if step.type != "function_call":
                    continue

                print("Function called: ", step.name)
                print("Function arguments: ", step.arguments)

                function = available_tools.get(step.name) #finds the correct python function using gemini's function call name.

                if function is None:
                    continue

                try:
                    result = function(**step.arguments) #function calling.
                    print("Python function result: ", result)

                except Exception as e:
                    result = {"error": str(e)}
                    print("Error occurred while executing the function: ", e)

                #packages python result, so gemini can receive it.
                function_results.append({
                    "type": "function_result",
                    "name": step.name,
                    "call_id": step.id,
                    "result": json.dumps(result, ensure_ascii=False)
                })

            if not function_results:
                print("Gemini's response: ", interaction.output_text)
                break

            current_input = function_results
            previous_id = interaction.id

    except Exception as e:
        print("An error occurred: ", e)

if __name__ == "__main__": #tells Python to execute main() when i run this file directly.
    main()

            
