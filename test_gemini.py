from google import genai

API_KEY = "YOUR_GEMINI_API_KEY"
client = genai.Client(api_key=API_KEY)

try:
    response = client.models.generate_content(
        model='gemini-2.0-flash',
        contents='Say hello'
    )
    print('Key is WORKING:', response.text)
except Exception as e:
    print('Key FAILED:', e)