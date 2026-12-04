ATTENTIVE_TIMEOUT = "attentive_timeout"
DEFAULT_CONFIG = "config_attentiveTimeout"
WRITE_SECURE_SETTINGS = "android.permission.WRITE_SECURE_SETTINGS"


def read() -> tuple[int | None, bool]:
    """Délai d'inattention effectif (réglage, sinon valeur du constructeur) et droit de le désactiver."""
    from com.chaquo.python import Python
    from java import jclass

    context = Python.getPlatform().getApplication()
    stored = jclass("android.provider.Settings$Secure").getString(context.getContentResolver(), ATTENTIVE_TIMEOUT)
    if stored is not None:
        timeout = int(str(stored))
    else:
        resources = jclass("android.content.res.Resources").getSystem()
        identifier = resources.getIdentifier(DEFAULT_CONFIG, "integer", "android")
        timeout = int(resources.getInteger(identifier)) if identifier else None
    granted = jclass("android.content.pm.PackageManager").PERMISSION_GRANTED
    return timeout, context.checkSelfPermission(WRITE_SECURE_SETTINGS) == granted
