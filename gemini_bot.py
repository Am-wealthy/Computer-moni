import os
import google.generativeai as genai
from PIL import Image
import io

# Use the key you just gave me
genai.configure(api_key="AQ.Ab8RN6LgJM6knUdXYWLCpMapMdwSvfrDj9i38zmZfEPKrU5J2Q")

def create_thumbnail(prompt):
    model = genai.GenerativeModel('gemini-2.0-flash-exp')
    response = model.generate_content([prompt])
    
    if response.files:
        img_data = response.files[0].data
        img = Image.open(io.BytesIO(img_data))
        # Save to your project folder
        filename = "thumbnail.jpg"
        img.save(filename)
        print(f"Saved {filename}")
        return filename
    else:
        print("No image generated.")
        return None

if __name__ == "__main__":
    # Example prompt
    create_thumbnail("High contrast YouTube thumbnail of a golden car on a mountain road")
