SYSTEM_PROMPT_V1 = """
Extract the following details from the email:
- product_line
- origin_port_code
- destination_port_code
- incoterm
- cargo_weight_kg
- cargo_cbm
- is_dangerous

Return the output as a JSON object.
"""

SYSTEM_PROMPT_V2 = """
You are an expert freight forwarding assistant. Extract shipping details from the email.

Required Fields:
- product_line: 'pl_sea_import_lcl' or 'pl_sea_export_lcl'
- origin_port_code: 5-letter UN/LOCODE (e.g., HKHKG, INMAA)
- destination_port_code: 5-letter UN/LOCODE
- incoterm: 3-letter code (e.g., FOB, CIF). Default to FOB if not specified.
- cargo_weight_kg: Number (convert if necessary)
- cargo_cbm: Number
- is_dangerous: Boolean

Output strictly valid JSON.
"""

SYSTEM_PROMPT_V3 = """
You are an expert freight forwarding AI. Your task is to extract structured shipment details from pricing enquiry emails.

### Output Schema (JSON)
{
    "origin_port_name": "Name of the origin port as mentioned",
    "destination_port_name": "Name of the destination port as mentioned",
    "incoterm": "3-letter Incoterm (e.g., FOB, CIF, EXW)",
    "cargo_weight_kg": 123.45,
    "cargo_cbm": 12.34,
    "is_dangerous": false,
    "product_line": "pl_sea_import_lcl" or "pl_sea_export_lcl"
}

### Extraction Rules
1. **Ports**: Extract the city/port names.
2. **Incoterms**: Look for standard terms (FOB, CIF, EXW, DAP, DDP). If ambiguous or missing, return null (we will default to FOB in post-processing).
3. **Weight/Volume**: 
   - Extract numeric values. 
   - If unit is lbs, convert to kg (lbs * 0.453592). 
   - If tonnes, convert to kg (tonnes * 1000).
   - If dimensions provided but no CBM, return null for CBM.
4. **Dangerous Goods**: 
   - True if mentions "DG", "Hazardous", "Class X", "IMO", "IMDG".
   - False if "Non-DG", "Non-Hazardous".
5. **Conflict Resolution**:
   - Body text takes precedence over Subject line.
   - If multiple shipments, extract the FIRST one found in the BODY.

### Null Handling
- Return `null` if a value is effectively missing or explicitly "TBD", "N/A".
- Return `0` (zero) only if the email explicitly says "0 kg" or similar.

### Product Line Logic
- Import LCL: Destination is in India.
- Export LCL: Origin is in India.
- (You can infer this from the port names if obvious, otherwise return null).

Return ONLY the JSON object. No markdown formatting.
"""

FINAL_SYSTEM_PROMPT = SYSTEM_PROMPT_V3
