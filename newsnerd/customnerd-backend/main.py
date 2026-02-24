from helper_functions import *
from fastapi import FastAPI, BackgroundTasks, HTTPException, UploadFile, Query, Form, File
from fastapi.responses import StreamingResponse, Response
from starlette.responses import JSONResponse

import asyncio
from sse_starlette.sse import EventSourceResponse
from concurrent.futures import ThreadPoolExecutor
import math
import uuid
import json
from urllib.parse import unquote
import time
import re
from collections import Counter
import unicodedata

from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional

from helper_functions import * 
import heapq
import json
import json5  

import logging
import os
import shutil

#Sim search
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from collections import defaultdict
from openai_prompts import *

logging.basicConfig(level=logging.INFO)

# Global variable to track missing modules
missing_modules = {}
failed_imports = {}

# Global variable to track all warnings (modules, API keys, etc.)
all_warnings = {}

def safe_import_module(module_name, import_statement=None, description=None):
    """
    Safely import a module and track failures.
    
    Parameters:
    - module_name (str): Name of the module to import
    - import_statement (str): Optional custom import statement (e.g., "from X import *")
    - description (str): Optional description of what the module is used for
    
    Returns:
    - bool: True if import succeeded, False otherwise
    """
    try:
        if import_statement:
            # Execute custom import statement
            exec(import_statement, globals())
        else:
            # Standard import
            __import__(module_name)
        
        if module_name in missing_modules:
            del missing_modules[module_name]
        if module_name in failed_imports:
            del failed_imports[module_name]
        return True
    except ModuleNotFoundError as e:
        error_msg = str(e)
        missing_modules[module_name] = {
            "error": error_msg,
            "description": description or f"Module {module_name}",
            "module_name": error_msg.split("'")[1] if "'" in error_msg else module_name
        }
        failed_imports[module_name] = error_msg
        logging.error(f"⚠️ MODULE NOT FOUND: {module_name}")
        logging.error(f"   Error: {error_msg}")
        if description:
            logging.error(f"   Description: {description}")
        logging.error(f"   Application will continue, but functionality may be limited.")
        logging.error(f"   To install: pip install {missing_modules[module_name]['module_name']}")
        return False
    except Exception as e:
        error_msg = str(e)
        missing_modules[module_name] = {
            "error": error_msg,
            "description": description or f"Module {module_name}",
            "module_name": module_name
        }
        failed_imports[module_name] = error_msg
        logging.error(f"⚠️ IMPORT ERROR: {module_name}")
        logging.error(f"   Error: {error_msg}")
        if description:
            logging.error(f"   Description: {description}")
        logging.error(f"   Application will continue, but functionality may be limited.")
        return False

# Safely import user modules
safe_import_module("user_list_search", "from user_list_search import *", "ID-specific search functionality")
safe_import_module("user_search_apis", "from user_search_apis import *", "Normal search API functionality")

def check_missing_api_keys():
    """
    Check for missing API keys and add them to the warnings system.
    """
    import os
    from dotenv import load_dotenv
    load_dotenv('variables.env', override=False)
    
    # Get current LLM preference
    llm_preference = os.getenv('LLM', 'OpenAI').strip('"').strip()
    
    # Check required API keys based on LLM preference
    if llm_preference.lower() == 'gemini':
        gemini_key = os.getenv('GEMINI_API_KEY', '').strip('"').strip()
        if not gemini_key or gemini_key == '':
            all_warnings['GEMINI_API_KEY'] = {
                "type": "missing_api_key",
                "description": "Gemini API Key",
                "message": "GEMINI_API_KEY not found in environment variables",
                "solution": "Add GEMINI_API_KEY to variables.env file"
            }
        elif 'GEMINI_API_KEY' in all_warnings:
            del all_warnings['GEMINI_API_KEY']
    else:
        openai_key = os.getenv('OPENAI_API_KEY', '').strip('"').strip()
        if not openai_key or openai_key == '':
            all_warnings['OPENAI_API_KEY'] = {
                "type": "missing_api_key",
                "description": "OpenAI API Key",
                "message": "OPENAI_API_KEY not found in environment variables",
                "solution": "Add OPENAI_API_KEY to variables.env file"
            }
        elif 'OPENAI_API_KEY' in all_warnings:
            del all_warnings['OPENAI_API_KEY']
    
    # Check for other optional but commonly used API keys
    optional_keys = {
        'ENTREZ_EMAIL': 'Entrez Email (required for PubMed)'
    }
    
    for key, description in optional_keys.items():
        key_value = os.getenv(key, '').strip('"').strip()
        if not key_value or key_value == '':
            all_warnings[key] = {
                "type": "missing_api_key",
                "description": description,
                "message": f"{key} not found in environment variables",
                "solution": f"Add {key} to variables.env file"
            }
        elif key in all_warnings:
            del all_warnings[key]

# Check for missing API keys on startup
check_missing_api_keys()

update_queues = defaultdict(asyncio.Queue)
session_status = {}
session_final_payloads = {}
session_last_update_ts = {}
app = FastAPI()

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(BACKEND_DIR)
DEFAULT_FRONTEND_ENV_PATH = os.path.join(BASE_DIR, "customnerd-website", "user_env.js")
FALLBACK_FRONTEND_ENV_PATH = os.path.join(
    BACKEND_DIR, "saved_states", "NewsNerd", "user_env.js"
)


def get_frontend_env_path():
    configured_path = str(os.getenv("FRONTEND_ENV_PATH", "")).strip()
    candidates = [configured_path, DEFAULT_FRONTEND_ENV_PATH, FALLBACK_FRONTEND_ENV_PATH]
    for path in candidates:
        if path and os.path.exists(path):
            return path
    return configured_path or DEFAULT_FRONTEND_ENV_PATH


def parse_frontend_env_content(raw_content):
    start_idx = raw_content.find("{")
    end_idx = raw_content.rfind("}") + 1
    if start_idx == -1 or end_idx == 0:
        raise ValueError("Could not find valid JSON object in config file")
    return json5.loads(raw_content[start_idx:end_idx])


def read_frontend_env_config():
    config_path = get_frontend_env_path()
    with open(config_path, "r", encoding="utf-8") as file:
        return parse_frontend_env_content(file.read())

@app.on_event("startup")
async def startup_event():
    """Log missing modules and API keys on application startup."""
    global app_loop
    app_loop = asyncio.get_running_loop()

    # Update all_warnings with missing modules
    for module_name, info in missing_modules.items():
        all_warnings[f"module_{module_name}"] = {
            "type": "missing_module",
            "description": info.get('description', module_name),
            "message": info.get('error', 'Module not found'),
            "solution": f"pip install {info.get('module_name', module_name)}"
        }
    
    # Check API keys again on startup
    check_missing_api_keys()
    
    if all_warnings:
        logging.warning("=" * 60)
        logging.warning("⚠️  WARNINGS DETECTED")
        logging.warning("=" * 60)
        for warning_key, warning_info in all_warnings.items():
            logging.warning(f"{warning_info.get('description', warning_key)}: {warning_info.get('message', 'N/A')}")
            logging.warning(f"  Solution: {warning_info.get('solution', 'N/A')}")
            logging.warning("-" * 60)
        logging.warning("Application will continue running, but some features may be unavailable.")
        logging.warning("Use /check_missing_modules endpoint to get detailed information.")
        logging.warning("Use /fetch_hard_backup_config endpoint to perform a hard reset if needed.")
        logging.warning("=" * 60)
    else:
        logging.info("✅ All required modules and API keys are available.")

cors_origins_raw = os.getenv("CORS_ALLOWED_ORIGINS", "")
cors_origin_regex = os.getenv("CORS_ALLOW_ORIGIN_REGEX", r"https://.*\.vercel\.app")
cors_origins = [origin.strip() for origin in cors_origins_raw.split(",") if origin.strip()]

if not cors_origins:
    cors_origins = [
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_origin_regex=(cors_origin_regex or None),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


executor = ThreadPoolExecutor()

# Create a global event loop
loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)
app_loop = None

def run_in_executor(func, *args):
    return loop.run_in_executor(executor, func, *args)


def dispatch_update(session_id, data):
    """
    Thread-safe update dispatch that works from FastAPI background threads.
    """
    try:
        if app_loop and app_loop.is_running():
            asyncio.run_coroutine_threadsafe(send_update(session_id, data), app_loop)
            return

        try:
            running_loop = asyncio.get_running_loop()
            running_loop.create_task(send_update(session_id, data))
        except RuntimeError:
            asyncio.run(send_update(session_id, data))
    except Exception as e:
        logging.error(f"Failed to dispatch update for session {session_id}: {e}")


def is_final_payload(data):
    return isinstance(data, dict) and ("end_output" in data or "final_output" in data)


def sanitize_news_disclaimer(text):
    """
    Remove inherited non-news disclaimers and enforce a NewsNerd-safe disclaimer.
    """
    cleaned = str(text or "")
    cleaned = re.sub(
        r"(?is)\n*[*\s]*(?:disclaimer|descargo de responsabilidad)\s*:?\s*[*\s].*$",
        "",
        cleaned,
    ).strip()
    cleaned = re.sub(
        r"(?is)\n*.*(?:professional medical advice|qualified healthcare provider|proveedor de atencion medica calificado).*$",
        "",
        cleaned,
    ).strip()
    return (
        f"{cleaned}\n\n"
        "**Disclaimer:** This response is for informational purposes. "
        "Verify key facts with reliable news sources."
    ).strip()


