"""Small educational knowledge base for common laboratory tests.

IMPORTANT DESIGN NOTES
----------------------
* This is a *static* knowledge base written for education. It is NOT a live
  connection to MedlinePlus. The agent never calls a MedlinePlus API.
* Each entry links to the corresponding public MedlinePlus lab-test page so the
  user can read the authoritative source. The links were checked manually.
* Reference ranges are deliberately NOT stored. Ranges differ between
  laboratories, ages, sexes and methods, so the assistant tells users to use the
  range printed on their own lab report.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

MEDLINEPLUS_SOURCE = "MedlinePlus (U.S. National Library of Medicine)"
MEDLINEPLUS_LAB_TESTS_INDEX = "https://medlineplus.gov/lab-tests/"


@dataclass(frozen=True)
class LabTest:
    key: str
    name: str
    aliases: tuple[str, ...]
    purpose: str
    what_it_measures: str
    sample: str
    notes: tuple[str, ...] = field(default_factory=tuple)
    url: str = MEDLINEPLUS_LAB_TESTS_INDEX


LAB_TESTS: dict[str, LabTest] = {
    "cbc": LabTest(
        key="cbc",
        name="Complete Blood Count (CBC)",
        aliases=("cbc", "complete blood count", "full blood count", "blood cell count"),
        purpose=(
            "A group of tests that count and measure the cells in the blood. "
            "Clinicians use it as a broad check and to look into many different "
            "situations, such as tiredness, infection signs or bleeding."
        ),
        what_it_measures=(
            "Red blood cells, white blood cells (and their types), platelets, "
            "hemoglobin, hematocrit and red-cell indices such as MCV."
        ),
        sample="Blood drawn from a vein.",
        notes=(
            "Hemoglobin is usually reported as one part of a CBC.",
            "A CBC alone does not name a cause; clinicians combine it with symptoms and other tests.",
        ),
        url="https://medlineplus.gov/lab-tests/complete-blood-count-cbc/",
    ),
    "hemoglobin": LabTest(
        key="hemoglobin",
        name="Hemoglobin (Hb / Hgb)",
        aliases=("hemoglobin", "haemoglobin", "hgb", "hb"),
        purpose=(
            "Shows how much hemoglobin, the iron-rich protein in red blood cells "
            "that carries oxygen, is in the blood. It is often used to check for "
            "anemia or to follow it over time."
        ),
        what_it_measures="The amount of hemoglobin in a sample of blood.",
        sample="Blood drawn from a vein (often part of a CBC).",
        notes=(
            "A hemoglobin test is not the same as a hemoglobin A1C test, which relates to average blood glucose.",
        ),
        url="https://medlineplus.gov/lab-tests/hemoglobin-test/",
    ),
    "glucose": LabTest(
        key="glucose",
        name="Blood Glucose",
        aliases=("glucose", "blood glucose", "blood sugar", "fasting glucose", "fbs", "fpg", "random blood sugar"),
        purpose=(
            "Measures the amount of glucose (sugar) in the blood. It is used to "
            "check blood sugar levels and is one of the tests clinicians use when "
            "looking at diabetes or prediabetes."
        ),
        what_it_measures="The concentration of glucose in the blood at the time of sampling.",
        sample="Blood drawn from a vein or sometimes a finger-prick.",
        notes=(
            "There are several types (fasting, random, after a glucose drink, A1C). Fasting instructions depend on the type of test.",
            "Follow the preparation instructions given by your lab or clinician.",
        ),
        url="https://medlineplus.gov/lab-tests/blood-glucose-test/",
    ),
    "esr": LabTest(
        key="esr",
        name="Erythrocyte Sedimentation Rate (ESR, 'sed rate')",
        aliases=("esr", "sed rate", "sedimentation rate", "erythrocyte sedimentation rate", "westergren"),
        purpose=(
            "A blood test that can show whether there may be inflammation in the "
            "body. It cannot say which condition is causing inflammation."
        ),
        what_it_measures=(
            "How quickly red blood cells settle at the bottom of a test tube in one hour."
        ),
        sample="Blood drawn from a vein.",
        notes=(
            "ESR is a non-specific test: it is not used on its own to diagnose a particular condition.",
        ),
        url="https://medlineplus.gov/lab-tests/erythrocyte-sedimentation-rate-esr/",
    ),
    "vitamin_d": LabTest(
        key="vitamin_d",
        name="Vitamin D (25-hydroxyvitamin D)",
        aliases=("vitamin d", "vit d", "25-hydroxyvitamin d", "25(oh)d", "25 oh vitamin d", "calcidiol"),
        purpose=(
            "Measures the amount of vitamin D in the blood. Vitamin D helps the body "
            "absorb calcium for bones and teeth and supports muscles, nerves and the immune system."
        ),
        what_it_measures="Most commonly the 25(OH)D form of vitamin D in the blood.",
        sample="Blood drawn from a vein.",
        notes=(
            "Routine vitamin D testing is not recommended for everyone; a clinician decides whether it is useful.",
        ),
        url="https://medlineplus.gov/lab-tests/vitamin-d-test/",
    ),
    "cholesterol": LabTest(
        key="cholesterol",
        name="Cholesterol (lipid panel)",
        aliases=("cholesterol", "lipid panel", "lipid profile", "ldl", "hdl", "triglycerides", "triglyceride"),
        purpose=(
            "Measures different fats in the blood (total cholesterol, LDL, HDL and "
            "triglycerides) to help clinicians understand risk related to the heart and blood vessels."
        ),
        what_it_measures=(
            "Total cholesterol, LDL ('bad') cholesterol, HDL ('good') cholesterol and triglycerides."
        ),
        sample="Blood drawn from a vein. Fasting requirements vary, so follow your lab's instructions.",
        notes=(
            "Target levels depend on a person's age and other risk factors; a clinician helps set goals.",
        ),
        url="https://medlineplus.gov/lab-tests/cholesterol-levels/",
    ),
}


def _compile_patterns() -> dict[str, re.Pattern[str]]:
    patterns: dict[str, re.Pattern[str]] = {}
    for key, test in LAB_TESTS.items():
        alternatives = "|".join(re.escape(a) for a in sorted(test.aliases, key=len, reverse=True))
        # word boundaries so "hb" does not match inside other words
        patterns[key] = re.compile(rf"(?<![a-z0-9])(?:{alternatives})(?![a-z0-9])", re.IGNORECASE)
    return patterns


_PATTERNS = _compile_patterns()


def find_tests(text: str) -> list[LabTest]:
    """Return knowledge-base entries whose name or alias appears in ``text``."""
    return [LAB_TESTS[key] for key, pattern in _PATTERNS.items() if pattern.search(text or "")]


def format_context(tests: list[LabTest]) -> str:
    """Render matched entries as a plain-text block to give the model as context."""
    blocks = []
    for t in tests:
        lines = [
            f"TEST: {t.name}",
            f"Purpose: {t.purpose}",
            f"Measures: {t.what_it_measures}",
            f"Sample: {t.sample}",
        ]
        lines += [f"Note: {n}" for n in t.notes]
        lines.append(f"Reference page: {t.url}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def references_for(tests: list[LabTest]) -> list[dict[str, str]]:
    return [{"title": f"{t.name} - MedlinePlus", "url": t.url, "source": MEDLINEPLUS_SOURCE} for t in tests]
