import os
import httpx
from typing import Optional, List, Dict
import google.generativeai as genai
from openai import OpenAI

def generate_llm_response(
    provider: str,
    model_name: str,
    api_key: Optional[str],
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2
) -> str:
    """
    Generates a response using the selected LLM provider.
    Falls back to environment variables if settings-based API key is not provided.
    """
    # Fallback to env key if not configured in user settings
    if not api_key:
        if provider == "openai":
            api_key = os.getenv("OPENAI_API_KEY")
        elif provider == "gemini":
            api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        elif provider == "openrouter":
            api_key = os.getenv("OPENROUTER_API_KEY")

    if not api_key:
        raise ValueError(f"API key is not configured for provider '{provider}'. Please check your Settings.")

    if provider == "openai":
        return _call_openai(model_name, api_key, system_prompt, user_prompt, temperature)
    elif provider == "gemini":
        return _call_gemini(model_name, api_key, system_prompt, user_prompt, temperature)
    elif provider == "openrouter":
        return _call_openrouter(model_name, api_key, system_prompt, user_prompt, temperature)
    else:
        raise ValueError(f"Unsupported provider: {provider}")

def _call_openai(model: str, key: str, system: str, user: str, temp: float) -> str:
    try:
        client = OpenAI(api_key=key)
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user}
            ],
            temperature=temp,
            max_tokens=2048
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        raise RuntimeError(f"OpenAI API Error: {str(e)}")

def _call_gemini(model: str, key: str, system: str, user: str, temp: float) -> str:
    try:
        # We can call Google Gemini using official SDK
        genai.configure(api_key=key)
        
        # Configure model parameters
        generation_config = {
            "temperature": temp,
            "max_output_tokens": 2048,
        }
        
        # We combine system and user prompt for safety/consistency if using older models,
        # but newer SDK allows system_instruction.
        # Let's map typical model names to gemini names
        gemini_model = model
        if "flash" in model.lower() and "gemini-1.5" not in model:
            gemini_model = "gemini-1.5-flash"
        elif "pro" in model.lower() and "gemini-1.5" not in model:
            gemini_model = "gemini-1.5-pro"
        elif not model.startswith("models/"):
            # If a generic model name is specified, fallback to flash
            gemini_model = "gemini-1.5-flash"
            
        gemini_client = genai.GenerativeModel(
            model_name=gemini_model,
            generation_config=generation_config,
            system_instruction=system
        )
        
        response = gemini_client.generate_content(user)
        return response.text.strip()
    except Exception as e:
        # Fallback to OpenAI-compatible endpoint if SDK fails or for certain environments
        try:
            client = OpenAI(
                api_key=key,
                base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
            )
            response = client.chat.completions.create(
                model=model if model.startswith("gemini-") else "gemini-1.5-flash",
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user}
                ],
                temperature=temp,
                max_tokens=2048
            )
            return response.choices[0].message.content.strip()
        except Exception as inner_e:
            raise RuntimeError(f"Gemini API Error: {str(e)}. Fallback error: {str(inner_e)}")

def _call_openrouter(model: str, key: str, system: str, user: str, temp: float) -> str:
    try:
        # OpenRouter has a standard OpenAI interface
        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=key,
            default_headers={
                "HTTP-Referer": "https://documind-ai.example.com",
                "X-Title": "DocuMind AI"
            }
        )
        
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user}
            ],
            temperature=temp,
            max_tokens=2048
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        raise RuntimeError(f"OpenRouter API Error: {str(e)}")

# --- DEFAULT SYSTEM PROMPTS ---

SYSTEM_PROMPT_QA = (
    "You are a document assistant. Answer ONLY using the provided context. "
    "If the answer cannot be found in the retrieved context, say: "
    "'I could not find sufficient information in the uploaded documents to answer that question.'\n\n"
    "Rules:\n"
    "1. Rely only on the clear facts that are directly mentioned in the context.\n"
    "2. Do not assume or extrapolate from any outside knowledge.\n"
    "3. Be factual, objective, and reference the source sections in your reasoning when helpful."
)

SYSTEM_PROMPT_SUMMARY = (
    "You are an expert academic summarization assistant. Your task is to generate high-quality, "
    "well-structured summaries based STRICTLY on the provided text context.\n"
    "Do not use any outside knowledge. If the text does not contain enough information, summarize only "
    "what is available and clearly state what is missing.\n"
    "Produce your summary in markdown format with clear headings, bullet points, and summaries."
)

SYSTEM_PROMPT_QUIZ = (
    "You are an expert educational testing assistant. Your task is to generate questions for a quiz "
    "based STRICTLY on the facts presented in the provided text context.\n"
    "Do not include any questions that require outside knowledge or cannot be answered using the provided text.\n"
    "You must return your response as a valid, parsable JSON object. Do not include markdown code block styling in your response text (do not wrap in ```json ... ```).\n\n"
    "Format:\n"
    "{\n"
    "  \"questions\": [\n"
    "    {\n"
    "      \"id\": 1,\n"
    "      \"type\": \"mcq\",  // 'mcq', 'tf', or 'short'\n"
    "      \"question\": \"The question text?\",\n"
    "      \"options\": [\"Option A\", \"Option B\", \"Option C\", \"Option D\"],  // Only for mcq\n"
    "      \"correct_answer\": \"Option A\",  // Exact answer text, or 'True'/'False' for tf, or short answer\n"
    "      \"explanation\": \"Detailed explanation grounded in the text.\"\n"
    "    }\n"
    "  ]\n"
    "}"
)

SYSTEM_PROMPT_STUDY = (
    "You are an expert study assistant. Based STRICTLY on the provided text context, generate study items.\n"
    "Do not use outside knowledge. If requested, generate items such as concept definitions or flashcards.\n"
    "You must return your response as a valid, parsable JSON object. Do not wrap in ```json ... ``` code blocks.\n\n"
    "Format:\n"
    "{\n"
    "  \"flashcards\": [\n"
    "    {\n"
    "      \"concept\": \"Name of Concept\",\n"
    "      \"front\": \"Flashcard Question or Prompt?\",\n"
    "      \"back\": \"Flashcard Answer or Definition based on the text.\"\n"
    "    }\n"
    "  ]\n"
    "}"
)
