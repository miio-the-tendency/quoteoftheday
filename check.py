import os
from google import genai

client = genai.Client()

print("Available models for your API key:\n")
for model in client.models.list():
    print(f"- {model.name}")