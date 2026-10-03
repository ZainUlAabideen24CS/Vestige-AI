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
    candidate_names: list[str],
):
    """
    Extract action items (to-do tasks) from a meeting
    transcript or document text.

    candidate_names: full names of people who have access
    to this project (from project members / users), used
    so Gemini can match mentioned names to real accounts
    instead of guessing.

    Returns a list of:
        {
            "description": "...",
            "assigned_name": "Uzair" | None,
        }
    """

    if not text or not text.strip():
        return []

    names_text = (
        ", ".join(candidate_names)
        if candidate_names
        else "No known project members provided."
    )

    prompt = f"""
You are extracting action items (to-do tasks) from a
meeting transcript or business document.

KNOWN PEOPLE WHO MAY BE ASSIGNED TASKS:

{names_text}

TEXT:

{text[:12000]}

INSTRUCTIONS:

1. Find every concrete task, action, or commitment someone
   needs to do. Examples:
   "Uzair will work on the backend"
   "Ahmed needs to send the invoice"
   "I will follow up with the client next week"

2. For each action item, write a short, clear description
   in English, regardless of the transcript's language.

3. If the task is clearly assigned to one of the KNOWN
   PEOPLE listed above (by name, or by them speaking in
   first person about something they will do), set
   "assigned_name" to their exact name as it appears in
   the KNOWN PEOPLE list.

4. If no clear person is identified, set "assigned_name"
   to null.

5. Do not invent tasks that are not mentioned.

6. Do not include vague statements ("we should think about
   this") unless they describe a concrete follow-up action.

7. Keep descriptions concise (under 20 words each).

Return ONLY valid JSON, an array:

[
  {{
    "description": "Prepare the client invoice for October",
    "assigned_name": "Ahmed"
  }},
  {{
    "description": "Set up the staging server",
    "assigned_name": null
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

            results.append(
                {
                    "description": description,
                    "assigned_name": assigned_name,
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