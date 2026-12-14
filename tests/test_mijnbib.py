import importlib.metadata
import importlib.resources
import subprocess


def test_mijnbib_available_imports():
    import mijnbib

    # make sure we don't expose too few, or too much
    # `cli` is only an attribute once `mijnbib.cli` was imported (e.g. by test_cli.py)
    imps = [i for i in dir(mijnbib) if not i.startswith("__") and i != "cli"]
    assert set(imps) == set(
        [
            "get_item_info",
            "MijnBibliotheek",
            "Loan",
            "Reservation",
            "Account",
            "ItemInfo",
            "ItemAccessError",
            "AuthenticationError",
            "PrivacyStatementRequiresApprovalError",
            "UnexpectedLoginRedirectError",
            "ExtendLoanError",
            "IncompatibleSourceError",
            "MijnbibError",
            "TemporarySiteError",
            # things we actually don't want to have exported
            "const",
            "errors",
            "mijnbibliotheek",
            "parsers",
            "models",
            "login_handlers",
            "importlib",
        ]
    )


def test_package_is_marked_as_typed():
    # PEP 561: without py.typed, type checkers ignore the inline type hints of users
    assert importlib.resources.files("mijnbib").joinpath("py.typed").is_file()


def test_cli():
    cproc = subprocess.run(["mijnbib", "--version"], capture_output=True, text=True)  # noqa: S603, S607, PLW1510
    ver = importlib.metadata.version("mijnbib")  # from pyproject.toml file
    assert f"mijnbib {ver}" in cproc.stdout
    assert cproc.returncode == 0

    cproc = subprocess.run(["mijnbib", "--help"])  # noqa: S603, S607, PLW1510
    assert cproc.returncode == 0
