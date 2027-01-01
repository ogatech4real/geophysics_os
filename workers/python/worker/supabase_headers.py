"""Supabase API-key headers for trusted server-to-server requests."""
def service_headers(key: str) -> dict[str, str]:
    if key.startswith("sb_publishable_"):
        raise RuntimeError("A publishable Supabase key cannot be used for the worker")
    headers = {"apikey": key}
    # New opaque secret API keys are not JWTs. Legacy service-role JWTs
    # and the disposable fixture retain the existing Bearer behavior.
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    return headers
