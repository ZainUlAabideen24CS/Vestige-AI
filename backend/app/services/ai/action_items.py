import os
import json
import re
import time

from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

MODEL = os.getenv(
    "GEMINI_TEXT_MODEL",
    "gemini-3.6-flash",
)

FALLBACK_MODEL = os.getenv(
    "GEMINI_TEXT_MODEL_FALLBACK",
    "gemini-3.5-flash-lite",
)

MAX_RETRIES = 3
RETRY_BASE_DELAY_SECONDS = 8.0


def _extract_json(text):
    if not text:
        return None

    text = text.strip()

    text = re.sub(
        r"^```(?:json)?\s*",
        "",
        text,
        flags=re.IGNORECASE,
    )

    text = re.sub(
        r"\s*```$",
        "",
        text,
    )

    try:
        return json.loads(text)
    except Exception:
        pass

    start = text.find("[")
    end = text.rfind("]")

    if start != -1 and end > start:

        try:
            return json.loads(text[start:end + 1])
        except Exception:
            pass

    return None


def _try_model_with_retry(prompt: str, model: str):

    last_error = None

    for attempt in range(1, MAX_RETRIES + 1):

        try:
            print(
                f"[action_items] Using model: {model} "
                f"(attempt {attempt}/{MAX_RETRIES})"
            )

            return client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.0,
                ),
            )

        except Exception as e:
            last_error = e
            error_text = str(e)
            is_overload = "503" in error_text or "UNAVAILABLE" in error_text

            if is_overload and attempt < MAX_RETRIES:
                wait_time = RETRY_BASE_DELAY_SECONDS * attempt
                print(
                    f"[action_items] Model overloaded "
                    f"(attempt {attempt}/{MAX_RETRIES}), "
                    f"retrying in {wait_time:.0f}s..."
                )
                time.sleep(wait_time)
                continue

            raise last_error

    raise last_error


def _call_with_fallback(prompt: str):

    try:
        return _try_model_with_retry(prompt, MODEL)

    except Exception as primary_error:
        error_text = str(primary_error)
        is_overload = "503" in error_text or "UNAVAILABLE" in error_text

        if not is_overload:
            raise primary_error

        print(
            f"[action_items] Primary model {MODEL} "
            f"unavailable, switching to {FALLBACK_MODEL}"
        )

        return _try_model_with_retry(prompt, FALLBACK_MODEL)


def extract_action_items(
    text: str,
    known_people: list[dict],
):
    """
    Extract action items (to-do tasks) from a meeting
    transcript or document text.

    known_people: list of {"name": str, "role": str}
        role is one of: "Employee", "Project Manager"
        These are the ONLY people who can be assigned tasks.
        Anyone else mentioned in the text is assumed to be
        a Client (an external person, not someone who does
        implementation work).

    Returns a list of:
        {
            "description": "...",
            "assigned_name": "Uzair" | None,
            "confidence": "high" | "low",
        }
    """

    if not text or not text.strip():
        return []

    if known_people:
        people_lines = "\n".join(
            f"- {p['name']} ({p['role']})"
            for p in known_people
        )
    else:
        people_lines = "No known employees were provided."

    prompt = f"""
You are extracting action items (to-do tasks) from a
meeting transcript or business document, and deciding
who on the internal team should do each task.

KNOWN INTERNAL TEAM (Employees / Project Managers who can
be assigned tasks):

{people_lines}

Anyone mentioned in the text who is NOT in this list is a
CLIENT (an external person). Clients do not personally do
implementation work (coding, fixing bugs, writing documents,
configuring systems, etc). When a client asks for something
to be done, that work must be assigned to one of the KNOWN
INTERNAL TEAM members above, based on context.

TEXT:

{text[:12000]}

INSTRUCTIONS:

1. Find every concrete task, action, or commitment that the
   internal team needs to do. This includes:
   - Someone saying they will personally do something
     ("Uzair will work on the backend")
   - One team member assigning another a task
     ("Ramzan, you handle the invoice")
   - A CLIENT requesting work to be done
     ("Change the button and fix the login issue" said by
     a client -> this is implementation work for the team,
     NOT a task for the client themselves)

2. For each action item, write a short, clear description
   in English, regardless of the transcript's language.

3. Decide who from the KNOWN INTERNAL TEAM should do it:

   a) If a specific person is named explicitly or clearly
      implied ("Awais, you will do this"), use their exact
      name from the KNOWN INTERNAL TEAM list, and set
      confidence to "high".

   b) If a CLIENT requests work and exactly one internal
      team member is clearly the right fit based on context
      (e.g. only one developer present, or the conversation
      makes it obvious), assign it to them with confidence
      "high".

   c) If a CLIENT requests work and it is NOT clear which
      internal team member should do it (e.g. multiple
      employees present with no clear owner, or no strong
      contextual signal), still extract the task, set
      "assigned_name" to your best guess (or null if you
      truly cannot guess), and set confidence to "low".

   d) Never assign a task to a CLIENT. Tasks are always
      done by someone from the KNOWN INTERNAL TEAM.

   e) Never guess an assignment with high confidence just
      because someone's name was mentioned in a different
      context. Only use "high" confidence when the evidence
      is clear and direct.

4. Do not invent tasks that are not mentioned or implied.

5. Do not include vague statements ("we should think about
   this") unless they describe a concrete follow-up action.

6. Keep descriptions concise (under 20 words each).

Return ONLY valid JSON, an array:

[
  {{
    "description": "Fix the login issue on the client portal",
    "assigned_name": "Awais",
    "confidence": "high"
  }},
  {{
    "description": "Prepare the client invoice for October",
    "assigned_name": "Ahmed",
    "confidence": "low"
  }}
]

If there are no action items, return an empty array: []
"""

    try:

        print(
            f"[action_items] Asking Gemini ({MODEL}) "
            "to extract action items..."
        )

        response = _call_with_fallback(prompt)

        response_text = getattr(response, "text", "")

        if not response_text:
            print("[action_items] Empty response from Gemini.")
            return []

        data = _extract_json(response_text)

        if not isinstance(data, list):
            print("[action_items] Invalid JSON response.")
            return []

        results = []

        for item in data:

            if not isinstance(item, dict):
                continue

            description = str(
                item.get("description", "")
            ).strip()

            if not description:
                continue

            assigned_name = item.get("assigned_name")

            if assigned_name:
                assigned_name = str(assigned_name).strip()

                if not assigned_name:
                    assigned_name = None

            confidence = str(
                item.get("confidence", "low")
            ).strip().lower()

            if confidence not in ("high", "low"):
                confidence = "low"

            results.append(
                {
                    "description": description,
                    "assigned_name": assigned_name,
                    "confidence": confidence,
                }
            )

        print(
            f"[action_items] Extracted {len(results)} "
            "action items."
        )

        return results

    except Exception as e:

        print(
            f"[action_items] Extraction failed: {e}"
        )

        # Never crash the whole job over this.
        return []