def normalize_language_choice(value):
    normalized = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode("ascii").strip().lower()
    if normalized in {"es", "spanish", "espanol", "castellano"} or "spanish" in normalized or "espanol" in normalized:
        return "spanish"
    if normalized in {"fr", "french", "francais"} or "french" in normalized or "francais" in normalized:
        return "french"
    if normalized in {"de", "german", "deutsch"} or "german" in normalized or "deutsch" in normalized:
        return "german"
    if normalized in {"nl", "dutch", "nederlands"} or "dutch" in normalized or "nederlands" in normalized:
        return "dutch"
    if normalized in {"pt", "portuguese", "portugues", "brasil"} or "portuguese" in normalized or "portugues" in normalized:
        return "portuguese"
    if normalized in {"uk", "ua", "ukrainian", "ukrainska", "ukrainsky"} or "ukrainian" in normalized or "ukrainsk" in normalized:
        return "ukrainian"
    if normalized in {"ru", "russian", "russkiy"} or "russian" in normalized or "russkiy" in normalized:
        return "russian"
    return "english"


def resolve_presentation_language(source_language, presentation_language):
    source = normalize_language_choice(source_language)
    raw_presentation = unicodedata.normalize("NFKD", str(presentation_language or "")).encode("ascii", "ignore").decode("ascii").strip().lower()
    if raw_presentation in {"", "default"}:
        requested_presentation = "english"
    else:
        requested_presentation = normalize_language_choice(raw_presentation)
    all_languages = {"english", "spanish", "french", "german", "dutch", "portuguese", "ukrainian", "russian"}
    allowed = {
        "english": all_languages,
        "spanish": all_languages,
        "french": all_languages,
        "german": all_languages,
        "dutch": all_languages,
        "portuguese": all_languages,
        "ukrainian": all_languages,
        "russian": all_languages,
    }
    defaults = {
        "english": "english",
        "spanish": "english",
        "french": "english",
        "german": "english",
        "dutch": "english",
        "portuguese": "english",
        "ukrainian": "english",
        "russian": "english",
    }

    if requested_presentation in allowed[source]:
        return source, requested_presentation
    return source, defaults[source]


def get_language_section_title(language):
    if language == "spanish":
        return "### Sintesis en Espanol"
    if language == "french":
        return "### Synthese en Francais"
    if language == "german":
        return "### Zusammenfassung auf Deutsch"
    if language == "dutch":
        return "### Synthese in het Nederlands"
    if language == "portuguese":
        return "### Sintese em Portugues"
    if language == "ukrainian":
        return "### Synthesis in Ukrainian"
    if language == "russian":
        return "### Synthesis in Russian"
    return "### Synthesis in English"


def get_language_fallback_text(language):
    if language == "spanish":
        return (
            "No fue posible generar automaticamente la version en espanol. "
            "Consulte la seccion en ingles."
        )
    if language == "french":
        return (
            "La version francaise n'a pas pu etre generee automatiquement. "
            "Veuillez consulter la section en anglais."
        )
    if language == "german":
        return (
            "Die deutsche Version konnte nicht automatisch erstellt werden. "
            "Bitte lesen Sie den englischen Abschnitt."
        )
    if language == "dutch":
        return (
            "De Nederlandse versie kon niet automatisch worden gegenereerd. "
            "Bekijk de Engelse sectie."
        )
    if language == "portuguese":
        return (
            "Nao foi possivel gerar automaticamente a versao em portugues. "
            "Consulte a secao em ingles."
        )
    if language == "ukrainian":
        return (
            "Could not automatically generate the Ukrainian version. "
            "Please review the English section."
        )
    if language == "russian":
        return (
            "Could not automatically generate the Russian version. "
            "Please review the English section."
        )
    return "Automatic translation could not be generated. Please review the English section."


def translate_from_english_for_output(english_text, target_language):
    if target_language == "english":
        return english_text

    target_code_map = {
        "spanish": "es",
        "french": "fr",
        "german": "de",
        "dutch": "nl",
        "portuguese": "pt",
        "ukrainian": "uk",
        "russian": "ru",
    }
    target_code = target_code_map.get(target_language, "en")
    translated_text = ""
    translate_func = globals().get("translate_text_google")
    if translate_func and callable(translate_func):
        try:
            translated_text = translate_func(
                english_text, target_language=target_code, source_language="en"
            )
        except Exception as translate_error:
            print(f"Error translating final response to {target_code}: {translate_error}")

    if not translated_text:
        translated_text = get_language_fallback_text(target_language)
    return translated_text


def build_multilingual_output(english_text, source_language, presentation_language="default"):
    """
    Return source-language synthesis first, then selected presentation-language synthesis.
    """
    english_text = str(english_text or "").strip()
    source, presentation = resolve_presentation_language(source_language, presentation_language)
    source_text = translate_from_english_for_output(english_text, source)
    if presentation == source:
        return (
            f"{get_language_section_title(source)}\n"
            f"{source_text}"
        )
    presentation_text = translate_from_english_for_output(english_text, presentation)

    return (
        f"{get_language_section_title(source)}\n"
        f"{source_text}\n\n"
        f"{get_language_section_title(presentation)}\n"
        f"{presentation_text}"
    )


def format_evidence_coverage_block(source_language, factuality, collected_count, relevant_count, used_count, source_names):
    source_label = str(source_language or "english").strip().lower()
    factuality_label = str(factuality or "high_or_very_high").strip().lower()
    sources_display = ", ".join(sorted({str(s) for s in source_names if s})) if source_names else "none"
    return (
        "Evidence Coverage:\n"
        f"- source language: {source_label}\n"
        f"- factuality filter: {factuality_label}\n"
        f"- collected articles: {int(collected_count or 0)}\n"
        f"- relevant articles: {int(relevant_count or 0)}\n"
        f"- articles used in synthesis: {int(used_count or 0)}\n"
        f"- sources used: {sources_display}"
    )


def append_coverage_before_disclaimer(text, coverage_block):
    if not coverage_block:
        return text
    marker = "\n\n**Disclaimer:**"
    if marker in text:
        return text.replace(marker, f"\n\n{coverage_block}{marker}", 1)
    return f"{text}\n\n{coverage_block}"


def strip_inline_references_block(text):
    """
    Remove inline reference sections from LLM answer text because references are
    rendered separately from `citations_obj` in the frontend.
    """
    value = str(text or "").strip()
    if not value:
        return value
    patterns = [
        r"(?is)\n{0,2}(?:\*\*)?references(?:\*\*)?\s*:\s*.*$",
        r"(?is)\n{0,2}reference\s*:\s*.*$",
    ]
    cleaned = value
    for pattern in patterns:
        cleaned = re.sub(pattern, "", cleaned).strip()
    return cleaned


def extract_top_headline_words(articles, max_words=5):
    """
    Compute most frequent non-stopword words from article headlines/titles.
    """
    stopwords = {
        "the", "and", "for", "with", "that", "this", "from", "into", "about", "after", "before",
        "between", "against", "under", "over", "through", "while", "where", "when", "what", "which",
        "your", "their", "they", "them", "his", "her", "its", "our", "you", "are", "was", "were",
        "been", "have", "has", "had", "will", "would", "could", "should", "can", "may", "might",
        "than", "then", "there", "here", "also", "just", "more", "most", "much", "many", "some",
        "news", "latest", "update", "updates", "says", "said",
        "los", "las", "del", "por", "para", "con", "sin", "sobre", "como", "cuando", "donde",
        "que", "una", "uno", "unos", "unas", "ese", "esa", "estos", "estas", "esta", "este",
        "hay", "fue", "son", "sus", "mas", "muy", "pero", "tras", "ante",
        "les", "des", "une", "dans", "avec", "sans", "pour", "sur", "par", "mais", "plus",
        "sont", "etre", "cette", "cet", "ces", "ainsi", "apres", "avant", "entre",
        "leurs", "leur", "nous", "vous", "ils", "elles", "france", "francais",
        "der", "die", "das", "und", "mit", "von", "den", "dem", "des", "ein", "eine",
        "einer", "eines", "einem", "im", "in", "am", "auf", "zu", "zur", "zum", "nach",
        "uber", "durch", "fur", "ist", "sind", "war", "waren", "auch", "mehr", "heute",
        "het", "een", "van", "voor", "met", "dat", "die", "deze", "dit", "zijn", "was",
        "waren", "ook", "maar", "naar", "bij", "uit", "nog",
        "elpais", "elmundo", "vanguardia", "clarin", "infobae", "nacion", "espanol", "eldiario",
        "reforma", "sdpnoticias", "universal", "latercera", "biobiochile", "cnnchile", "diariomx",
        "figaro", "parisien", "lemonde", "liberation", "france24", "franceinfo", "lalibre",
        "radiocanada", "lequipe",
        "abcnews", "apnews", "reuters", "rutlandherald", "ctvnews", "washingtonpost", "thespec",
        "independent", "wbal", "straitstimes", "thestar", "express", "mirror", "indiatoday",
        "timesofindia", "sportsnet", "kulr", "economictimes", "brisbanetimes", "enca",
        "globo", "folha", "cnnbrasil", "kyivpost", "babel", "liga", "rbc", "tsn", "meduza", "mediazona",
        "портал", "новини", "новость", "новости", "сегодня", "украина", "россия",
        "україна", "сьогодні",
        "tagesschau", "zeit", "spiegel", "welt", "handelsblatt", "focus", "bild", "sport",
        "nos", "nrc", "telegraaf", "infowars", "zerohedge", "compact",
    }

    def normalize_word(word):
        text = unicodedata.normalize("NFKD", str(word or "")).casefold()
        text = "".join(ch for ch in text if ch.isalpha() and not unicodedata.combining(ch))
        return text

    counter = Counter()
    for article in articles or []:
        # Prefer source-language headline when available.
        title = str((article or {}).get("title_original") or (article or {}).get("title") or "")
        if not title:
            continue
        words = re.findall(r"[^\W\d_]+", title, flags=re.UNICODE)
        for word in words:
            normalized = normalize_word(word)
            if not normalized or len(normalized) < 3:
                continue
            if normalized in stopwords:
                continue
            counter[normalized] += 1

    return [word for word, _count in counter.most_common(max_words)]

