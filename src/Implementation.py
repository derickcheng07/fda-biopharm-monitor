from pathlib import Path
from typing import List, Optional, Any, Dict
import pandas as pd
import requests
import logging

from src.config import DATA_DIR, get_openfda_api_key
from src.openfda_client import fetch_all_records

logging.basicConfig(level=logging.INFO, format= "%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S",)
logger=logging.getLogger(__name__)

def build_query(generic_name:str, brand_name:str) -> str:
    gen = generic_name.upper().strip() 
    brand = brand_name.upper().strip()
    query_parts = [
        f'patient.drug.openfda.generic_name.exact:"{gen}"',
        f'patient.drug.openfda.brand_name.exact:"{brand}"',
        f'patient.drug.medicinalproduct.exact:"{gen}"',
        f'patient.drug.medicinalproduct.exact:"{brand}"',
    ]
    return f"({' OR '.join(query_parts)})"

def age_normalization(age_val: Optional[str], unit_code: Optional[str]) -> Optional[float]:
    if not age_val:
        return None
    try:
        age = float(age_val)
        if unit_code == "800": #decades
            norm_age = round(age * 10.0, 2)
        elif unit_code == "801": #years
            norm_age =  age
        elif unit_code == "802": #months
            norm_age =  round(age / 12.0, 2)
        elif unit_code == "803": #weeks
            norm_age =  round(age / 52.14, 2)
        elif unit_code == "804": #days
            norm_age = round(age / 365.25, 2)
        elif unit_code == "805": #hours
            norm_age =  round(age / 8766.0, 2)
        else:
            return None
        if norm_age < 0 or norm_age > 120:
                return None
        else:
            return norm_age
    except ValueError:
        return None

def parse_records(raw_records: List[Dict[str, Any]], target_generic: str, target_brand: str) -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    sex_map = {"1": "Male", "2": "Female", "0": "Unknown"}
    for record in raw_records:
        report_id = record.get("safetyreportid")
        receive_date = record.get("receivedate")
        is_serious = True if record.get("serious") == "1" else False

        patient = record.get("patient", {})
        raw_age = patient.get("patientonsetage")
        age_unit = patient.get("patientonsetageunit")
        patient_age = age_normalization(raw_age, age_unit)
        patient_sex = sex_map.get(patient.get("patientsex", ""), "Unknown")
        drugs = patient.get("drug", [])
        is_suspect = False
        reported_drug_names = None
        for drug in drugs:
            char_code = str(drug.get("drugcharacterization"))
            med_name = drug.get("medicinalproduct", "").upper()

            openfda_dict = drug.get("openfda", {})
            generic_list = [g.upper() for g in openfda_dict.get("generic_name", [])]
            brand_list = [b.upper() for b in openfda_dict.get("brand_name", [])]
            if (target_generic.upper() in generic_list or target_generic.upper() in med_name or target_brand.upper() in med_name or target_brand.upper() in brand_list):
                reported_drug_names = med_name
                if char_code == "1":
                    is_suspect = True
                    break
        if not is_suspect:
            continue

        reactions = patient.get("reaction", [])
        for rx in reactions:
            reaction_name = rx.get("reactionmeddrapt")
            if reaction_name:
                rows.append({
                    "safety_report_id": str(report_id),
                    "receive_date": pd.to_datetime(receive_date, format = "%Y%m%d", errors = "coerce"),
                    "patient_age_yrs": patient_age,
                    "patient_sex": patient_sex,
                    "is_serious": is_serious,
                    "reported_drug_names": reported_drug_names,
                    "standard_generic": target_generic,
                    "adverse_event_pt": reaction_name.upper().strip()
                })
    return pd.DataFrame(rows)

def get_drug_data(generic_name: str, brand_name: str, max_records: int = 1000, force_refresh: bool = False) -> pd.DataFrame:
    DATA_DIR.mkdir(parents = True, exist_ok = True)
    cache_file = DATA_DIR/f"{generic_name.lower().strip()}_raw.parquet"
    if cache_file.exists() and not force_refresh:
        print(f"[Cache] Loading cached data from {cache_file.name}")
        return pd.read_parquet(cache_file)

    print(f"[API] Querying openFDA for {generic_name} ({brand_name}) . . . ")
    query = build_query(generic_name, brand_name)
    api_key = get_openfda_api_key()
    raw_results = fetch_all_records(query, max_records = max_records, api_key = api_key)
    if not raw_results:
        print(f"[Warning!] No records returned for {generic_name}. Returning empty DataFrame.")
        return pd.DataFrame()

    df = parse_records(raw_results, target_generic = generic_name, target_brand= brand_name)
    df.to_parquet(cache_file, index = False)

    print(f"[Cache] Saved {len(df)} parsed events records to {cache_file.name}.")

    return df

if __name__ == "__main__":
    generic = input("Enter drug generic name: ").strip()
    brand = input("Enter drug brand name: ").strip()
    raw_limit = input("Max raw reports to fetch (default 1000): ").strip()
    max_records = int(raw_limit) if raw_limit.isdigit() else 1000
    df = get_drug_data(generic, brand, max_records, True)
    if df.empty:
        print("\n No suspect drug found.")
    else:
        print(f"Total rxn rows: {len(df)}")
        print(f"Unique patient reports: {df['safety_report_id'].nunique()}")
        print(df.drop_duplicates(subset = ["safety_report_id"])[[ "patient_sex", "reported_drug_names", "adverse_event_pt"]])

# run to test --> 
# cd C:\Users\deric\Downloads\fda-biopharma-monitor
# .\.venv\Scripts\Activate.ps1
# python -m src.implementation