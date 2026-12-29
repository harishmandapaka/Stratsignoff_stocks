"""The contract of the private stock tests: a change of the package must not break them.

tests/stock_test_contract.json lists what the private stock tests use from this package: imported names,
keyword arguments, command options, attributes and fields of the results, and texts of the output. The private
repository writes it with stock_tests/make_contract.py. When a test here fails, the change removes or renames
something that the stock tests use: keep the old name, or change the stock tests too and write the contract again.
"""
import argparse
import dataclasses
import importlib
import inspect
import json
import re
import unittest
from pathlib import Path

import stratsignoff
from stratsignoff import cli

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = json.loads((ROOT / "tests" / "stock_test_contract.json").read_text(encoding="utf-8"))
HINT = ("This change breaks the private stock tests. Keep these names, or change the stock tests and run "
        "stock_tests/make_contract.py: ")


def command_options():
    """{'covered-call': {'--prices', ...}, 'candles check': {...}} of the command line now."""
    holder = {}
    real = argparse.ArgumentParser.parse_args

    def grab(self, *a, **k):
        holder["p"] = self
        raise SystemExit(0)
    argparse.ArgumentParser.parse_args = grab
    try:
        cli.main(["demo"])
    except SystemExit:
        pass
    finally:
        argparse.ArgumentParser.parse_args = real
    out = {}

    def walk(p, prefix):
        for act in p._actions:
            if isinstance(act, argparse._SubParsersAction):
                for name, sub in act.choices.items():
                    key = f"{prefix} {name}".strip()
                    out[key] = {o for a in sub._actions for o in a.option_strings if o.startswith("--")}
                    walk(sub, key)
    walk(holder["p"], "")
    return out


def class_has(path, attr):
    """True when the class ``module.Class`` exists and has the attribute (member, dataclass field, or set in __init__)."""
    mod_name, _, cls_name = path.rpartition(".")
    try:
        obj = importlib.import_module(mod_name)
        for part in cls_name.split("."):
            obj = getattr(obj, part)
    except (ImportError, AttributeError):
        return False
    if hasattr(obj, attr) or (dataclasses.is_dataclass(obj) and attr in {f.name for f in dataclasses.fields(obj)}):
        return True
    for klass in obj.__mro__:
        init = klass.__dict__.get("__init__")
        if init is not None:
            try:
                if re.search(r"self\." + re.escape(attr) + r"\s*=", inspect.getsource(init)):
                    return True
            except (OSError, TypeError):
                pass
    return False


def missing_attributes(attributes):
    return [f"{path}.{a}" for a, paths in attributes.items() for path in paths if not class_has(path, a)]


def package_text():
    return "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "src" / "stratsignoff").rglob("*.py"))


# ---------------------------------------------------------------------------- the checks (each returns the problems)
def missing_imports(imports):
    out = []
    for mod, names in imports.items():
        try:
            m = importlib.import_module(mod)
        except ImportError:
            out.append(f"module {mod}")
            continue
        out += [f"{mod}.{n}" for n in names if not hasattr(m, n)]
    return out


def missing_keywords(keywords, imports):
    objs = {}
    for mod, names in imports.items():
        m = importlib.import_module(mod)
        objs.update({n: getattr(m, n) for n in names if hasattr(m, n)})
    out = []
    for name, args in keywords.items():
        obj = objs.get(name, getattr(stratsignoff, name, None))
        if obj is None:
            out.append(f"{name}()")
            continue
        params = inspect.signature(obj).parameters
        if any(p.kind is p.VAR_KEYWORD for p in params.values()):
            continue
        out += [f"{name}({a}=...)" for a in args if a not in params]
    return out


def missing_options(options, file_options, known):
    out = [f"{cmd} {o}" for cmd, opts in options.items() for o in opts if o not in known.get(cmd, set())]
    for f, spec in file_options.items():
        out += [f"{o} ({f}: none of {', '.join(spec['commands'])})" for o in spec["options"]
                if not any(o in known.get(c, set()) for c in spec["commands"])]
    return out


class StockTestContractTest(unittest.TestCase):
    def test_contract_is_complete(self):
        for k in ("imports", "keywords", "options", "file_options", "attributes", "fields", "texts"):
            self.assertIn(k, CONTRACT)
        self.assertIn("stratsignoff", CONTRACT["imports"])

    def test_imported_names_exist(self):
        bad = missing_imports(CONTRACT["imports"])
        self.assertFalse(bad, HINT + ", ".join(bad))

    def test_keyword_arguments_exist(self):
        bad = missing_keywords(CONTRACT["keywords"], CONTRACT["imports"])
        self.assertFalse(bad, HINT + ", ".join(bad))

    def test_command_options_exist(self):
        bad = missing_options(CONTRACT["options"], CONTRACT["file_options"], command_options())
        self.assertFalse(bad, HINT + ", ".join(bad))

    def test_result_attributes_exist(self):
        bad = missing_attributes(CONTRACT["attributes"])
        self.assertFalse(bad, HINT + ", ".join(bad))

    def test_result_fields_and_output_texts_exist(self):
        src = package_text()
        bad = [f'field "{k}"' for k in CONTRACT["fields"] if f'"{k}"' not in src]
        bad += [f"text {t!r}" for t in CONTRACT["texts"] if t not in src]
        self.assertFalse(bad, HINT + ", ".join(bad))


class ContractChecksFindBreaksTest(unittest.TestCase):
    """Each check finds a break (a name that the package does not have) and passes the names that exist."""

    def test_imports(self):
        self.assertEqual(missing_imports({"stratsignoff": ["check_covered_call", "no_such_name"]}),
                         ["stratsignoff.no_such_name"])
        self.assertEqual(missing_imports({"stratsignoff.no_such_module": ["x"]}), ["module stratsignoff.no_such_module"])
        self.assertEqual(missing_imports({"stratsignoff.call_check": ["check_covered_call"]}), [])

    def test_keywords(self):
        imports = {"stratsignoff": ["check_covered_call"]}
        self.assertEqual(missing_keywords({"check_covered_call": ["strike", "renamed_strike"]}, imports),
                         ["check_covered_call(renamed_strike=...)"])
        self.assertEqual(missing_keywords({"check_covered_call": ["strike", "expiration"]}, imports), [])

    def test_options(self):
        known = command_options()
        self.assertIn("--strike", known["call-check"])
        self.assertEqual(missing_options({"call-check": ["--strike", "--old-option"]}, {}, known),
                         ["call-check --old-option"])
        self.assertEqual(missing_options({}, {"g.py": {"commands": ["call-check"], "options": ["--nope"]}}, known),
                         ["--nope (g.py: none of call-check)"])
        self.assertEqual(missing_options({"candles check": ["--action"]}, {}, known), [])

    def test_attributes_and_texts(self):
        self.assertEqual(missing_attributes({"prob_above": ["stratsignoff.call_check.CallCheck",
                                                            "stratsignoff.call_check.RollIdea"]}), [])
        self.assertEqual(missing_attributes({"guard": ["stratsignoff.mcp_server.Server"]}), [])  # set in __init__
        self.assertEqual(missing_attributes({"no_such_attribute": ["stratsignoff.call_check.CallCheck"]}),
                         ["stratsignoff.call_check.CallCheck.no_such_attribute"])
        self.assertEqual(missing_attributes({"x": ["stratsignoff.call_check.NoSuchClass"]}),
                         ["stratsignoff.call_check.NoSuchClass.x"])
        src = package_text()
        self.assertIn("already at or above", src)
        self.assertNotIn("no such output text at all", src)


if __name__ == "__main__":
    unittest.main()
