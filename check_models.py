import google.generativeai as genai
from config import GEMINI_API_KEY

# Configure Gemini
genai.configure(api_key=GEMINI_API_KEY)

print("Checking available Gemini models...")
print("="*50)

try:
    # List all available models
    models = genai.list_models()

    print("Available models:")
    for model in models:
        print(f"- {model.name}")

    print("\n" + "="*50)

    # Try different model names that might work
    import google.generativeai as genai

    # Configure Gemini
    genai.configure(api_key=GEMINI_API_KEY)

    # Try the basic model that should definitely work
    model = genai.GenerativeModel('gemini-pro')
    print("✅ Using: gemini-pro")

except Exception as e:
    print(f"Error: {e}")

print("\n" + "="*50)
print("Recommended models to try:")
print("1. gemini-pro")
print("2. gemini-1.0-pro")
print("3. models/gemini-pro")
print("="*50)
