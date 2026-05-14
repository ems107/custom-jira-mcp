"""Run once to store Jira credentials in Windows Credential Manager."""
import getpass
import keyring

SERVICE = "custom-jira-mcp"

fields = [
    ("url",       "Jira URL (e.g. https://tu-instancia.atlassian.net)"),
    ("email",     "Email de Jira"),
    ("api_token", "API Token de Jira"),
]

print("Introduce tus credenciales de Jira (se guardarán en Windows Credential Manager).\n")

for key, label in fields:
    current = keyring.get_password(SERVICE, key)
    hint = f" [{current}]" if current and key != "api_token" else (" [ya guardado]" if current else "")
    value = input(f"{label}{hint}: ").strip()
    if value:
        keyring.set_password(SERVICE, key, value)
        print(f"  ✓ {key} guardado.")
    elif current:
        print(f"  — {key} sin cambios.")
    else:
        print(f"  ✗ {key} no introducido, puede que el servidor falle.")

print("\nListo. Reinicia Claude Code para que los cambios surtan efecto.")
