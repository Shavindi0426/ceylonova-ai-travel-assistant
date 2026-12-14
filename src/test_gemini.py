
from dotenv import load_dotenv
from google import genai
import os

# Load environment variables
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("GEMINI_API_KEY not found. Check your .env file.")

# Create Gemini client
client = genai.Client(api_key=api_key)

try:
    response = client.models.generate_content(
        model="gemini-3.8-flash",
        contents="Say: Sri Lanka Tourism RAG Gemini API connection successful!"
    )

    print("Gemini API connection successful!")
    print(response.text)

except Exception as error:
    print("Gemini API connection failed.")
    print(f"Error: {error}")
