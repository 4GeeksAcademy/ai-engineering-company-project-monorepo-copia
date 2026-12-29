"""Seed masivo y realista de proveedores HealthCore.

Genera datos con nombres, categorías, fechas y FKs variadas — NO filas
"test" repetidas. Se puede ejecutar múltiples veces de forma segura
(upsert por nombre).
"""

import random
import sys
from datetime import datetime, timedelta

from app.core.database import suppliers_table

# ── Datasets realistas ──────────────────────────────────────────────────────

PAISES = {
    "USA": {"currency": "USD", "compliance": "BAA"},
    "UK": {"currency": "GBP", "compliance": "DPA"},
}

CATEGORIAS = [
    "medical_supplies",
    "laboratory_services",
    "pharmaceutical",
    "clinical_software",
    "it_infrastructure",
    "hr_and_payroll_software",
    "cleaning_and_facilities",
    "patient_communication",
    "billing_and_coding_software",
    "training_platforms",
]

NOMBRES_USA = [
    ("Medline Industries", "medical_supplies"),
    ("Cardinal Health", "medical_supplies"),
    ("Henry Schein Medical", "medical_supplies"),
    ("Owens & Minor", "medical_supplies"),
    ("BioReference Labs", "laboratory_services"),
    ("LabCorp", "laboratory_services"),
    ("Siemens Healthineers US", "laboratory_services"),
    ("Cerner Corporation", "clinical_software"),
    ("athenahealth", "clinical_software"),
    ("Meditech", "clinical_software"),
    ("Allscripts", "clinical_software"),
    ("Change Healthcare", "billing_and_coding_software"),
    ("Zocdoc", "patient_communication"),
    ("Salesforce Health", "it_infrastructure"),
    ("Dell Healthcare", "it_infrastructure"),
    ("Rackspace Healthcare", "it_infrastructure"),
    ("ADP Healthcare", "hr_and_payroll_software"),
    ("Paychex Health", "hr_and_payroll_software"),
    ("Coverall Health-Based", "cleaning_and_facilities"),
    ("ABM Healthcare", "cleaning_and_facilities"),
    ("Relias", "training_platforms"),
    ("MedBridge", "training_platforms"),
    ("Pfizer Supply Chain", "pharmaceutical"),
    ("AmerisourceBergen", "pharmaceutical"),
    ("Moderna Clinical Supply", "pharmaceutical"),
]

NOMBRES_UK = [
    ("Boots UK Healthcare", "medical_supplies"),
    ("B. Braun Medical UK", "medical_supplies"),
    ("Molnlycke UK", "medical_supplies"),
    ("The Doctors Laboratory", "laboratory_services"),
    ("Viapath", "laboratory_services"),
    ("InterSystems UK", "clinical_software"),
    ("TPP SystmOne", "clinical_software"),
    ("Advanced Health & Care", "clinical_software"),
    ("Kainos Evolve", "clinical_software"),
    ("Civica Health", "billing_and_coding_software"),
    ("DrDoctor", "patient_communication"),
    ("Patients Know Best", "patient_communication"),
    ("UKCloud Health", "it_infrastructure"),
    ("Atos Healthcare IT", "it_infrastructure"),
    ("Zellis HR", "hr_and_payroll_software"),
    ("Mitle Cleaning Healthcare", "cleaning_and_facilities"),
    ("OCS Healthcare UK", "cleaning_and_facilities"),
    ("Virtual College", "training_platforms"),
    ("UK Contracts for Supplies", "pharmaceutical"),
    ("AAH Pharmaceuticals", "pharmaceutical"),
]

ESTADOS = ["active", "suspended"]


def _random_date(start_year: int = 2024, end_year: int = 2027) -> str:
    start = datetime(start_year, 1, 1)
    end = datetime(end_year, 12, 31)
    delta = end - start
    random_days = random.randint(0, delta.days)
    return (start + timedelta(days=random_days)).strftime("%Y-%m-%d")


def _generate_suppliers() -> list[dict]:
    suppliers = []
    now = datetime.now().isoformat()

    # Los existentes del seed original los mantenemos
    # Añadimos los nuevos nombres de USA
    for name, cat in NOMBRES_USA:
        country = "USA"
        currency = "USD"
        compliance = "BAA"
        monthly_rate = round(random.uniform(500.0, 9500.0), 2)
        status = random.choices(ESTADOS, weights=[0.85, 0.15])[0]
        categories = [cat]
        # ~30% tienen una segunda categoría
        if random.random() < 0.30:
            extra = random.choice([c for c in CATEGORIAS if c != cat])
            categories.append(extra)

        supplier = {
            "name": name,
            "country": country,
            "categories": categories,
            "monthly_rate": monthly_rate,
            "currency": currency,
            "status": status,
            "compliance_agreement": compliance,
            "contract_renewal_date": _random_date(),
            "contact_email": f"contracts@{name.lower().replace(' ', '').replace('&', 'and')}.com",
            "notes": f"Proveedor registrado en migración masiva {now[:10]}.",
            "updated_at": now,
        }
        suppliers.append(supplier)

    for name, cat in NOMBRES_UK:
        country = "UK"
        currency = "GBP"
        compliance = "DPA"
        monthly_rate = round(random.uniform(400.0, 7200.0), 2)
        status = random.choices(ESTADOS, weights=[0.88, 0.12])[0]
        categories = [cat]
        if random.random() < 0.30:
            extra = random.choice([c for c in CATEGORIAS if c != cat])
            categories.append(extra)

        supplier = {
            "name": name,
            "country": country,
            "categories": categories,
            "monthly_rate": monthly_rate,
            "currency": currency,
            "status": status,
            "compliance_agreement": compliance,
            "contract_renewal_date": _random_date(),
            "contact_email": f"contracts@{name.lower().replace(' ', '').replace('&', 'and')}.com",
            "notes": f"Proveedor registrado en migración masiva {now[:10]}.",
            "updated_at": now,
        }
        suppliers.append(supplier)

    return suppliers


def main():
    existing_names = {doc.get("name") for doc in suppliers_table}
    new_suppliers = _generate_suppliers()
    inserted = 0
    skipped = 0

    for supplier in new_suppliers:
        if supplier["name"] in existing_names:
            skipped += 1
            continue
        suppliers_table.insert(supplier)
        inserted += 1
        existing_names.add(supplier["name"])

    print(f"✅ Insertados: {inserted}")
    print(f"⏭️  Omitidos (ya existían): {skipped}")
    print(f"📊 Total en tabla suppliers: {len(suppliers_table)}")


if __name__ == "__main__":
    main()