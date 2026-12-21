"""Validate the raw results files against their JSON schemas.

docs/ecm_results_schema.json and docs/agg_results_schema.json describe the
measure-level (ecm_results.json) and portfolio-level (agg_results.json) results
that run.py writes to ./results. These tests validate the results committed by
the integration testing workflow to tests/integration_testing/results, and check
that the schemas reject results with unexpected structure, so that a change to
the results keys in run.py also requires the schemas to be updated.

ecm_results.json is stored with Git LFS; the ecm_results.json tests are skipped
when only the LFS pointer file has been checked out.
"""

import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft7Validator


# ============================================================================
# Constants
# ============================================================================

REPO_ROOT = Path(__file__).parent.parent
DOCS_DIR = REPO_ROOT / "docs"
RESULTS_DIR = REPO_ROOT / "tests" / "integration_testing" / "results"
ECM_SCHEMA_PATH = DOCS_DIR / "ecm_results_schema.json"
AGG_SCHEMA_PATH = DOCS_DIR / "agg_results_schema.json"
ECM_RESULTS_PATH = RESULTS_DIR / "ecm_results.json"
AGG_RESULTS_PATH = RESULTS_DIR / "agg_results.json"
LFS_POINTER_START = b"version https://git-lfs.github.com/spec/"


# ============================================================================
# Helpers
# ============================================================================

def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def error_messages(validator, instance):
    """Return readable messages for all validation errors."""
    return [
        "/".join(str(p) for p in err.absolute_path) + ": " + err.message
        for err in validator.iter_errors(instance)]


def first_ecm_name(ecm_results):
    """Return the name of the first ECM that has financial metrics."""
    return next(
        name for name, ecm in ecm_results.items()
        if name != "On-site Generation" and "Financial Metrics" in ecm)


def first_leaf_path(tree, path=()):
    """Return the keys leading to the first year series in a nested dict.

    Empty categories, which can be left over after empty results are
    removed, are skipped. Returns None if there is no year series.
    """
    if not isinstance(tree, dict) or not tree:
        return None
    if all(k.isdigit() for k in tree):
        return list(path)
    for key, subtree in tree.items():
        found = first_leaf_path(subtree, path + (key,))
        if found is not None:
            return found
    return None


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture(scope="module")
def ecm_validator():
    schema = load_json(ECM_SCHEMA_PATH)
    Draft7Validator.check_schema(schema)
    return Draft7Validator(schema)


@pytest.fixture(scope="module")
def agg_validator():
    schema = load_json(AGG_SCHEMA_PATH)
    Draft7Validator.check_schema(schema)
    return Draft7Validator(schema)


@pytest.fixture(scope="module")
def agg_results():
    return load_json(AGG_RESULTS_PATH)


@pytest.fixture(scope="module")
def ecm_results():
    with open(ECM_RESULTS_PATH, "rb") as f:
        if f.read(len(LFS_POINTER_START)) == LFS_POINTER_START:
            pytest.skip("ecm_results.json is a Git LFS pointer; run 'git lfs pull'")
    return load_json(ECM_RESULTS_PATH)


# ============================================================================
# agg_results.json
# ============================================================================

def test_agg_results_valid(agg_validator, agg_results):
    assert error_messages(agg_validator, agg_results) == []


def test_agg_results_unknown_metric_rejected(agg_validator, agg_results):
    bad = copy.deepcopy(agg_results)
    scenario = next(iter(bad["All ECMs"]["Markets and Savings (Overall)"].values()))
    scenario["Unknown Metric (MMBtu)"] = {"2030": 1.0}
    assert error_messages(agg_validator, bad)


def test_agg_results_missing_metric_rejected(agg_validator, agg_results):
    bad = copy.deepcopy(agg_results)
    scenario = next(iter(bad["All ECMs"]["Markets and Savings (Overall)"].values()))
    del scenario["Energy Savings (MMBtu)"]
    assert error_messages(agg_validator, bad)


def test_agg_results_bad_settings_rejected(agg_validator, agg_results):
    bad = copy.deepcopy(agg_results)
    bad["Output Resolution"] = "unknown"
    assert error_messages(agg_validator, bad)
    bad = copy.deepcopy(agg_results)
    bad["Energy Output Type"] = ["primary", "NA", "NA", "NA", "NA"]
    assert error_messages(agg_validator, bad)


def test_agg_results_bad_scenario_and_year_rejected(agg_validator, agg_results):
    bad = copy.deepcopy(agg_results)
    overall = bad["All ECMs"]["Markets and Savings (Overall)"]
    overall["Unknown scenario"] = next(iter(overall.values()))
    assert error_messages(agg_validator, bad)
    bad = copy.deepcopy(agg_results)
    scenario = next(iter(bad["All ECMs"]["Markets and Savings (Overall)"].values()))
    scenario["Energy Savings (MMBtu)"]["year 2030"] = 1.0
    assert error_messages(agg_validator, bad)


# ============================================================================
# ecm_results.json
# ============================================================================

def test_ecm_results_valid(ecm_validator, ecm_results):
    assert error_messages(ecm_validator, ecm_results) == []


def test_ecm_results_unknown_metric_rejected(ecm_validator, ecm_results):
    bad = copy.deepcopy(ecm_results)
    ecm = bad[first_ecm_name(bad)]
    next(iter(ecm["Markets and Savings (Overall)"].values()))[
        "Unknown Metric (MMBtu)"] = {"2030": 1.0}
    assert error_messages(ecm_validator, bad)


def test_ecm_results_unknown_financial_metric_rejected(ecm_validator, ecm_results):
    bad = copy.deepcopy(ecm_results)
    bad[first_ecm_name(bad)]["Financial Metrics"]["NPV ($)"] = {"2030": 1.0}
    assert error_messages(ecm_validator, bad)


def test_ecm_results_missing_filter_variable_rejected(ecm_validator, ecm_results):
    bad = copy.deepcopy(ecm_results)
    del bad[first_ecm_name(bad)]["Filter Variables"]["Applicable End Uses"]
    assert error_messages(ecm_validator, bad)


def test_ecm_results_unknown_end_use_rejected(ecm_validator, ecm_results):
    bad = copy.deepcopy(ecm_results)
    by_cat = next(iter(
        bad[first_ecm_name(bad)]["Markets and Savings (by Category)"].values()))
    metric = by_cat["Baseline Energy Use (MMBtu)"]
    region, bldg, end_use = first_leaf_path(metric)[:3]
    metric[region][bldg]["Unknown End Use"] = metric[region][bldg].pop(end_use)
    assert error_messages(ecm_validator, bad)


def test_ecm_results_unknown_onsite_key_rejected(ecm_validator, ecm_results):
    bad = copy.deepcopy(ecm_results)
    bad["On-site Generation"]["Unknown (MMBtu)"] = {"Overall": {"2030": 1.0}}
    assert error_messages(ecm_validator, bad)
