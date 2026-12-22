import importlib
# from b.internal import secret
def dynamic():
    return importlib.import_module("b.internal").secret()
