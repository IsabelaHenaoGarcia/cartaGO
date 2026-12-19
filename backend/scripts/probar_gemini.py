import os
from dotenv import load_dotenv
from google import genai

load_dotenv()
clave = os.getenv("GEMINI_API_KEY", "")
modelo = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
print("Clave cargada:", "sí" if clave else "NO", "| longitud:", len(clave), "| modelo:", modelo)

client = genai.Client(api_key=clave)
try:
    nombres = [m.name for m in client.models.list()]
    flash = [n for n in nombres if "flash" in n]
    print("Modelos flash disponibles:", flash[:10])
except Exception as e:
    print("ERROR al listar modelos:", type(e).__name__, e)

try:
    r = client.models.generate_content(model=modelo, contents="Responde solo: hola Cartago")
    print("RESPUESTA:", r.text)
except Exception as e:
    print("ERROR al generar:", type(e).__name__, e)
