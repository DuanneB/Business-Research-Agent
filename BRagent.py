import re
from ddgs import DDGS
from google import genai

MODEL = "gemini-3.1-flash-lite"

# MISSION: take a business name
business = input("Business name: ").strip()
if not business:
    raise SystemExit("Please type a business name.")

# MISSION: search public sources
results = []
for topic in ["products", "customers", "social media website", "expansion plans news"]:
    try:
        results += DDGS().text(f"{business} {topic}", max_results=4)
    except Exception as error:
        print(f"No results for '{topic}': {error}")

if not results:
    raise SystemExit("No sources found. Try again in a few minutes.")

# remove repeated links, then number the sources
results = list({r["href"]: r for r in results}.values())
sources = ""
for number, r in enumerate(results, start=1):
    sources += f"[{number}] {r['title']} ({r['href']}) - {r['body']}\n"

# MISSION: write a 1-page brief (the prompt follows the mission)
prompt = f"""Write a 1-page brief (under 400 words) on {business}.

## What they sell
## Who their customers are
## Online presence
## 3 growth ideas
## Could not verify

Rules:
- Keep the "## " headings. Write every point as a "- " bullet, no paragraphs.
- Cite every point with its source number, like [2].
- Give exactly 3 different growth ideas, each starting with [IDEA].
- Put [UNVERIFIED] on any guess or conclusion, even if it has a citation.
- Use only the sources below, and only those about {business}.
- If none are about {business}, say no reliable information was found
  and do not borrow facts or ideas from other companies.

SOURCES:
{sources}"""

print("Writing... please wait", flush=True)
client = genai.Client()
response = client.models.generate_content(model=MODEL, contents=prompt)

# MISSION: flag anything it could not verify
brief = f"# Business brief: {business}\n"
section = ""
for line in response.text.splitlines():
    text = line.strip()
    if text.startswith("#") or (text.startswith("**") and text.endswith("**")):
        section = text
    elif (text and "could not verify" not in section.lower()
            and not re.search(r"\[\d|UNVERIFIED", text)):
        line = "- [UNVERIFIED] " + text.removeprefix("- ").removeprefix("* ")
    brief += line + "\n"

# MISSION: citations (list only the sources actually used)
used = re.findall(r"\d+", " ".join(re.findall(r"\[[\d, ]+\]", brief)))
brief += "\n## Sources\n"
for number, r in enumerate(results, start=1):
    if str(number) in used:
        brief += f"- [{number}] {r['href']}\n"

with open("brief.md", "w", encoding="utf-8") as file:
    file.write(brief)
print(brief)