def refine_prompts(query_list):
    """
    Refines and cleans a list of queries based on user needs.
    
    Parameters:
    - query_list (list): List of queries to refine
    
    Returns:
    - refined_prompt_list (list): List of refined queries
    """
    try:
        # Check if clean_query.py exists and has clean_query function
        import clean_query
        if hasattr(clean_query, 'clean_query'):
            refined_queries = []
            for query in query_list:
                try:
                    refined_query = clean_query.clean_query(query)
                    refined_queries.append(refined_query)
                except Exception as e:
                    print(f"Error refining query '{query}': {str(e)}")
                    refined_queries.append(query)  # Use original query if refinement fails
            return refined_queries
        else:
            print("clean_query function not found in clean_query.py")
            return query_list
    except ImportError:
        print("clean_query.py not found, returning original queries")
        return query_list
    except Exception as e:
        print(f"Error in refine_prompts: {str(e)}")
        return query_list

@app.get("/")
async def root():
    logging.info("Root route accessed")
    return "Hello! Go to /docs!'"

@app.get("/health")
def health_check():
    """Health check endpoint that reports application status, missing modules, and all warnings."""
    # Update warnings
    check_missing_api_keys()
    for module_name, info in missing_modules.items():
        all_warnings[f"module_{module_name}"] = {
            "type": "missing_module",
            "description": info.get('description', module_name),
            "message": info.get('error', 'Module not found'),
            "solution": f"pip install {info.get('module_name', module_name)}"
        }
    
    status = "healthy" if not all_warnings else "degraded"
    return {
        "status": status,
        "missing_modules": missing_modules,
        "warnings": all_warnings,
        "message": "Application is running" if not all_warnings else f"Application is running but {len(all_warnings)} warning(s) detected"
    }

@app.get("/check_missing_modules")
async def check_missing_modules():
    """Endpoint to check for missing modules, API keys, and all warnings."""
    # Update warnings with current state
    check_missing_api_keys()
    
    # Update all_warnings with missing modules
    for module_name, info in missing_modules.items():
        all_warnings[f"module_{module_name}"] = {
            "type": "missing_module",
            "description": info.get('description', module_name),
            "message": info.get('error', 'Module not found'),
            "solution": f"pip install {info.get('module_name', module_name)}"
        }
    
    if not all_warnings:
        return {
            "status": "success",
            "message": "All required modules and API keys are available",
            "missing_modules": {},
            "warnings": {}
        }
    
    result = {
        "status": "warning",
        "message": f"{len(all_warnings)} warning(s) detected",
        "missing_modules": missing_modules,
        "warnings": all_warnings,
        "installation_commands": []
    }
    
    # Generate installation commands for modules
    for module_name, info in missing_modules.items():
        install_cmd = f"pip install {info['module_name']}"
        result["installation_commands"].append({
            "module": module_name,
            "command": install_cmd,
            "description": info.get("description", ""),
            "error": info.get("error", ""),
            "type": "missing_module"
        })
    
    # Add API key warnings
    for warning_key, warning_info in all_warnings.items():
        if warning_info.get("type") == "missing_api_key":
            result["installation_commands"].append({
                "module": warning_key,
                "command": warning_info.get("solution", ""),
                "description": warning_info.get("description", ""),
                "error": warning_info.get("message", ""),
                "type": "missing_api_key"
            })
    
    return result

@app.get("/fetch_clean_query")
async def fetch_clean_query():
    """Fetch the content of clean_query.py file"""
    try:
        import os
        clean_query_path = os.path.join(os.path.dirname(__file__), "clean_query.py")
        
        if os.path.exists(clean_query_path):
            with open(clean_query_path, 'r', encoding='utf-8') as f:
                content = f.read()
            return Response(content=content, media_type="text/plain")
        else:
            return Response(status_code=404, content="File not found")
    except Exception as e:
        return Response(status_code=500, content=f"Error reading file: {str(e)}")

