import sys
from datetime import datetime

from app.core.database import suppliers_table

SUPPLIERS_SEED = [
    {"name": "McKesson Medical Supplies", "country": "USA", "categories": ["medical_supplies"], "monthly_rate": 4200.0, "currency": "USD", "status": "active", "compliance_agreement": "BAA",
        "contract_renewal_date": "2025-06-30", "contact_email": "accounts@mckesson.com", "notes": "Proveedor principal de material clínico para las 9 clínicas de USA."},
    {"name": "NHS Supply Chain", "country": "UK", "categories": ["medical_supplies"], "monthly_rate": 2800.0,
        "currency": "GBP", "status": "active", "compliance_agreement": "DPA", "contact_email": "enquiries@supplychain.nhs.uk"},
    {"name": "Quest Diagnostics", "country": "USA", "categories": ["laboratory_services"], "monthly_rate": 3100.0, "currency": "USD", "status": "active", "compliance_agreement": "BAA",
        "contract_renewal_date": "2025-12-15", "contact_email": "business@questdiagnostics.com", "notes": "Procesamiento de laboratorio para clínicas de Texas y Florida."},
    {"name": "Synnovis UK", "country": "UK", "categories": ["laboratory_services"], "monthly_rate": 1950.0,
        "currency": "GBP", "status": "active", "compliance_agreement": "DPA", "contact_email": "contracts@synnovis.co.uk"},
    {"name": "Epic Systems", "country": "USA", "categories": ["clinical_software"], "monthly_rate": 8500.0, "currency": "USD", "status": "active", "compliance_agreement": "BAA",
        "contract_renewal_date": "2026-01-01", "contact_email": "enterprise@epic.com", "notes": "EHR principal para las clínicas de USA. Contrato de largo plazo."},
    {"name": "EMIS Health", "country": "UK", "categories": ["clinical_software"], "monthly_rate": 3400.0, "currency": "GBP", "status": "active", "compliance_agreement": "DPA",
        "contract_renewal_date": "2025-09-01", "contact_email": "accounts@emishealth.com", "notes": "EHR para las clínicas de Londres y Manchester."},
    {"name": "Availity", "country": "USA", "categories": ["billing_and_coding_software"], "monthly_rate": 1200.0, "currency": "USD", "status": "active",
        "compliance_agreement": "BAA", "contact_email": "enterprise@availity.com", "notes": "Plataforma de verificación de elegibilidad y envío de claims."},
    {"name": "Twilio", "country": "USA", "categories": ["patient_communication"], "monthly_rate": 680.0, "currency": "USD", "status": "active", "compliance_agreement": "BAA",
        "contract_renewal_date": "2025-10-31", "contact_email": "healthcare@twilio.com", "notes": "SMS y email automatizados para recordatorios de citas."},
    {"name": "AWS Healthcare", "country": "USA", "categories": ["it_infrastructure"], "monthly_rate": 5600.0, "currency": "USD", "status": "active",
        "compliance_agreement": "BAA", "contact_email": "aws-health@amazon.com", "notes": "Infraestructura cloud principal. BAA firmado y auditado anualmente."},
    {"name": "Microsoft Azure UK", "country": "UK", "categories": ["it_infrastructure"], "monthly_rate": 2100.0,
        "currency": "GBP", "status": "active", "compliance_agreement": "DPA", "contact_email": "enterprise@microsoft.com"},
    {"name": "Workday", "country": "USA", "categories": ["hr_and_payroll_software"], "monthly_rate": 2400.0, "currency": "USD", "status": "active", "compliance_agreement": None,
        "contract_renewal_date": "2025-08-15", "contact_email": "enterprise@workday.com", "notes": "HRIS para toda la plantilla de USA. No maneja PHI."},
    {"name": "Sage Payroll UK", "country": "UK", "categories": ["hr_and_payroll_software"], "monthly_rate": 890.0,
        "currency": "GBP", "status": "active", "compliance_agreement": "DPA", "contact_email": "business@sage.co.uk"},
    {"name": "ServiceMaster Clean", "country": "USA", "categories": ["cleaning_and_facilities"], "monthly_rate": 3800.0, "currency": "USD", "status": "active",
        "compliance_agreement": None, "contact_email": "healthcare@servicemaster.com", "notes": "Limpieza clínica para las 9 ubicaciones de USA."},
    {"name": "Healthstream LMS", "country": "USA", "categories": ["training_platforms"], "monthly_rate": 1100.0, "currency": "USD", "status": "suspended",
        "compliance_agreement": "BAA", "contact_email": "enterprise@healthstream.com", "notes": "Suspendido. Diane está evaluando reemplazarlo por una solución interna."},
    {"name": "Nuffield Health Supplies", "country": "UK", "categories": ["medical_supplies", "cleaning_and_facilities"], "monthly_rate": 1650.0,
        "currency": "GBP", "status": "active", "compliance_agreement": "DPA", "contact_email": "procurement@nuffieldhealth.com"}
]

DEMO_USER = {
    "email": "profesor.demo@ejemplo.com",
    "full_name": "Profesor Demo",
    "password": "Demo-Proveedores-2026",
}


def seed_suppliers():
    if len(suppliers_table) > 0:
        print(
            f"⚠️ La base de datos ya tiene {len(suppliers_table)} proveedores. No se insertaron duplicados.")
        return

    now = datetime.now().isoformat()
    for supplier in SUPPLIERS_SEED:
        supplier["updated_at"] = now
        suppliers_table.insert(supplier)

    print(f"✅ Se insertaron {len(SUPPLIERS_SEED)} proveedores exitosamente.")


def seed_demo_user():
    try:
        from app.auth.schemas import UserCreate
        from app.auth.users import create_user, get_user_by_email
    except RuntimeError:
        print("⚠️  SECRET_KEY no configurada. No se creó el usuario demo.")
        return

    if get_user_by_email(DEMO_USER["email"]) is not None:
        print(f"ℹ️ El usuario demo ya existe: {DEMO_USER['email']}")
        return

    create_user(UserCreate(**DEMO_USER))
    print(f"✅ Usuario demo creado: {DEMO_USER['email']}")


def _configurar_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass


def main():
    _configurar_stdout()
    seed_suppliers()
    seed_demo_user()


if __name__ == "__main__":
    main()
