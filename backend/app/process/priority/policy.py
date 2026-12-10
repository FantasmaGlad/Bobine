def shares_machine_with_browser() -> bool:
    """True on the profiles where the administration browser runs on the same machine as the backend."""
    from app.host.deployment import get_deployment_profile

    return get_deployment_profile() in ("windows", "macos", "linux-desktop")
