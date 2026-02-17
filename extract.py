import json
import os
import re
import time
import math
from typing import List, Dict, Any, Optional

from dotenv import load_dotenv
try:
    from groq import Groq, RateLimitError, APITimeoutError, APIConnectionError
except ImportError:
    Groq = None

# Try importing ollama, but don't crash if strictly using groq
try:
    import ollama
except ImportError:
    ollama = None

from tqdm import tqdm

from schemas import ExtractionResult
from prompts import FINAL_SYSTEM_PROMPT

# Load environment variables
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
USE_OLLAMA = os.getenv("USE_OLLAMA", "false").lower() == "true"
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")

# Initialize Groq client
client = None
if GROQ_API_KEY and not USE_OLLAMA:
    if Groq:
        client = Groq(api_key=GROQ_API_KEY)
    else:
        print("Groq library not installed.")

# Constants
MODEL_NAME = "llama-3.3-70b-versatile"
INPUT_FILE = "emails_input.json"
OUTPUT_FILE = "output.json"
PORT_REFERENCE_FILE = "port_codes_reference.json"

def load_json(filepath: str) -> Any:
    with open(filepath, 'r') as f:
        return json.load(f)

def save_json(data: Any, filepath: str):
    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2)

def clean_json_response(response_text: str) -> Dict[str, Any]:
    """Clean markdown code blocks from response and parse JSON."""
    clean_text = response_text.replace("```json", "").replace("```", "").strip()
    try:
        # Try to find the first '{' and last '}'
        start = clean_text.find('{')
        end = clean_text.rfind('}')
        if start != -1 and end != -1:
            clean_text = clean_text[start:end+1]
        return json.loads(clean_text)
    except json.JSONDecodeError:
        print(f"Failed to parse JSON: {response_text[:50]}...")
        return {}

def call_llm_groq(prompt: str, retries: int = 3) -> Dict[str, Any]:
    """Call Groq LLM with exponential backoff retry logic."""
    if not client:
        print("Groq client not initialized.")
        return {}
        
    delay = 1
    for attempt in range(retries):
        try:
            chat_completion = client.chat.completions.create(
                messages=[
                    {"role": "system", "content": FINAL_SYSTEM_PROMPT},
                    {"role": "user", "content": prompt}
                ],
                model=MODEL_NAME,
                temperature=0,
            )
            return clean_json_response(chat_completion.choices[0].message.content)
        except (RateLimitError, APITimeoutError, APIConnectionError) as e:
            if attempt == retries - 1:
                print(f"Groq Failed after {retries} attempts: {e}")
                return {}
            time.sleep(delay)
            delay *= 2
        except Exception as e:
            print(f"Unexpected Groq error: {e}")
            return {}
    return {}

def call_llm_ollama(prompt: str) -> Dict[str, Any]:
    """Call Ollama locally."""
    if not ollama:
        print("Ollama library not installed. pip install ollama")
        return {}
    
    try:
        response = ollama.chat(model=OLLAMA_MODEL, messages=[
            {
                'role': 'system',
                'content': FINAL_SYSTEM_PROMPT,
            },
            {
                'role': 'user',
                'content': prompt,
            },
        ], options={'temperature': 0})
        return clean_json_response(response['message']['content'])
    except Exception as e:
        print(f"Ollama error: {e}")
        return {}

def normalize_incoterm(incoterm: Optional[str]) -> str:
    valid_incoterms = ["FOB", "CIF", "CFR", "EXW", "DDP", "DAP", "FCA", "CPT", "CIP", "DPU"]
    if not incoterm:
        return "FOB"
    
    incoterm = incoterm.upper().strip()
    
    if incoterm in valid_incoterms:
        return incoterm
        
    found = []
    for term in valid_incoterms:
        if term in incoterm:
            found.append(term)
    
    if len(found) == 1:
        return found[0]
    
    return "FOB"