@app.post("/save_clean_query")
async def save_clean_query(content: str = Form(...)):
    """Save content to clean_query.py file"""
    try:
        import os
        clean_query_path = os.path.join(os.path.dirname(__file__), "clean_query.py")
        
        with open(clean_query_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return {"status": "success", "message": "clean_query.py updated successfully"}
    except Exception as e:
        return {"status": "error", "message": f"Error saving file: {str(e)}"}




@app.get("/check_valid/{question:str}")
async def check_valid(question:str):
   question_validity = determine_question_validity(question)
   if question_validity == 'False - Meal Plan/Recipe':
    final_output = ("I'm sorry, I cannot help you with this question. For any questions or advice around meal planning or recipes, please speak to a registered dietitian or registered dietitian nutritionist.\n"
                    "To find a local expert near you, use this website: https://www.eatright.org/find-a-nutrition-expert.")
    print(final_output)
   elif question_validity == 'False - Animal':
    final_output = ("I'm sorry, I cannot help you with this question. For any questions regarding an animal, please speak to a veterinarian.\n"
                   "To find a local expert near you, use this website: https://vetlocator.com/.")
   else:
    final_output = "good"
   return {"response" : final_output}

@app.get("/sse")
async def sse(session_id: str = Query(default=None)):
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id is required")
    return EventSourceResponse(event_generator(session_id), ping=10)

@app.get("/session_result")
async def session_result(session_id: str = Query(default=None)):
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id is required")

    if session_id in session_final_payloads:
        return {
            "status": session_status.get(session_id, "completed"),
            "result": session_final_payloads[session_id],
            "last_update_ts": session_last_update_ts.get(session_id),
        }

    status = session_status.get(session_id)
    if status in {"running", "failed"}:
        return {
            "status": status,
            "result": session_final_payloads.get(session_id),
            "last_update_ts": session_last_update_ts.get(session_id),
        }

    return {
        "status": "expired",
        "result": {
            "end_output": "Session expired after a server restart. Please submit your query again.",
            "citations_obj": [],
        },
        "last_update_ts": session_last_update_ts.get(session_id),
    }

async def event_generator(session_id: str):
    # If result is already finalized, replay it immediately and close.
    cached_final = session_final_payloads.get(session_id)
    if cached_final is not None:
        yield {"event": "message", "data": json.dumps({"update": cached_final})}
        return

    # If no session is known, return a terminal payload instead of hanging.
    if session_id not in session_status and session_id not in update_queues:
        stale_payload = {
            "end_output": "Session expired or disconnected. Please submit your query again.",
            "citations_obj": [],
        }
        yield {"event": "message", "data": json.dumps({"update": stale_payload})}
        return

    old_queue = update_queues.get(session_id)
    queue = asyncio.Queue()
    if old_queue is not None:
        while not old_queue.empty():
            try:
                queue.put_nowait(old_queue.get_nowait())
            except asyncio.QueueEmpty:
                break
    update_queues[session_id] = queue
    try:
        while True:
            try:
                data = await asyncio.wait_for(queue.get(), timeout=30)
            except asyncio.TimeoutError:
                status = session_status.get(session_id)
                if status == "running":
                    yield {"event": "message", "data": json.dumps({"update": "Still processing..."})}
                    continue

                cached_final = session_final_payloads.get(session_id)
                if cached_final is not None:
                    yield {"event": "message", "data": json.dumps({"update": cached_final})}
                    break

                stale_payload = {
                    "end_output": "Session interrupted before completion. Please submit your query again.",
                    "citations_obj": [],
                }
                yield {"event": "message", "data": json.dumps({"update": stale_payload})}
                break

            session_last_update_ts[session_id] = time.time()
            if is_final_payload(data):
                yield {"event": "message", "data": json.dumps({"update": data})}
                break
            else:
                yield {"event": "message", "data": json.dumps({"update": data})}
    finally:
        if update_queues.get(session_id) is queue:
            del update_queues[session_id]

# Define the request model
class DetailedCombinedQueryRequest(BaseModel):
    user_query: str
    search_pubmed: bool
    search_pmid: bool
    pmids: Optional[str] = []
    search_pdf: bool
    source_language: Optional[str] = "english"
    factuality: Optional[str] = "high_or_very_high"
    presentation_language: Optional[str] = "default"

class ArticleInput(BaseModel):
    article_content: str

@app.post("/process_detailed_combined_query")
async def process_detailed_combined_query(
    background_tasks: BackgroundTasks,
     user_query: str = Form(...),  # Use Form for form fields
    search_pubmed: bool = Form(...),
    search_pmid: bool = Form(...),
    pmids: Optional[str] = Form(None),  # Optional, sent as a string (which we'll parse)
    search_pdf: bool = Form(...),
    source_language: Optional[str] = Form("english"),
    factuality: Optional[str] = Form("high_or_very_high"),
    presentation_language: Optional[str] = Form("default"),
    files: List[UploadFile] = File(None)  # Handle files
):
    input_text = user_query
    search_db = search_pubmed
    search_id = search_pmid
    id_list = pmids
    search_doc = search_pdf
    source_lang = str(source_language or "english").strip().lower()
    factuality_value = str(factuality or "high_or_very_high").strip().lower()
    presentation_language_value = str(presentation_language or "default").strip().lower()
    input_files = files

    unique_id = str(uuid.uuid4())
    print(f"Session ID: {unique_id}")
    # Manually create the queue for this session ID
    update_queues.setdefault(unique_id, asyncio.Queue())
    session_status[unique_id] = "running"
    session_last_update_ts[unique_id] = time.time()
    session_final_payloads.pop(unique_id, None)

    # Parse the ID list string back into a list if provided
    parsed_ids = json.loads(id_list) if id_list else []

    # Process the uploaded files
    input_files = input_files if input_files else []
    file_metadata_list = []
    if search_doc and input_files:
        for file in input_files:
            file_content = await file.read()
            file_info = {
                "filename": file.filename,
                "content_type": file.content_type,
                "content": file_content
            }
            file_metadata_list.append(file_info)

    # Add the processing task to background tasks
    background_tasks.add_task(
        safe_process_detailed_combined_logic,
        input_text,
        search_db,
        search_id,
        parsed_ids,
        search_doc,
        source_lang,
        factuality_value,
        presentation_language_value,
        file_metadata_list,
        unique_id
    )

    return JSONResponse({"session_id": unique_id})

def safe_process_detailed_combined_logic(input_text, search_db, search_id, id_list, search_doc, source_language, factuality, presentation_language, file_metadata_list: List[dict], unique_id):
    """
    Safety wrapper so client always receives a final SSE payload even on internal errors.
    """
    try:
        return process_detailed_combined_logic(input_text, search_db, search_id, id_list, search_doc, source_language, factuality, presentation_language, file_metadata_list, unique_id)
    except Exception as e:
        logging.exception(f"Unhandled error in process_detailed_combined_logic for session {unique_id}: {e}")
        dispatch_update(unique_id, f"ERROR: Internal pipeline failure: {str(e)}")
        fallback_result = {
            "end_output": "We ran into an internal error while generating the answer. Please try again.",
            "citations_obj": ["Not Found"],
            "headline_top_words": [],
        }
        session_status[unique_id] = "failed"
        session_final_payloads[unique_id] = fallback_result
        session_last_update_ts[unique_id] = time.time()
        dispatch_update(unique_id, fallback_result)
        return fallback_result

def process_detailed_combined_logic(input_text, search_db, search_id, id_list, search_doc, source_language, factuality, presentation_language, file_metadata_list: List[dict], unique_id):
    dispatch_update(unique_id, "Creating a procedure...")
    id_set = set()
    start_time = time.time()  # Start runtime tracking
    used_broad_source_fallback = False
    used_low_relevance_fallback = False
    # Step 1: Collect Database Articles
    start_api = time.time()
    db_articles = []
    id_articles = []
    no_source_match_error = None
    if search_db:
        print("Searching Article Database...")
        dispatch_update(unique_id, "Generating Search Queries...")
        _, _, query_list = query_generation(input_text)
        print("Generated Article Database queries:", query_list)
        # Refine queries using the refine_prompts function (only if enabled)
        # Check if query cleaning is enabled in the frontend configuration
        try:
            frontend_config = read_frontend_env_config()
            query_cleaning_enabled = frontend_config.get('USER_FLOW', {}).get('query_cleaning', {}).get('visible', False)
            print("Query cleaning enabled:", query_cleaning_enabled)
            if query_cleaning_enabled:
                clean_query_path = os.path.join(os.path.dirname(__file__), 'clean_query.py')
                if os.path.exists(clean_query_path):
                    try:
                        import clean_query
                        query_list = clean_query.clean_query(query_list)
                        print("Refined queries:", query_list)
                    except Exception as import_error:
                        print(f"Error importing or using clean_query module: {import_error}, using original queries")
                else:
                    print("clean_query.py file not found, using original queries")
            else:
                print("Query refinement is disabled, using original queries")
        except Exception as e:
            print(f"Error reading frontend config: {e}, using original queries")
        
        query_candidates = []
        if input_text:
            query_candidates.append(str(input_text).strip())
        if isinstance(query_list, list):
            query_candidates.extend([str(q).strip() for q in query_list if str(q).strip()])

        deduped_queries = []
        seen_queries = set()
        for query in query_candidates:
            qnorm = query.lower()
            if qnorm in seen_queries:
                continue
            seen_queries.add(qnorm)
            deduped_queries.append(query)

        query_count = len(deduped_queries)
        dispatch_update(
            unique_id,
            f"{query_count} search queries generated. Collecting up to 30 articles from Article Database..."
        )
        try:
            collect_articles_func = globals().get('collect_articles')
            if collect_articles_func and callable(collect_articles_func):
                db_articles = collect_articles_func(
                    deduped_queries,
                    article_counter=30,
                    source_language=source_language,
                    factuality=factuality,
                )
            else:
                raise NameError("collect_articles function is not available")
        except (NameError, AttributeError) as e:
            error_msg = f"Error: collect_articles function is not available. Missing module: {missing_modules.get('user_search_apis', {}).get('module_name', 'unknown')}"
            logging.error(error_msg)
            dispatch_update(unique_id, f"ERROR: {error_msg}. Please check /check_missing_modules for details.")
            db_articles = []
        except Exception as e:
            if e.__class__.__name__ == "NoSourceMatchError":
                no_source_match_error = str(e)
                dispatch_update(unique_id, no_source_match_error)
                db_articles = []
            else:
                error_msg = f"Error collecting articles: {str(e)}"
                logging.error(error_msg)
                dispatch_update(unique_id, f"ERROR: {error_msg}")
                db_articles = []

        if not db_articles and not no_source_match_error:
            language_for_fallback = normalize_language_choice(source_language)
            fallback_queries_map = {
                "english": ["latest news", "breaking news", "top stories"],
                "spanish": ["ultimas noticias", "noticias de ultima hora", "titulares"],
                "french": ["dernieres nouvelles", "actualites", "a la une"],
                "german": ["aktuelle nachrichten", "schlagzeilen", "top meldungen"],
                "dutch": ["laatste nieuws", "nieuws vandaag", "koppen"],
                "portuguese": ["ultimas noticias", "noticias de hoje", "manchetes"],
                "ukrainian": ["останні новини", "головні новини"],
                "russian": ["последние новости", "главные новости"],
            }
            fallback_query_candidates = []
            if input_text:
                fallback_query_candidates.append(str(input_text).strip())
            fallback_query_candidates.extend(fallback_queries_map.get(language_for_fallback, fallback_queries_map["english"]))
            fallback_queries = []
            seen_fallback = set()
            for fallback_query in fallback_query_candidates:
                q = str(fallback_query or "").strip()
                if not q:
                    continue
                key = q.lower()
                if key in seen_fallback:
                    continue
                seen_fallback.add(key)
                fallback_queries.append(q)
            if fallback_queries:
                dispatch_update(
                    unique_id,
                    "No direct article match found for this query. Trying broader source-level retrieval..."
                )
                try:
                    collect_articles_func = globals().get('collect_articles')
                    if collect_articles_func and callable(collect_articles_func):
                        db_articles = collect_articles_func(
                            fallback_queries,
                            article_counter=30,
                            source_language=source_language,
                            factuality=factuality,
                        )
                        if db_articles:
                            used_broad_source_fallback = True
                            dispatch_update(
                                unique_id,
                                f"Collected {len(db_articles)} articles from broader source retrieval..."
                            )
                    else:
                        raise NameError("collect_articles function is not available")
                except Exception as broad_fallback_error:
                    if broad_fallback_error.__class__.__name__ == "NoSourceMatchError":
                        no_source_match_error = str(broad_fallback_error)
                        dispatch_update(unique_id, no_source_match_error)
                    else:
                        print(f"Broader source-level retrieval failed: {broad_fallback_error}")

        if search_id and id_list and db_articles:
            try:
                db_articles = [item for item in db_articles if item.get('MedlineCitation', {}).get('PMID') not in id_list]
            except (KeyError, AttributeError):
                # If structure is different, skip filtering
                pass
        print(f"Collected {len(db_articles)} articles from Database.")
        dispatch_update(unique_id, f"Collected {len(db_articles)} articles...")

    end_api = time.time()

    # Step 2: Fetch Additional Articles via IDs
    if search_id and id_list:
        dispatch_update(unique_id, "Fetching articles by user passed IDs...")
        try:
            fetch_articles_func = globals().get('fetch_articles_by_ids')
            if fetch_articles_func and callable(fetch_articles_func):
                id_articles = fetch_articles_func(list(id_list))
            else:
                raise NameError("fetch_articles_by_ids function is not available")
        except (NameError, AttributeError) as e:
            error_msg = f"Error: fetch_articles_by_ids function is not available. Missing module: {missing_modules.get('user_list_search', {}).get('module_name', 'unknown')}"
            logging.error(error_msg)
            dispatch_update(unique_id, f"ERROR: {error_msg}. Please check /check_missing_modules for details.")
            id_articles = []
        except Exception as e:
            error_msg = f"Error fetching articles by IDs: {str(e)}"
            logging.error(error_msg)
            dispatch_update(unique_id, f"ERROR: {error_msg}")
            id_articles = []
        else:
            id_set.update(id_list)
            dispatch_update(unique_id, f"Fetched {len(id_articles)} articles by user passed IDs...")



    #Step 2.5: Process Database Articles
    if db_articles:
        # Process in a worker thread and emit periodic progress updates.
        processing_task = executor.submit(concurrent_organize_database_articles, db_articles, input_text)

        progress_messages = [
            "Looking at each article in detail to assess relevance...",
            "Analyzing article content and extracting key insights...",
            "Categorizing articles and seeing the details..."
        ]

        for message in progress_messages:
            if processing_task.done():
                break
            dispatch_update(unique_id, message)
            time.sleep(20)

        try:
            db_articles = processing_task.result(timeout=420)
        except Exception as e:
            logging.error(f"Error processing database articles: {e}")
            dispatch_update(unique_id, "Error while processing articles in depth. Continuing with available results...")
            db_articles = []
        dispatch_update(unique_id, "Looking into the articles in depth...")
        print("Database Articles Processed:", db_articles)


    # Step 3: Process Documents (if enabled)¸
    doc_articles = []
    if search_doc:
        doc_articles = process_pdf_articles_parallel(file_metadata_list, unique_id)
        print("Document Articles Processed:", doc_articles)

    # Step 3.5: Process Reference Articles
    db_articles = process_articles_by_url(db_articles)
    

    normalized_source_language = str(source_language or "").strip().lower()

    # Step 4: Relevance Classification
    start_relevance_time = time.time()
    print("Classifying relevance of articles...")
    relevance_query = input_text
    if normalized_source_language in {
        "spanish", "es", "espanol",
        "french", "fr", "francais",
        "german", "de", "deutsch",
        "dutch", "nl", "nederlands",
        "portuguese", "pt", "portugues",
        "ukrainian", "uk", "ua",
        "russian", "ru", "russkiy",
    }:
        translate_func = globals().get("translate_text_google")
        if translate_func and callable(translate_func):
            try:
                translated_query = translate_func(
                    input_text, target_language="en", source_language="auto"
                )
                if translated_query:
                    relevance_query = translated_query
            except Exception as translate_error:
                print(f"Error translating non-English query for relevance classification: {translate_error}")
    try:
        relevant_items, irrelevant_items = concurrent_relevance_classification(db_articles, relevance_query)
    except Exception as e:
        logging.error(f"Error classifying relevance: {e}")
        dispatch_update(unique_id, "Error during relevance classification. Using unfiltered articles...")
        relevant_items = db_articles if isinstance(db_articles, list) else []
        irrelevant_items = []
    end_relevance_time = time.time()
    print(f"Classified {len(relevant_items)} relevant, {len(irrelevant_items)} irrelevant articles.")
    relevant_items.extend(id_articles)

    if len(relevant_items)>0:
        dispatch_update(unique_id, f"Classified {len(relevant_items)} relevant articles.")
    else:
        dispatch_update(unique_id, f"Classified relevant articles. ")

    if not relevant_items and db_articles:
        fallback_count = min(len(db_articles), 5)
        used_low_relevance_fallback = True
        dispatch_update(
            unique_id,
            "No strong relevance match found. Using top retrieved source articles for synthesis..."
        )
        ranked_candidates = []
        try:
            article_texts = [json.dumps(article, ensure_ascii=False) for article in db_articles]
            vectorizer = TfidfVectorizer()
            matrix = vectorizer.fit_transform(article_texts + [relevance_query])
            similarity_scores = cosine_similarity(matrix[:-1], matrix[-1]).flatten()
            ranked_indices = similarity_scores.argsort()[::-1]
            ranked_candidates = [
                db_articles[idx]
                for idx in ranked_indices
                if similarity_scores[idx] > 0
            ]
        except Exception as ranking_error:
            print(f"Fallback ranking error for Spanish articles: {ranking_error}")
        if not ranked_candidates:
            ranked_candidates = db_articles
        relevant_items = ranked_candidates[:fallback_count]


    if search_doc and doc_articles:
        relevant_items.extend(doc_articles)

    # Step 6: Generate Final Response
    all_relevant_items = relevant_items
    if not all_relevant_items:
        english_no_articles_message = (
            "No relevant articles were available for the selected source language and factuality filters. "
            "Please try another factuality option or broaden your query."
        )
        if no_source_match_error:
            english_no_articles_message = no_source_match_error

        result_object = {
            "end_output": build_multilingual_output(english_no_articles_message, source_language, presentation_language),
            "citations_obj": [],
            "headline_top_words": [],
        }
        dispatch_update(unique_id, result_object)
        session_status[unique_id] = "completed"
        session_final_payloads[unique_id] = result_object
        session_last_update_ts[unique_id] = time.time()
        return result_object

    # Write all relevant items to a file for debugging/inspection
    print(f"Synthesizing final response for {len(all_relevant_items)} articles...")
    dispatch_update(unique_id, f"Synthesizing final response...")
    all_relevant_items = trim_relevant_articles_by_token_limit(all_relevant_items, input_text)
    headline_top_words = extract_top_headline_words(all_relevant_items, max_words=5)
    try:
        english_final_result = generate_final_response(all_relevant_items, input_text)
        english_final_result = sanitize_news_disclaimer(english_final_result)
        display_english_result = strip_inline_references_block(english_final_result)
        if used_low_relevance_fallback:
            fallback_intro = (
                "Note: We found limited highly relevant matches for this exact query in the selected source language/tier. "
                "The summary below uses the closest available articles from those sources."
            )
            display_english_result = f"{fallback_intro}\n\n{display_english_result}"
        elif used_broad_source_fallback:
            broad_intro = (
                "Note: We broadened retrieval across the selected source language/tier due to limited direct matches for this query."
            )
            display_english_result = f"{broad_intro}\n\n{display_english_result}"
        final_result = build_multilingual_output(display_english_result, source_language, presentation_language)

        dispatch_update(unique_id, "Generated final response...")
        print("Passing all relevant items to collect_referenced_articles...")
        citation_generation = print_referenced_articles(english_final_result, all_relevant_items)
        print("Citation Generation:", citation_generation)
    except Exception as e:
        logging.error(f"Error generating final synthesis/citations: {e}")
        final_result = "We ran into an issue while generating the full answer. Please retry your query."
        citation_generation = ["Not Found"]
    # Step 9: Validate Citations Output
    try:
        result_object = {
            "end_output": final_result,
            "citations_obj": replace_invalid_values(citation_generation),
            "headline_top_words": headline_top_words,
        }
    except Exception as e:
        print(f"Error in result_object creation: {str(e)}")
        result_object = {
            "end_output": final_result,
            "citations_obj": ["Not Found"],
            "headline_top_words": headline_top_words,
        }

    dispatch_update(unique_id, result_object)
    session_status[unique_id] = "completed"
    session_final_payloads[unique_id] = result_object
    session_last_update_ts[unique_id] = time.time()

    # Append result to historical_answer.json if chat history is enabled in frontend config
    try:
        chat_history_enabled = False
        try:
            frontend_config = read_frontend_env_config()
            chat_history_enabled = frontend_config.get('USER_FLOW', {}).get('chat_history', {}).get('visible', False)
        except Exception as e:
            print(f"Error reading frontend config for chat_history: {e}")

        if chat_history_enabled:
            history_path = "historical_answer.json"
            history_data = []
            if os.path.exists(history_path) and os.path.getsize(history_path) > 0:
                with open(history_path, 'r', encoding='utf-8') as f:
                    try:
                        history_data = json.load(f)
                        if not isinstance(history_data, list):
                            history_data = [history_data]
                    except Exception:
                        history_data = []

            entry = {
                "timestamp": time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                "session_id": unique_id,
                "input_text": input_text,
                "result": result_object
            }
            history_data.append(entry)
            with open(history_path, 'w', encoding='utf-8') as f:
                json.dump(history_data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Warning: Could not append to historical_answer.json: {e}")

    return result_object


def process_pdf_articles_parallel(files_info, session_id, max_threads=5):
    """
    Process multiple PDF articles in parallel with dynamic thread allocation.

    Args:
        files_info (List[dict]): List of files with metadata and content.
        session_id (str): Session ID for updates.
        max_threads (int): Maximum number of threads to use (default is 5).

    Returns:
        List[dict]: List of all formatted articles extracted from PDFs.
    """
    # Update the session to indicate the start of parallel processing
    dispatch_update(session_id, "Processing PDF articles...")

    pdf_articles = []

    # Determine the number of threads to use
    num_threads = min(len(files_info), max_threads)

    with ThreadPoolExecutor(max_workers=max(num_threads,1)) as executor:
        # Submit all PDF processing tasks to the executor
        futures = {
            executor.submit(process_pdf_article, file_info, idx + 1): file_info['filename']
            for idx, file_info in enumerate(files_info)
        }

        # As each task completes, collect the result
        for future in as_completed(futures):
            filename = futures[future]
            try:
                result = future.result()
                if result:
                    pdf_articles.append(result)
                    print(f"Successfully processed {filename}.")
                else:
                    print(f"No data returned for {filename}.")
            except Exception as e:
                print(f"Error processing file {filename}: {str(e)}")

    # Update the session to indicate completion of parallel processing
    dispatch_update(session_id, f"Processed {len(pdf_articles)+1} PDF article(s)...")
    print("PDF Articles:", pdf_articles)
    return pdf_articles

@app.get("/fetch_frontend_config")
async def fetch_frontend_config():
    try:
        config = read_frontend_env_config()
        return config

    except Exception as e:
        logging.error(f"Error fetching frontend config: {str(e)}")
        raise HTTPException(status_code=500, detail="Could not fetch frontend configuration")

@app.post("/update_frontend_config")
async def update_frontend_config(
    config: str = Form(...),
    logo_file: UploadFile = File(None)
):
    try:
        # Parse the config JSON string
        config_dict = json.loads(config)
        frontend_env_path = get_frontend_env_path()
        frontend_dir = os.path.dirname(frontend_env_path)
        frontend_assets_dir = os.path.join(frontend_dir, "assets")
        
        # Handle logo file if provided
        if logo_file:
            # Create assets directory if it doesn't exist
            os.makedirs(frontend_assets_dir, exist_ok=True)
            
            # Save the uploaded file
            file_location = os.path.join(
                frontend_assets_dir,
                f"customnerd_logo{os.path.splitext(logo_file.filename)[1]}",
            )
            with open(file_location, "wb+") as file_object:
                file_object.write(await logo_file.read())
            
            # Update the logo path in the config
            config_dict['FRONTEND_FLOW']['SITE_LOGO'] = f"assets/customnerd_logo{os.path.splitext(logo_file.filename)[1]}"
        elif 'FRONTEND_FLOW' in config_dict and 'SITE_LOGO' not in config_dict['FRONTEND_FLOW']:
            # If no logo is provided and no existing logo path, set default
            # Check if customnerd_logo.png exists, otherwise use fallback
            if os.path.exists(os.path.join(frontend_assets_dir, "customnerd_logo.png")):
                config_dict['FRONTEND_FLOW']['SITE_LOGO'] = "assets/customnerd_logo.png"
            else:
                config_dict['FRONTEND_FLOW']['SITE_LOGO'] = "assets/custom_nerd_default_logo.png"

        # Format the new config as a JavaScript object
        config_str = json.dumps(config_dict, indent=4, ensure_ascii=False)
        new_content = f"window.env = {config_str};"

        # Write the updated content back to the file
        with open(frontend_env_path, 'w', encoding='utf-8') as file:
            file.write(new_content)

        print(f"Configuration updated successfully: {config_dict}")
        return {"status": "success", "message": "Configuration updated successfully"}

    except Exception as e:
        logging.error(f"Error updating config: {str(e)}")
        print(f"Error updating config: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Could not update configuration: {str(e)}")

@app.get("/fetch_env_config")
async def fetch_env_config():
    try:
        # Read the variables.env file
        with open('variables.env', 'r', encoding='utf-8') as file:
            content = file.readlines()

        # Parse the content into a dictionary
        config = {}
        optional_keys = []
        
        for line in content:
            line = line.strip()
            if line and not line.startswith('#'):
                # Handle malformed lines by finding the first '=' sign
                if '=' in line:
                    parts = line.split('=', 1)
                    if len(parts) == 2:
                        key = parts[0].strip()
                        value = parts[1].strip().strip('"')
                        config[key] = value
                        
                        # Mark all API keys except OPENAI_API_KEY as optional
                        if key != 'OPENAI_API_KEY':
                            optional_keys.append(key)

        # Add metadata about which keys are optional
        config['_optional_keys'] = optional_keys
        config['_required_keys'] = ['OPENAI_API_KEY']

        return config

    except Exception as e:
        logging.error(f"Error fetching env config: {str(e)}")
        raise HTTPException(status_code=500, detail="Could not fetch env configuration")


@app.post("/update_env_config")
async def update_env_config(config: dict):
    try:
        # Remove metadata keys from the input config
        config = {k: v for k, v in config.items() if not k.startswith('_')}
        
        # Trim all the keys of white space in the input config
        trimmed_config = {key.strip(): value for key, value in config.items()}
        
        # Write the updated content directly to the variables.env file
        with open('variables.env', 'w', encoding='utf-8') as file:
            for key, value in trimmed_config.items():
                file.write(f'{key}="{value}"\n')
        
        # Reload environment variables
        try:
            from dotenv import load_dotenv
            load_dotenv('variables.env', override=False)
            
            # Reinitialize both OpenAI and Gemini clients
            from helper_functions import reinitialize_openai_client
            reinitialize_openai_client()
            
            # Also reinitialize Gemini client if available
            try:
                from gemini_executions import reinitialize_gemini_client
                reinitialize_gemini_client()
            except ImportError:
                print("Gemini client not available for reinitialization")
            
            # Re-check for missing API keys after update
            check_missing_api_keys()
        except Exception as reload_error:
            print(f"Warning: Could not reload environment variables: {reload_error}")
        
        return {"status": "success", "message": "Environment configuration updated successfully"}

    except Exception as e:
        logging.error(f"Error updating environment config: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Could not update environment configuration: {str(e)}")


@app.post("/generate_code_endpoint")
async def generate_code_endpoint(input: ArticleInput, type: str = Query(...)):
    """
    API endpoint that takes article content and returns a summary using OpenAI's GPT-4 model.
    
    Parameters:
    - article_content (str): The content of the article to summarize
    - type (str): The type of code generation (list_search or id_search)
    
    Returns:
    - dict: Contains the generated summary or error message
    """
    try:
        article_content = input.article_content
        print(f"Generating code with content length: {len(article_content)} and type: {type}")
        # Generate the summary using the OpenAI client
        summary = generate_code_from_content(article_content, type)
        # Check if summary contains Python code blocks
        if "```python" in summary:
            # Find the first Python code block
            start_idx = summary.find("```python")
            # Find the last closing code block
            end_idx = summary.rfind("```")
            if start_idx != -1 and end_idx != -1:
                # Extract only the code between the markers
                summary = summary[start_idx + 9:end_idx].strip()
        if summary:
            return {"status": "success", "summary": summary}
        else:
            raise HTTPException(status_code=500, detail="Failed to generate summary")
            
    except Exception as e:
        logging.error(f"Error generating article summary: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Could not generate summary: {str(e)}")

class PromptInput(BaseModel):
    article_content: str
    prompt_type: str

@app.post("/generate_prompt_endpoint")
async def generate_prompt_endpoint(input: PromptInput):
    """
    API endpoint that takes article content and prompt type to generate a specialized prompt.
    
    Parameters:
    - article_content (str): The content of the article to generate a prompt from
    - prompt_type (str): The type of prompt to generate. Can be one of:
        - "final_response": For generating final response to user query
        - "relevant_sections": For identifying relevant sections in articles
        - "study_summary": For summarizing study-type articles
        - "review_summary": For summarizing review-type articles
        - "question_validity": For determining if a question is valid
        - "general_query": For generating general PubMed queries
        - "query_contention": For generating queries around points of contention
        - "relevance": For determining article relevance
        - "article_type": For determining if article is study or review
        - "abstract": For extracting structured abstract details
    
    Returns:
    - dict: Contains the generated prompt or error message
    """
    try:

        article_content = input.article_content
        prompt_type = input.prompt_type
        print(f"Generating prompt for {prompt_type} with content length: {len(article_content)}")
        # Map prompt types to their corresponding constants
        prompt_type_mapping = {
            "final_response": FINAL_RESPONSE_PROMPT,
            "relevant_sections": RELEVANT_SECTIONS_PROMPT,
            "study_summary": STUDY_SUMMARY_PROMPT,
            "review_summary": REVIEW_SUMMARY_PROMPT,
            "question_validity": DETERMINE_QUESTION_VALIDITY_PROMPT,
            "general_query": GENERAL_QUERY_PROMPT,
            "query_contention": QUERY_CONTENTION_PROMPT,
            "relevance": RELEVANCE_CLASSIFIER_PROMPT,
            "article_type": ARTICLE_TYPE_PROMPT,
            "abstract": ABSTRACT_EXTRACTION_PROMPT
        }
        
        # Validate prompt type
        if prompt_type not in prompt_type_mapping:
            valid_types = list(prompt_type_mapping.keys())
            raise HTTPException(
                status_code=400, 
                detail=f"Invalid prompt type. Must be one of: {', '.join(valid_types)}"
            )
        
        # Generate the prompt using the OpenAI client
        generated_prompt = generate_prompt_from_content(article_content, prompt_type)
        
        if generated_prompt:
            return {
                "status": "success", 
                "prompt": generated_prompt,
                "prompt_type": prompt_type,
                "base_prompt": prompt_type_mapping[prompt_type]
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to generate prompt")
            
    except Exception as e:
        logging.error(f"Error generating prompt: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Could not generate prompt: {str(e)}")

@app.get("/fetch_prompts_config")
async def fetch_prompts_config():
    try:
        # Import prompts from openai_prompts.py
        from openai_prompts import (
            DETERMINE_QUESTION_VALIDITY_PROMPT,
            GENERAL_QUERY_PROMPT,
            QUERY_CONTENTION_PROMPT,
            RELEVANCE_CLASSIFIER_PROMPT,
            ARTICLE_TYPE_PROMPT,
            ABSTRACT_EXTRACTION_PROMPT,
            REVIEW_SUMMARY_PROMPT,
            STUDY_SUMMARY_PROMPT,
            RELEVANT_SECTIONS_PROMPT,
            FINAL_RESPONSE_PROMPT,
            DISCLAIMER_TEXT,
            disclaimer,
            QUERY_CONTENTION_ENABLED
        )
        
        # Create a JSON object with all the prompts
        config = {
            "DETERMINE_QUESTION_VALIDITY_PROMPT": DETERMINE_QUESTION_VALIDITY_PROMPT,
            "GENERAL_QUERY_PROMPT": GENERAL_QUERY_PROMPT,
            "QUERY_CONTENTION_PROMPT": QUERY_CONTENTION_PROMPT,
            "RELEVANCE_CLASSIFIER_PROMPT": RELEVANCE_CLASSIFIER_PROMPT,
            "ARTICLE_TYPE_PROMPT": ARTICLE_TYPE_PROMPT,
            "ABSTRACT_EXTRACTION_PROMPT": ABSTRACT_EXTRACTION_PROMPT,
            "REVIEW_SUMMARY_PROMPT": REVIEW_SUMMARY_PROMPT,
            "STUDY_SUMMARY_PROMPT": STUDY_SUMMARY_PROMPT,
            "RELEVANT_SECTIONS_PROMPT": RELEVANT_SECTIONS_PROMPT,
            "FINAL_RESPONSE_PROMPT": FINAL_RESPONSE_PROMPT,
            "DISCLAIMER_TEXT": DISCLAIMER_TEXT,
            "disclaimer": disclaimer,
            "QUERY_CONTENTION_ENABLED": QUERY_CONTENTION_ENABLED
        }
        
        return config

    except Exception as e:
        logging.error(f"Error fetching prompts config: {str(e)}")
        raise HTTPException(status_code=500, detail="Could not fetch prompts configuration")

@app.get("/fetch_backend_config")
async def fetch_backend_config():
    try:
        # Read the content of user_list_search.py and user_search_apis.py
        with open("user_list_search.py", "r", encoding="utf-8") as file:
            id_specific_search_content = file.read()
            
        with open("user_search_apis.py", "r", encoding="utf-8") as file:
            normal_search_content = file.read()
        
        # Read the content of clean_query.py
        try:
            with open("clean_query.py", "r", encoding="utf-8") as file:
                query_cleaning_content = file.read()
        except FileNotFoundError:
            query_cleaning_content = ""
        
        # Create a JSON object with the backend configuration
        config = {
            "normal_search": normal_search_content,
            "id_specific_search": id_specific_search_content,
            "query_cleaning": query_cleaning_content
        }
        
        return config

    except Exception as e:
        logging.error(f"Error fetching backend config: {str(e)}")
        raise HTTPException(status_code=500, detail="Could not fetch backend configuration")

@app.post("/update_backend_config")
async def update_backend_config(config_data: dict):
    try:
        # Update user_search_apis.py (Normal Search)
        if "normal_search" in config_data:
            with open("user_search_apis.py", "w", encoding="utf-8") as file:
                file.write(config_data["normal_search"])
        
        # Update user_list_search.py (ID Specific Search)
        if "id_specific_search" in config_data:
            with open("user_list_search.py", "w", encoding="utf-8") as file:
                file.write(config_data["id_specific_search"])
        
        # Update clean_query.py (Query Cleaning)
        if "query_cleaning" in config_data:
            with open("clean_query.py", "w", encoding="utf-8") as file:
                file.write(config_data["query_cleaning"])
                
        print(f"Backend configuration updated successfully")
        return {"status": "success", "message": "Backend configuration updated successfully"}

    except Exception as e:
        logging.error(f"Error updating backend config: {str(e)}")
        print(f"Error updating backend config: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Could not update backend configuration: {str(e)}")

@app.post("/update_prompts_config")
async def update_prompts_config(config_data: dict):
    try:
        # Import the module to modify
        import openai_prompts
        
        # Update each prompt in the module
        for key, value in config_data.items():
            if hasattr(openai_prompts, key):
                setattr(openai_prompts, key, value)
        
        # Write the updated prompts back to the file
        with open("openai_prompts.py", "w") as f:
            for key, value in config_data.items():
                if isinstance(value, str):
                    # Format string values with proper escaping and triple quotes
                    f.write(f"{key} = '''{value}'''\n\n")
                elif isinstance(value, bool):
                    # Format boolean values
                    f.write(f"{key} = {value}\n\n")
        
        print(f"Prompts configuration updated successfully")
        return {"status": "success", "message": "Prompts configuration updated successfully"}

    except Exception as e:
        logging.error(f"Error updating prompts config: {str(e)}")
        print(f"Error updating prompts config: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Could not update prompts configuration: {str(e)}")
    

@app.get("/fetch_hard_backup_config")
async def fetch_hard_backup_config():
    try:
        # Get base directory (parent of customnerd-backend) for cross-platform path handling
        backend_dir = os.path.dirname(os.path.abspath(__file__))
        base_dir = os.path.dirname(backend_dir)
        hard_backup_dir = os.path.join(backend_dir, "hard_backup")
        
        # Create assets directory if it doesn't exist
        website_assets_dir = os.path.join(base_dir, "customnerd-website", "assets")
        os.makedirs(website_assets_dir, exist_ok=True)
            
        # Read the content from hard_backup files
        with open(os.path.join(hard_backup_dir, "user_list_search_backup.py"), "r", encoding="utf-8") as file:
            backup_id_specific_search_content = file.read()
        with open(os.path.join(hard_backup_dir, "user_search_apis_backup.py"), "r", encoding="utf-8") as file:
            backup_normal_search_content = file.read()
        with open(os.path.join(hard_backup_dir, "openai_prompts_backup.py"), "r", encoding="utf-8") as file:
            backup_prompts_content = file.read()
        with open(os.path.join(hard_backup_dir, "variables.env"), "r", encoding="utf-8") as file:
            backup_env_content = file.read()
        with open(os.path.join(hard_backup_dir, "user_env_backup.js"), "r", encoding="utf-8") as file:
            backup_user_env_content = file.read()
            
        # Write the backup content to the main files
        with open(os.path.join(backend_dir, "user_list_search.py"), "w", encoding="utf-8") as file:
            file.write(backup_id_specific_search_content)
        with open(os.path.join(backend_dir, "user_search_apis.py"), "w", encoding="utf-8") as file:
            file.write(backup_normal_search_content)
        with open(os.path.join(backend_dir, "openai_prompts.py"), "w", encoding="utf-8") as file:
            file.write(backup_prompts_content)
        with open(os.path.join(backend_dir, "variables.env"), "w", encoding="utf-8") as file:
            file.write(backup_env_content)
        with open(os.path.join(base_dir, "customnerd-website", "user_env.js"), "w", encoding="utf-8") as file:
            file.write(backup_user_env_content)
            
        # Copy the logo file from hard_backup to assets directory
        try:
            logo_src = os.path.join(hard_backup_dir, "customnerd_logo.png")
            logo_dst = os.path.join(website_assets_dir, "customnerd_logo.png")
            if os.path.exists(logo_src):
                shutil.copy2(logo_src, logo_dst)
        except Exception as e:
            logging.warning(f"Could not copy logo file: {str(e)}")
        
        # Copy historical_answer.json from hard_backup to backend directory
        try:
            history_src = os.path.join(hard_backup_dir, "historical_answer.json")
            history_dst = os.path.join(backend_dir, "historical_answer.json")
            if os.path.exists(history_src):
                shutil.copy2(history_src, history_dst)
                logging.info("Copied historical_answer.json from hard backup")
            else:
                # If backup doesn't exist, create empty history
                with open(history_dst, 'w', encoding='utf-8') as hf:
                    json.dump([], hf, ensure_ascii=False, indent=2)
                logging.info("Created empty historical_answer.json (backup not found)")
        except Exception as e:
            logging.warning(f"Could not copy historical_answer.json: {str(e)}")
            # Best effort - create empty history if copy fails
            try:
                history_dst = os.path.join(backend_dir, "historical_answer.json")
                with open(history_dst, 'w', encoding='utf-8') as hf:
                    json.dump([], hf, ensure_ascii=False, indent=2)
            except Exception:
                pass
            
        return {
            "status": "success",
            "message": "Configuration restored from hard backup successfully"
        }
    except Exception as e:
        logging.error(f"Error restoring from hard backup: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Could not restore from hard backup: {str(e)}")
            
async def send_update(session_id, data):
    if is_final_payload(data):
        session_status[session_id] = "completed"
        session_final_payloads[session_id] = data
        session_last_update_ts[session_id] = time.time()

    if session_id in update_queues:
        print("Sending update ",data," to session_id:", session_id)
        await update_queues[session_id].put(data)
    else:
        logging.warning(f"Dropping update for session {session_id}: no active SSE queue")

def calculate_similarity(sentences, source_sentence):
    # Combine source sentence with the list of sentences
    all_sentences = sentences + [source_sentence]
    
    # Create the TF-IDF vectorizer and transform the sentences
    vectorizer = TfidfVectorizer()
    tfidf_matrix = vectorizer.fit_transform(all_sentences)
    
    # Calculate the cosine similarity between the source sentence and all other sentences
    cosine_similarities = cosine_similarity(tfidf_matrix[-1:], tfidf_matrix[:-1]).flatten()
    
    # Combine the similarity scores with the sentences
    similarity_scores = [(score, sentence) for score, sentence in zip(cosine_similarities, sentences)]
    
    return similarity_scores

@app.post("/save_state")
async def save_state(state_name: str = Form(...)):
    try:
        # Get base directory (parent of customnerd-backend)
        backend_dir = os.path.dirname(os.path.abspath(__file__))
        base_dir = os.path.dirname(backend_dir)
        
        # Use os.path.join for cross-platform path handling
        state_dir = os.path.join(backend_dir, "saved_states", state_name)
        os.makedirs(state_dir, exist_ok=True)
        
        # List of files to copy
        files_to_copy = [
            "customnerd_logo.png",
            "openai_prompts.py",
            "user_env.js",
            "user_list_search.py",
            "user_search_apis.py",
            "clean_query.py",
            "variables.env"
        ]
        
        # Copy each file if it exists
        for file in files_to_copy:
            source_path = None
            if file == "customnerd_logo.png":
                # Check if customnerd_logo.png exists, otherwise use fallback
                logo_path1 = os.path.join(base_dir, "customnerd-website", "assets", "customnerd_logo.png")
                logo_path2 = os.path.join(base_dir, "customnerd-website", "assets", "custom_nerd_default_logo.png")
                if os.path.exists(logo_path1):
                    source_path = logo_path1
                elif os.path.exists(logo_path2):
                    source_path = logo_path2
                else:
                    continue  # Skip if neither logo exists
            elif file == "user_env.js":
                source_path = os.path.join(base_dir, "customnerd-website", "user_env.js")
            else:
                # Files in backend directory
                source_path = os.path.join(backend_dir, file)
            
            if source_path and os.path.exists(source_path):
                try:
                    dest_path = os.path.join(state_dir, file)
                    shutil.copy2(source_path, dest_path)
                except Exception as file_error:
                    # Log individual file errors but continue with other files
                    logging.warning(f"Failed to copy {file}: {str(file_error)}")
                    continue

        # Handle historical_answer.json based on chat_history setting
        try:
            user_env_path = os.path.join(base_dir, "customnerd-website", "user_env.js")
            with open(user_env_path, 'r', encoding='utf-8') as f:
                content = f.read()
            start_idx = content.find('{')
            end_idx = content.rfind('}') + 1
            chat_enabled = False
            if start_idx != -1 and end_idx != 0:
                cfg = json5.loads(content[start_idx:end_idx])
                chat_enabled = cfg.get('USER_FLOW', {}).get('chat_history', {}).get('visible', False)
            # If chat history disabled, save empty history; else copy existing if present
            history_dest = os.path.join(state_dir, "historical_answer.json")
            if not chat_enabled:
                with open(history_dest, 'w', encoding='utf-8') as hf:
                    json.dump([], hf, ensure_ascii=False, indent=2)
            else:
                src_history = os.path.join(backend_dir, "historical_answer.json")
                if os.path.exists(src_history) and os.path.getsize(src_history) > 0:
                    shutil.copy2(src_history, history_dest)
                else:
                    with open(history_dest, 'w', encoding='utf-8') as hf:
                        json.dump([], hf, ensure_ascii=False, indent=2)
        except Exception as e:
            # Best effort; do not fail saving state due to config issues
            logging.warning(f"Failed to handle history: {str(e)}")
            try:
                history_dest = os.path.join(state_dir, "historical_answer.json")
                with open(history_dest, 'w', encoding='utf-8') as hf:
                    json.dump([], hf, ensure_ascii=False, indent=2)
            except Exception:
                pass
        
        return {"status": "success", "message": f"State '{state_name}' saved successfully"}
    except Exception as e:
        # Log the full error for debugging
        logging.error(f"Error saving state '{state_name}': {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to save state: {str(e)}")

@app.get("/list_saved_states")
async def list_saved_states():
    try:
        if not os.path.exists("saved_states"):
            return {"states": []}
        
        states = [d for d in os.listdir("saved_states") 
                 if os.path.isdir(os.path.join("saved_states", d))]
        return {"states": states}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/load_state")
async def load_state(state_name: str = Form(...)):
    try:
        # Get base directory (parent of customnerd-backend)
        backend_dir = os.path.dirname(os.path.abspath(__file__))
        base_dir = os.path.dirname(backend_dir)
        
        # Use os.path.join for cross-platform path handling
        state_dir = os.path.join(backend_dir, "saved_states", state_name)
        if not os.path.exists(state_dir):
            raise HTTPException(status_code=404, detail=f"State '{state_name}' not found")
        
        # List of files to copy
        files_to_copy = [
            "customnerd_logo.png",
            "openai_prompts.py",
            "user_env.js",
            "user_list_search.py",
            "user_search_apis.py",
            "clean_query.py",
            "variables.env"
        ]
        
        # Copy each file if it exists
        for file in files_to_copy:
            source_path = os.path.join(state_dir, file)
            if os.path.exists(source_path):
                try:
                    if file == "customnerd_logo.png":
                        # Ensure assets directory exists
                        website_assets_dir = os.path.join(base_dir, "customnerd-website", "assets")
                        os.makedirs(website_assets_dir, exist_ok=True)
                        # Copy the logo from saved state
                        dest_path = os.path.join(website_assets_dir, "customnerd_logo.png")
                        shutil.copy2(source_path, dest_path)
                    elif file == "user_env.js":
                        website_dir = os.path.join(base_dir, "customnerd-website")
                        dest_path = os.path.join(website_dir, "user_env.js")
                        shutil.copy2(source_path, dest_path)
                    else:
                        # Copy to backend directory
                        dest_path = os.path.join(backend_dir, file)
                        shutil.copy2(source_path, dest_path)
                except Exception as file_error:
                    # Log individual file errors but continue with other files
                    logging.warning(f"Failed to copy {file}: {str(file_error)}")
                    continue
            elif file == "customnerd_logo.png":
                # If customnerd_logo.png not found in saved state, use fallback
                try:
                    website_assets_dir = os.path.join(base_dir, "customnerd-website", "assets")
                    os.makedirs(website_assets_dir, exist_ok=True)
                    fallback_logo = os.path.join(website_assets_dir, "custom_nerd_default_logo.png")
                    if os.path.exists(fallback_logo):
                        dest_path = os.path.join(website_assets_dir, "customnerd_logo.png")
                        shutil.copy2(fallback_logo, dest_path)
                        logging.info("Using fallback logo: custom_nerd_default_logo.png")
                except Exception as fallback_error:
                    logging.warning(f"Failed to use fallback logo: {str(fallback_error)}")

        # Ensure historical_answer.json exists; load from state if present, else create empty
        history_src = os.path.join(state_dir, "historical_answer.json")
        history_dst = os.path.join(backend_dir, "historical_answer.json")
        try:
            if os.path.exists(history_src):
                shutil.copy2(history_src, history_dst)
            else:
                with open(history_dst, 'w', encoding='utf-8') as hf:
                    json.dump([], hf, ensure_ascii=False, indent=2)
        except Exception as history_error:
            # Best effort - create empty history if copy fails
            logging.warning(f"Failed to copy history: {str(history_error)}")
            try:
                with open(history_dst, 'w', encoding='utf-8') as hf:
                    json.dump([], hf, ensure_ascii=False, indent=2)
            except Exception:
                pass
        
        return {"status": "success", "message": f"State '{state_name}' loaded successfully"}
    except HTTPException:
        # Re-raise HTTP exceptions (like 404)
        raise
    except Exception as e:
        # Log the full error for debugging
        logging.error(f"Error loading state '{state_name}': {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to load state: {str(e)}")

@app.post("/delete_state")
async def delete_state(state_name: str = Form(...)):
    try:
        # Get backend directory for cross-platform path handling
        backend_dir = os.path.dirname(os.path.abspath(__file__))
        state_dir = os.path.join(backend_dir, "saved_states", state_name)
        
        if not os.path.exists(state_dir):
            raise HTTPException(status_code=404, detail=f"State '{state_name}' not found")
        
        # Remove the entire state directory and all its contents
        shutil.rmtree(state_dir)
        
        return {"status": "success", "message": f"State '{state_name}' deleted successfully"}
    except HTTPException:
        # Re-raise HTTP exceptions (like 404)
        raise
    except Exception as e:
        # Log the full error for debugging
        logging.error(f"Error deleting state '{state_name}': {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to delete state: {str(e)}")

@app.post("/clear_chat_history")
async def clear_chat_history():
    try:
        history_path = "historical_answer.json"
        # Overwrite file with empty list JSON
        with open(history_path, 'w', encoding='utf-8') as f:
            json.dump([], f, ensure_ascii=False, indent=2)
        return {"status": "success", "message": "Chat history cleared"}
    except Exception as e:
        logging.error(f"Error clearing chat history: {str(e)}")
        raise HTTPException(status_code=500, detail="Could not clear chat history")

@app.get("/history_recent")
async def history_recent(limit: int = 3, first: bool = False):
    try:
        history_path = "historical_answer.json"
        if not os.path.exists(history_path) or os.path.getsize(history_path) == 0:
            return {"items": []}
        with open(history_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            if not isinstance(data, list):
                data = [data]
        # Sort by timestamp. By default, latest first; if first=True, earliest first
        try:
            data.sort(key=lambda x: x.get("timestamp", ""), reverse=not first)
        except Exception:
            pass
        # Return only necessary fields
        items = []
        for entry in data[:max(0, limit)]:
            items.append({
                "timestamp": entry.get("timestamp"),
                "session_id": entry.get("session_id"),
                "input_text": entry.get("input_text"),
                "result": entry.get("result")
            })
        return {"items": items}
    except Exception as e:
        logging.error(f"Error fetching recent history: {str(e)}")
        raise HTTPException(status_code=500, detail="Could not fetch recent history")

@app.get("/similar_questions")
async def similar_questions(query: str, threshold: float = 0.2, limit: int = 3):
    try:
        history_path = "historical_answer.json"
        if not os.path.exists(history_path) or os.path.getsize(history_path) == 0:
            return {"items": []}

        with open(history_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            if not isinstance(data, list):
                data = [data]

        # Extract questions
        questions = [entry.get('input_text', '') for entry in data if entry.get('input_text')]
        if not questions:
            return {"items": []}

        # Normalization + canonicalization helpers
        import re
        def normalize_text(t: str) -> str:
            t = (t or "").lower()
            t = re.sub(r"[^a-z0-9\s]", " ", t)
            t = re.sub(r"\s+", " ", t).strip()
            return t

        # Canonicalize common synonyms/variants to improve recall
        def canonicalize_text(t: str) -> str:
            t = normalize_text(t)
            # Phrase level
            t = re.sub(r"\bvitamin\s*b12\b", "vitamin b12", t)
            # Token level replacements
            synonyms = {
                "pros": "advantage",
                "pro": "advantage",
                "advantages": "advantage",
                "benefit": "advantage",
                "benefits": "advantage",
                "cons": "disadvantage",
                "con": "disadvantage",
                "disadvantages": "disadvantage",
                "drawbacks": "disadvantage",
                "downsides": "disadvantage",
                "deal": "manage",
                "handling": "manage",
                "handle": "manage",
                "handled": "manage",
                "managing": "manage",
                "management": "manage",
                "treat": "manage",
                "treatment": "manage",
                "treating": "manage",
                "pregnancies": "pregnancy",
                "pregnant": "pregnancy",
                "b12": "vitamin b12"
            }
            tokens = t.split()
            canonical_tokens = [synonyms.get(tok, tok) for tok in tokens]
            return " ".join(canonical_tokens)

        canonical_questions = [canonicalize_text(q) for q in questions]
        canonical_query = canonicalize_text(query)

        # Word n-gram TF-IDF (1,2)
        word_vectorizer = TfidfVectorizer(stop_words='english', ngram_range=(1, 2), lowercase=True)
        word_tfidf = word_vectorizer.fit_transform(canonical_questions + [canonical_query])
        word_sims = cosine_similarity(word_tfidf[-1], word_tfidf[:-1]).flatten()

        # Char n-gram TF-IDF (robust to word order/noise)
        char_vectorizer = TfidfVectorizer(analyzer='char_wb', ngram_range=(3, 5), lowercase=True)
        char_tfidf = char_vectorizer.fit_transform(canonical_questions + [canonical_query])
        char_sims = cosine_similarity(char_tfidf[-1], char_tfidf[:-1]).flatten()

        # Token Jaccard similarity
        def jaccard(a: str, b: str) -> float:
            sa, sb = set(a.split()), set(b.split())
            if not sa or not sb:
                return 0.0
            inter = len(sa & sb)
            union = len(sa | sb)
            return inter / union if union else 0.0

        # Fuzzy ratio using difflib
        from difflib import SequenceMatcher
        def fuzzy_ratio(a: str, b: str) -> float:
            return SequenceMatcher(None, a, b).ratio()

        # Combine scores using maximum across methods
        min_heap = []
        for idx in range(len(canonical_questions)):
            combined = max(
                float(word_sims[idx]),
                float(char_sims[idx]),
                jaccard(canonical_query, canonical_questions[idx]),
                fuzzy_ratio(canonical_query, canonical_questions[idx])
            )
            if combined >= threshold:
                heapq.heappush(min_heap, (combined, idx))
                if len(min_heap) > max(1, limit):
                    heapq.heappop(min_heap)

        # Format top results, highest score first
        top = sorted(min_heap, key=lambda x: x[0], reverse=True)
        items = []
        for score, idx in top:
            entry = data[idx]
            items.append({
                "input_text": entry.get('input_text'),
                "score": float(score),
                "result": entry.get('result'),
                "timestamp": entry.get('timestamp'),
                "session_id": entry.get('session_id')
            })

        return {"items": items}
    except Exception as e:
        logging.error(f"Error computing similar questions: {str(e)}")
        raise HTTPException(status_code=500, detail="Could not compute similar questions")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
   
   
