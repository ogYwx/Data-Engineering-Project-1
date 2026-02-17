from pathlib import Path
from langchain_groq import ChatGroq

folder = Path("langchain")
folder.mkdir(exist_ok=True)

output_file = folder / "output.txt"

model = ChatGroq(
    model="llama-3.1-8b-instant",
    temperature=0.0,
    max_retries=2,
    api_key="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" # env var werkt niet
)

response = model.invoke("This is a test. Reply with 'Hello, World!'")

with open(output_file, 'w') as f:
  f.write(f"{response.content}")