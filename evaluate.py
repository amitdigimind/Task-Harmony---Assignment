import json
import os
from typing import Dict, Any, List

OUTPUT_FILE = "output.json"
GROUND_TRUTH_FILE = "ground_truth.json"

def load_json(filepath: str) -> List[Dict[str, Any]]:
    if not os.path.exists(filepath):
        print(f"File not found: {filepath}")
        return []
    with open(filepath, 'r') as f:
        return json.load(f)

def normalize_string(s: Any) -> Any:
    if isinstance(s, str):
        return s.strip().lower()
    return s

def compare_values(val1: Any, val2: Any, field_name: str) -> bool:
    if val1 is None and val2 is None:
        return True
    if val1 is None or val2 is None:
        return False

    if isinstance(val1, (int, float)) and isinstance(val2, (int, float)):
        return round(float(val1), 2) == round(float(val2), 2)
    
    return normalize_string(val1) == normalize_string(val2)

def evaluate():
    output_data = load_json(OUTPUT_FILE)
    ground_truth = load_json(GROUND_TRUTH_FILE)

    if not output_data or not ground_truth:
        print("Missing data for evaluation.")
        return

    gt_map = {item['id']: item for item in ground_truth}
    
    fields_to_evaluate = [
        "product_line",
        "origin_port_code",
        "origin_port_name",
        "destination_port_code",
        "destination_port_name",
        "incoterm",
        "cargo_weight_kg",
        "cargo_cbm",
        "is_dangerous"
    ]
    
    metrics = {field: {"correct": 0, "total": 0} for field in fields_to_evaluate}
    metrics["overall"] = {"correct": 0, "total": 0}
    
    for extracted in output_data:
        email_id = extracted.get("id")
        if email_id not in gt_map:
            print(f"Warning: ID {email_id} not found in ground truth.")
            continue
            
        truth = gt_map[email_id]
        
        for field in fields_to_evaluate:
            extracted_val = extracted.get(field)
            truth_val = truth.get(field)
            
            is_correct = compare_values(extracted_val, truth_val, field)
            
            if is_correct:
                metrics[field]["correct"] += 1
                metrics["overall"]["correct"] += 1
            else:
                pass
                
            metrics[field]["total"] += 1
            metrics["overall"]["total"] += 1

    print("\n--- Evaluation Results ---")
    print(f"{'Field':<25} | {'Accuracy':<10} | {'Correct/Total'}")
    print("-" * 55)
    
    for field in fields_to_evaluate:
        correct = metrics[field]["correct"]
        total = metrics[field]["total"]
        accuracy = (correct / total * 100) if total > 0 else 0
        print(f"{field:<25} | {accuracy:6.2f}%    | {correct}/{total}")
        
    print("-" * 55)
    overall_correct = metrics["overall"]["correct"]
    overall_total = metrics["overall"]["total"]
    overall_acc = (overall_correct / overall_total * 100) if overall_total > 0 else 0
    print(f"{'OVERALL':<25} | {overall_acc:6.2f}%    | {overall_correct}/{overall_total}")

if __name__ == "__main__":
    evaluate()