def find_port_code(port_name: Optional[str], port_reference: List[Dict]) -> Dict[str, str]:
    if not port_name:
        return {'code': None, 'name': None}
        
    port_name_clean = port_name.lower().strip()
    
    for entry in port_reference:
        if entry['name'].lower() == port_name_clean:
            return entry
            
    common_mappings = {
        "hk": "Hong Kong",
        "hong kong": "Hong Kong",
        "shanghai": "Shanghai",
        "chennai": "Chennai",
        "nhava sheva": "Nhava Sheva",
        "mumbai": "Nhava Sheva",
    }
    
    mapped_name = common_mappings.get(port_name_clean)
    if mapped_name:
         for entry in port_reference:
            if entry['name'].lower() == mapped_name.lower():
                return entry

    for entry in port_reference:
        if port_name_clean in entry['name'].lower() or entry['name'].lower() in port_name_clean:
             return entry
             
    return {'code': None, 'name': None}

def is_dangerous_goods(text: str) -> bool:
    text_lower = text.lower()
    negations = ["non-hazardous", "non-dg", "not dangerous", "non hazardous"]
    for neg in negations:
        if neg in text_lower:
            return False
            
    indicators = [r"\bdg\b", "dangerous", "hazardous", r"class\s+\d", r"\bimo\b", r"\bimdg\b"]
    
    for ind in indicators:
        if re.search(ind, text_lower):
            return True
            
    return False

def determine_product_line(origin_code: Optional[str], dest_code: Optional[str]) -> Optional[str]:
    is_origin_india = origin_code and origin_code.startswith("IN")
    is_dest_india = dest_code and dest_code.startswith("IN")
    
    if is_dest_india:
        return "pl_sea_import_lcl"
    elif is_origin_india:
        return "pl_sea_export_lcl"
    
    return None

def process_email(email: Dict[str, Any], port_refs: List[Dict]) -> Dict[str, Any]:
    email_text = f"Subject: {email.get('subject', '')}\nBody: {email.get('body', '')}"
    
    # Toggle between providers
    if USE_OLLAMA:
        extracted = call_llm_ollama(email_text)
    else:
        extracted = call_llm_groq(email_text)
    
    origin_raw = extracted.get('origin_port_name')
    dest_raw = extracted.get('destination_port_name')
    
    origin_info = find_port_code(origin_raw, port_refs)
    dest_info = find_port_code(dest_raw, port_refs)
    
    incoterm = normalize_incoterm(extracted.get('incoterm'))
    is_dg = is_dangerous_goods(email_text)
    
    weight = extracted.get('cargo_weight_kg')
    cbm = extracted.get('cargo_cbm')
    
    if weight is not None:
        try:
            weight = round(float(weight), 2)
            if weight <= 0: weight = None
            if weight < 0: weight = None
        except ValueError:
            weight = None
            
    if cbm is not None:
        try:
            cbm = round(float(cbm), 2)
            if cbm < 0: cbm = None
        except ValueError:
            cbm = None

    prod_line = determine_product_line(origin_info['code'], dest_info['code'])
    
    result = {
        "id": email.get('id'),
        "product_line": prod_line,
        "origin_port_code": origin_info['code'],
        "origin_port_name": origin_info['name'],
        "destination_port_code": dest_info['code'],
        "destination_port_name": dest_info['name'],
        "incoterm": incoterm,
        "cargo_weight_kg": weight,
        "cargo_cbm": cbm,
        "is_dangerous": is_dg
    }
    
    try:
        validated = ExtractionResult(**result)
        return validated.model_dump()
    except Exception as e:
        print(f"Validation error for {email.get('id')}: {e}")
        return result

def main():
    if not os.path.exists(INPUT_FILE) or not os.path.exists(PORT_REFERENCE_FILE):
        print("Input files missing.")
        return

    emails = load_json(INPUT_FILE)
    port_refs = load_json(PORT_REFERENCE_FILE)
    
    results = []
    print(f"Processing {len(emails)} emails using {'Ollama (' + OLLAMA_MODEL + ')' if USE_OLLAMA else 'Groq'}...")
    
    for email in tqdm(emails):
        result = process_email(email, port_refs)
        results.append(result)
        
    save_json(results, OUTPUT_FILE)
    print(f"Extraction complete. Results saved to {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
