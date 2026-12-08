"""Repository-relative locations of data and artefacts.

The path of the competition's test inputs is deliberately absent from this
module: it lives only in ``vnoise.infer``, the single module allowed to read
that file (SPEC AC2, test firewall).
"""

from pathlib import Path

# src/vnoise/io/paths.py -> io -> vnoise -> src -> repository root
ROOT = Path(__file__).resolve().parents[3]

RAW_ZINDI = ROOT / "data" / "raw" / "zindi"
SA_ZIP = RAW_ZINDI / "South_African_Real_Acoustics.zip"
SA_RAW = RAW_ZINDI / "sa"
SAMPLE_SUBMISSION = RAW_ZINDI / "sample_submission.csv"
STARTER_NOTEBOOK = RAW_ZINDI / "maritime_starter_notebook.ipynb"

VTUAD_RAW = ROOT / "data" / "raw" / "vtuad"
VTUAD_WAV = VTUAD_RAW / "strict_interval_wav" / "inclusion_4000_exclusion_6000"

VTUAD_BANK = ROOT / "data" / "processed" / "vtuad_bank"
SA_BG = ROOT / "data" / "processed" / "sa_bg"

COMPLIANCE = ROOT / "compliance"
MANIFESTS = COMPLIANCE / "manifests"
EVIDENCE = COMPLIANCE / "evidence"
CANDIDATES = ROOT / "candidates"
REPORTS = ROOT / "reports"
