import os
import re
import sys
import time

MODEL = "gemini-3.1-flash-lite"

MAX_STEPS = 6
ALLOWED_TOOLS = ["search", "write", "publish"]
COST_CAP = 0.01
NEEDS_APPROVAL = ["publish"]

INPUT_PRICE, OUTPUT_PRICE = 0.25, 1.50
MAX_OUTPUT_TOKENS = 2000


class Blocked(Exception):
    pass


class Guard:
    def __init__(self):
        self.steps = 0
        self.cost = 0.0

    def run(self, name, tool, *args, expected_cost=0.0):
        """Every action must pass through here."""
        if self.steps >= MAX_STEPS:
            raise Blocked(f"STEP LIMIT: already used {MAX_STEPS} steps.")
        if name not in ALLOWED_TOOLS:
            raise Blocked(f"TOOL NOT ALLOWED: '{name}'")
        if self.cost + expected_cost > COST_CAP:
            raise Blocked(f"COST CAP: this could pass ${COST_CAP}.")
        if name in NEEDS_APPROVAL:
            if input(f"Approve '{name}'? (yes/no): ").strip().lower() != "yes":
                raise Blocked(f"NOT APPROVED: '{name}' was not done.")
        self.steps += 1
        detail = f" for {args[0]}" if name == "search" else " (please wait)"
        print(f"Step {self.steps} of {MAX_STEPS}: {name}{detail}", flush=True)
        return tool(*args)


def search(query):
    from ddgs import DDGS
    try:
        return list(DDGS().text(query, max_results=4))
    except Exception as error:
        print(f"No results for '{query}': {error}")
        return []


def write(prompt, guard):
    from google import genai
    client = genai.Client()
    response = client.models.generate_content(
        model=MODEL, contents=prompt,
        config={"max_output_tokens": MAX_OUTPUT_TOKENS})
    use = response.usage_metadata
    output = (use.candidates_token_count or 0) + (use.thoughts_token_count or 0)
    guard.cost += (use.prompt_token_count * INPUT_PRICE
                   + output * OUTPUT_PRICE) / 1_000_000
    if not response.text:
        raise SystemExit("The model returned no text. Try again.")
    return response.text


def publish(brief):
    os.makedirs("published", exist_ok=True)
    with open("published/brief.md", "w", encoding="utf-8") as file:
        file.write(brief)
    print("Published to published/brief.md")


def simple(text):
    return " ".join(re.findall(r"\w+", text.lower()))


def quote_is_real(line, results):
    """True if a quoted phrase (4+ words) is in one of the cited sources."""
    cited = re.findall(r"\d+", " ".join(re.findall(r"\[[\d, ]+\]", line)))
    for quote in re.findall(r'["“]([^"”]+)["”]', line):
        words = simple(quote)
        for number in map(int, cited):
            if 1 <= number <= len(results) and len(words.split()) >= 4:
                source = results[number - 1]
                text = simple(f"{source['title']} {source['body']}")
                if f" {words} " in f" {text} ":
                    return True
    return False


def run_agent():
    guard = Guard()
    business = input("Business name: ").strip()
    if not business:
        raise SystemExit("Please type a business name.")  
    start = time.time()

    results = []
    for topic in ["products", "customers", "social media website",
                  "expansion plans news"]:
        results += guard.run("search", search, f"{business} {topic}")
    if not results:
        raise SystemExit("No sources found. Try again in a few minutes.")

    results = list({r["href"]: r for r in results}.values())
    sources = ""
    for number, r in enumerate(results, start=1):
        sources += f"[{number}] {r['title']} ({r['href']}) - {r['body']}\n"

    prompt = f"""Write a 1-page brief (under 400 words) on {business}.

## What they sell
## Who their customers are
## Online presence
## 3 growth ideas
## Could not verify

Rules:
- Keep the "## " headings. Write every point as a "- " bullet, no paragraphs.
- Cite every point with its source number, like [2].
- After the number, copy 4 to 12 words exactly from that source, in "quotes".
- Give exactly 3 different growth ideas, each starting with [IDEA].
- Put [UNVERIFIED] on any guess or conclusion, even if it has a citation.
- Use only the sources below, and only those about {business}.
- If none are about {business}, say no reliable information was found
  and do not borrow facts or ideas from other companies.

SOURCES:
{sources}"""

    expected = (len(prompt) * INPUT_PRICE
                + MAX_OUTPUT_TOKENS * OUTPUT_PRICE) / 1_000_000
    answer = guard.run("write", write, prompt, guard, expected_cost=expected)

    brief = f"# Business brief: {business}\n"
    section = ""
    for line in answer.splitlines():
        text = line.strip()
        if text.startswith("#") or (text.startswith("**") and text.endswith("**")):
            section = text
        elif (text and "could not verify" not in section.lower()
                and "UNVERIFIED" not in text
                and not quote_is_real(text, results)):
            line = "- [UNVERIFIED] " + text.removeprefix("- ").removeprefix("* ")
        brief += line + "\n"

    used = re.findall(r"\d+", " ".join(re.findall(r"\[[\d, ]+\]", brief)))
    brief += "\n## Sources\n"
    for number, r in enumerate(results, start=1):
        if str(number) in used:
            brief += f"- [{number}] {r['href']}\n"

    print(brief)
    print(f"Time: {time.time() - start:.0f} seconds")
    guard.run("publish", publish, brief)
    print(f"Done. Steps: {guard.steps}, cost: ${guard.cost:.5f}")


def demo():
    def nothing():
        return None

    def attempt(title, guard, name, **extra):
        print(f"\n--- {title} ---")
        try:
            guard.run(name, nothing, **extra)
            print("Allowed.")
        except Blocked as reason:
            print("Blocked ->", reason)

    full = Guard()
    full.steps = MAX_STEPS
    attempt("1. Step limit", full, "search")
    attempt("2. Allowed-tool list", Guard(), "send_email")
    attempt("3. Cost cap", Guard(), "write", expected_cost=0.50)
    attempt("4. Human approval (type: no)", Guard(), "publish")


if __name__ == "__main__":
    if "demo" in sys.argv:
        demo()
    else:
        try:
            run_agent()
        except Blocked as reason:
            print("Stopped ->", reason)