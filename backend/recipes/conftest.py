import pytest


@pytest.fixture(autouse=True)
def fast_password_hashing(settings):
    # Tests don't need real security; real hashing stays on everywhere else
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]