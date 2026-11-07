import os
import requests
from dotenv import load_dotenv

load_dotenv()

url = os.getenv("QDRANT_URL")
api_key = os.getenv("QDRANT_API_KEY")

response = requests.get(
    f"{url}/collections",
    headers={"api-key": api_key}
)

print("Status:", response.status_code)
print(response.text)