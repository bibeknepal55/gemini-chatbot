from dotenv import load_dotenv
from google import genai

# Load the API key from .env
load_dotenv()

# Gemini model
MODEL = "gemini-3.5-flash-lite"

# Create Gemini client

client = genai.Client() # ->
#creates the object used to communicate with Gemini.
# & reads the API key from the environment variable. 
# If you want to use a different API key, 
# you can pass it as an argument to the Client constructor.