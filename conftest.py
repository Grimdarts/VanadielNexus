# The player's own data folder is never a test folder. tests/conftest.py also blocks any read of it,
# so collecting it would stop the whole run.
collect_ignore = ["data"]
