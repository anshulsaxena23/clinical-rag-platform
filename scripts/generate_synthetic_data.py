"""Synthetic test data generator for Clinical RAG Platform.

Generates 12 synthetic lab reports (10 standard + 2 edge cases) and 3 generic
clinical practice guidelines, along with exact ground-truth JSON files.
All generated data is strictly synthetic with no real PHI.
"""

from __future__ import annotations

import json
import os
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pymupdf
from pydantic import BaseModel, Field
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Enforce deterministic PDF metadata timestamps
os.environ["SOURCE_DATE_EPOCH"] = "1700000000"
random.seed(42)

BASE_DIR = Path(__file__).resolve().parent.parent
REPORTS_DIR = BASE_DIR / "data" / "synthetic_reports"
REPORTS_GT_DIR = REPORTS_DIR / "ground_truth"
GUIDELINES_DIR = BASE_DIR / "data" / "clinical_guidelines"
GUIDELINES_GT_DIR = GUIDELINES_DIR / "ground_truth"


# =====================================================================
# Pydantic Ground Truth Schema
# =====================================================================


class KeyValueItem(BaseModel):
    test_name: str
    value: str
    unit: str
    reference_range: str
    page_number: int


class PageItem(BaseModel):
    page_number: int
    expected_phrases: list[str]


class GroundTruthSchema(BaseModel):
    filename: str
    document_type: str  # "lab_report" or "clinical_guideline"
    page_count: int
    has_text_layer: bool
    pages: list[PageItem]
    key_values: list[KeyValueItem] = Field(default_factory=list)


# =====================================================================
# ReportLab Canvas with Running Headers & Footers
# =====================================================================


class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas to dynamically compute and print total page count."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_header_footer(num_pages)
            super().showPage()
        super().save()

    def draw_header_footer(self, total_pages: int) -> None:
        self.saveState()
        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(colors.HexColor("#7F1D1D"))  # Alert red/burgundy

        header_text = getattr(self, "custom_header_text", "SYNTHETIC REPORT - NOT FOR CLINICAL USE")
        self.drawString(36, 762, header_text)

        self.setStrokeColor(colors.HexColor("#D1D5DB"))
        self.setLineWidth(0.5)
        self.line(36, 756, 576, 756)

        # Footer
        self.line(36, 42, 576, 42)
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#4B5563"))
        self.drawString(36, 30, "CONFIDENTIAL TEST DOCUMENT - FOR VALIDATION PURPOSES ONLY")
        self.drawRightString(576, 30, f"Page {self._pageNumber} of {total_pages}")
        self.restoreState()


class GuidelineCanvas(NumberedCanvas):
    custom_header_text = "SYNTHETIC - NOT FOR CLINICAL USE"


class LabReportCanvas(NumberedCanvas):
    custom_header_text = "SYNTHETIC REPORT - NOT FOR CLINICAL USE"


# =====================================================================
# Internal Data Transfer Objects
# =====================================================================


@dataclass
class TestSpec:
    name: str
    value: str
    unit: str
    ref_range: str
    flag: str = "NORMAL"


@dataclass
class PanelSpec:
    title: str
    tests: list[TestSpec]


def get_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    styles = {
        "title": ParagraphStyle(
            "DocTitle",
            parent=base["Heading1"],
            fontSize=15,
            leading=18,
            textColor=colors.HexColor("#1E3A8A"),
            spaceAfter=6,
        ),
        "subtitle": ParagraphStyle(
            "DocSubtitle",
            parent=base["Normal"],
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#4B5563"),
            spaceAfter=10,
        ),
        "h2": ParagraphStyle(
            "DocH2",
            parent=base["Heading2"],
            fontSize=11,
            leading=14,
            textColor=colors.HexColor("#1E40AF"),
            spaceBefore=8,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "DocBody",
            parent=base["Normal"],
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#1F2937"),
            spaceAfter=6,
        ),
        "cell": ParagraphStyle(
            "CellNormal",
            parent=base["Normal"],
            fontSize=8,
            leading=10,
            textColor=colors.HexColor("#111827"),
        ),
        "cell_bold": ParagraphStyle(
            "CellBold",
            parent=base["Normal"],
            fontSize=8,
            leading=10,
            fontName="Helvetica-Bold",
            textColor=colors.HexColor("#111827"),
        ),
        "cell_flag": ParagraphStyle(
            "CellFlag",
            parent=base["Normal"],
            fontSize=8,
            leading=10,
            fontName="Helvetica-Bold",
            textColor=colors.HexColor("#B91C1C"),
        ),
    }
    return styles


def build_patient_box(
    patient_name: str,
    patient_id: str,
    mrn: str,
    dob: str,
    collection_date: str,
    ordering_physician: str,
    styles: dict[str, ParagraphStyle],
) -> Table:
    data = [
        [
            Paragraph(f"<b>Patient Name:</b> {patient_name}", styles["cell"]),
            Paragraph(f"<b>Patient ID:</b> {patient_id}", styles["cell"]),
            Paragraph(f"<b>MRN:</b> {mrn}", styles["cell"]),
        ],
        [
            Paragraph(f"<b>DOB:</b> {dob} (SYNTHETIC)", styles["cell"]),
            Paragraph(f"<b>Collected:</b> {collection_date}", styles["cell"]),
            Paragraph(f"<b>Ordering MD:</b> {ordering_physician}", styles["cell"]),
        ],
    ]
    t = Table(data, colWidths=[180, 180, 180])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F3F4F6")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return t


def build_panel_table(panel: PanelSpec, styles: dict[str, ParagraphStyle]) -> Table:
    rows = [
        [
            Paragraph("<b>Test Name</b>", styles["cell_bold"]),
            Paragraph("<b>Result</b>", styles["cell_bold"]),
            Paragraph("<b>Reference Range</b>", styles["cell_bold"]),
            Paragraph("<b>Units</b>", styles["cell_bold"]),
            Paragraph("<b>Status</b>", styles["cell_bold"]),
        ]
    ]

    for test in panel.tests:
        status_style = styles["cell_flag"] if test.flag != "NORMAL" else styles["cell"]
        rows.append(
            [
                Paragraph(test.name, styles["cell"]),
                Paragraph(test.value, status_style),
                Paragraph(test.ref_range, styles["cell"]),
                Paragraph(test.unit, styles["cell"]),
                Paragraph(test.flag, status_style),
            ]
        )

    t = Table(rows, colWidths=[170, 80, 120, 80, 90], repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor("#1E40AF")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7EB")),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#F9FAFB")],
                ),
            ]
        )
    )
    return t


def build_split_panel_table(tests: list[TestSpec], styles: dict[str, ParagraphStyle]) -> Table:
    rows = [
        [
            Paragraph("<b>Test Name</b>", styles["cell_bold"]),
            Paragraph("<b>Result</b>", styles["cell_bold"]),
            Paragraph("<b>Reference Range</b>", styles["cell_bold"]),
            Paragraph("<b>Units</b>", styles["cell_bold"]),
            Paragraph("<b>Status</b>", styles["cell_bold"]),
        ]
    ]

    for test in tests:
        status_style = styles["cell_flag"] if test.flag != "NORMAL" else styles["cell"]
        rows.append(
            [
                Paragraph(test.name, styles["cell"]),
                Paragraph(test.value, status_style),
                Paragraph(test.ref_range, styles["cell"]),
                Paragraph(test.unit, styles["cell"]),
                Paragraph(test.flag, status_style),
            ]
        )

    t = Table(rows, colWidths=[170, 80, 120, 80, 90], repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#F8FAFC")],
                ),
            ]
        )
    )
    return t


# =====================================================================
# Canonical Panels Definition
# =====================================================================


def get_cbc_panel() -> PanelSpec:
    return PanelSpec(
        title="Complete Blood Count (CBC) with Differential",
        tests=[
            TestSpec("White Blood Cell Count (WBC)", "6.8", "10*3/uL", "4.5 - 11.0"),
            TestSpec("Red Blood Cell Count (RBC)", "4.75", "10*6/uL", "4.30 - 5.90"),
            TestSpec("Hemoglobin", "14.2", "g/dL", "13.5 - 17.5"),
            TestSpec("Hematocrit", "42.1", "%", "41.0 - 53.0"),
            TestSpec("Mean Corpuscular Volume (MCV)", "88.6", "fL", "80.0 - 100.0"),
            TestSpec("Mean Corpuscular Hemoglobin (MCH)", "29.9", "pg", "27.0 - 33.0"),
            TestSpec("Platelet Count", "245", "10*3/uL", "150 - 450"),
            TestSpec("Neutrophils Absolute", "4.1", "10*3/uL", "1.8 - 7.7"),
        ],
    )


def get_bmp_panel() -> PanelSpec:
    return PanelSpec(
        title="Basic Metabolic Panel (BMP)",
        tests=[
            TestSpec("Sodium", "140", "mmol/L", "136 - 145"),
            TestSpec("Potassium", "4.2", "mmol/L", "3.5 - 5.1"),
            TestSpec("Chloride", "102", "mmol/L", "98 - 107"),
            TestSpec("Carbon Dioxide (Bicarbonate)", "25", "mmol/L", "22 - 29"),
            TestSpec("Blood Urea Nitrogen (BUN)", "15", "mg/dL", "7 - 20"),
            TestSpec("Creatinine", "0.95", "mg/dL", "0.70 - 1.30"),
            TestSpec("Glucose", "92", "mg/dL", "70 - 99"),
            TestSpec("Calcium", "9.4", "mg/dL", "8.6 - 10.2"),
        ],
    )


def get_lipid_panel() -> PanelSpec:
    return PanelSpec(
        title="Lipid Panel",
        tests=[
            TestSpec("Total Cholesterol", "185", "mg/dL", "< 200"),
            TestSpec("Triglycerides", "140", "mg/dL", "< 150"),
            TestSpec("HDL Cholesterol", "52", "mg/dL", "> 40"),
            TestSpec("LDL Cholesterol (Calculated)", "105", "mg/dL", "< 100", flag="HIGH"),
            TestSpec("Non-HDL Cholesterol", "133", "mg/dL", "< 130", flag="HIGH"),
        ],
    )


def get_cmp_panel() -> PanelSpec:
    return PanelSpec(
        title="Comprehensive Metabolic Panel (CMP)",
        tests=[
            TestSpec("Sodium", "139", "mmol/L", "136 - 145"),
            TestSpec("Potassium", "4.4", "mmol/L", "3.5 - 5.1"),
            TestSpec("Chloride", "101", "mmol/L", "98 - 107"),
            TestSpec("Carbon Dioxide", "24", "mmol/L", "22 - 29"),
            TestSpec("BUN", "16", "mg/dL", "7 - 20"),
            TestSpec("Creatinine", "1.02", "mg/dL", "0.70 - 1.30"),
            TestSpec("Glucose", "96", "mg/dL", "70 - 99"),
            TestSpec("Calcium", "9.3", "mg/dL", "8.6 - 10.2"),
            TestSpec("Total Protein", "7.1", "g/dL", "6.3 - 8.2"),
            TestSpec("Albumin", "4.3", "g/dL", "3.5 - 5.0"),
            TestSpec("Total Bilirubin", "0.6", "mg/dL", "0.2 - 1.2"),
            TestSpec("Alkaline Phosphatase", "68", "U/L", "44 - 147"),
            TestSpec("AST (SGOT)", "22", "U/L", "10 - 40"),
            TestSpec("ALT (SGPT)", "26", "U/L", "9 - 46"),
        ],
    )


def get_renal_panel() -> PanelSpec:
    return PanelSpec(
        title="Renal Function Panel",
        tests=[
            TestSpec("Sodium", "141", "mmol/L", "136 - 145"),
            TestSpec("Potassium", "4.6", "mmol/L", "3.5 - 5.1"),
            TestSpec("Chloride", "103", "mmol/L", "98 - 107"),
            TestSpec("Carbon Dioxide", "23", "mmol/L", "22 - 29"),
            TestSpec("BUN", "24", "mg/dL", "7 - 20", flag="HIGH"),
            TestSpec("Creatinine", "1.45", "mg/dL", "0.70 - 1.30", flag="HIGH"),
            TestSpec("eGFR (Non-African American)", "52", "mL/min/1.73m2", "> 60", flag="LOW"),
            TestSpec("Glucose", "104", "mg/dL", "70 - 99", flag="HIGH"),
            TestSpec("Calcium", "9.1", "mg/dL", "8.6 - 10.2"),
            TestSpec("Phosphorus", "4.1", "mg/dL", "2.5 - 4.5"),
        ],
    )


def get_hepatic_panel() -> PanelSpec:
    return PanelSpec(
        title="Hepatic Function Panel",
        tests=[
            TestSpec("Total Protein", "6.9", "g/dL", "6.3 - 8.2"),
            TestSpec("Albumin", "4.1", "g/dL", "3.5 - 5.0"),
            TestSpec("Total Bilirubin", "1.4", "mg/dL", "0.2 - 1.2", flag="HIGH"),
            TestSpec("Direct Bilirubin", "0.4", "mg/dL", "0.0 - 0.3", flag="HIGH"),
            TestSpec("Alkaline Phosphatase", "112", "U/L", "44 - 147"),
            TestSpec("AST (SGOT)", "58", "U/L", "10 - 40", flag="HIGH"),
            TestSpec("ALT (SGPT)", "64", "U/L", "9 - 46", flag="HIGH"),
        ],
    )


def get_coag_panel() -> PanelSpec:
    return PanelSpec(
        title="Coagulation Panel",
        tests=[
            TestSpec("Prothrombin Time (PT)", "12.2", "sec", "11.0 - 13.5"),
            TestSpec("INR", "1.05", "ratio", "0.8 - 1.2"),
            TestSpec("Partial Thromboplastin Time (aPTT)", "31.4", "sec", "25.0 - 35.0"),
            TestSpec("Fibrinogen", "285", "mg/dL", "200 - 400"),
        ],
    )


# =====================================================================
# Report Generators
# =====================================================================


def generate_single_panel_report(
    filename: str,
    patient_num: int,
    panel: PanelSpec,
) -> None:
    pdf_path = REPORTS_DIR / filename
    json_path = REPORTS_GT_DIR / f"{Path(filename).stem}.json"

    styles = get_styles()
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=54,
        bottomMargin=54,
    )

    p_name = f"Test Patient {patient_num:03d}"
    p_id = f"SYN-{patient_num:04d}"
    mrn = f"MRN-{90000 + patient_num}"

    story: list[Any] = []
    story.append(Paragraph(f"<b>Laboratory Diagnostic Report</b> — {panel.title}", styles["title"]))
    story.append(
        Paragraph(
            "Synthetic Clinical Laboratory Services | CLIA # 99D0000000 (SYNTHETIC)",
            styles["subtitle"],
        )
    )
    story.append(
        build_patient_box(
            p_name,
            p_id,
            mrn,
            "1980-01-01",
            "2026-01-15",
            "Dr. Test Physician, MD",
            styles,
        )
    )
    story.append(Spacer(1, 14))
    story.append(build_panel_table(panel, styles))
    story.append(Spacer(1, 16))
    story.append(
        Paragraph(
            "<b>Lab Director Note:</b> All reference ranges represent synthetic normative data "
            "established for test verification. Verified by automated specimen flow analysis.",
            styles["body"],
        )
    )

    doc.build(story, canvasmaker=LabReportCanvas)

    # Build ground truth
    kv_items = [
        KeyValueItem(
            test_name=t.name,
            value=t.value,
            unit=t.unit,
            reference_range=t.ref_range,
            page_number=1,
        )
        for t in panel.tests
    ]

    expected_phrases = [
        p_name,
        p_id,
        "SYNTHETIC REPORT",
        panel.tests[0].name,
        panel.tests[-1].name,
    ]

    gt = GroundTruthSchema(
        filename=filename,
        document_type="lab_report",
        page_count=1,
        has_text_layer=True,
        pages=[PageItem(page_number=1, expected_phrases=expected_phrases)],
        key_values=kv_items,
    )

    with open(json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(gt.model_dump(), indent=2, sort_keys=True))


def generate_multi_page_report_07() -> None:
    filename = "synthetic_report_07_annual_multi.pdf"
    pdf_path = REPORTS_DIR / filename
    json_path = REPORTS_GT_DIR / f"{Path(filename).stem}.json"

    styles = get_styles()
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=54,
        bottomMargin=54,
    )

    p_name = "Test Patient 007"
    p_id = "SYN-0007"
    mrn = "MRN-90007"

    cbc = get_cbc_panel()
    bmp = get_bmp_panel()

    story: list[Any] = []
    # PAGE 1: Header + Patient Box + CBC
    story.append(Paragraph("<b>Annual Preventive Health Lab Report</b>", styles["title"]))
    story.append(
        Paragraph(
            "Encounter: Annual Preventive Physical | Synthetic Health Clinic",
            styles["subtitle"],
        )
    )
    story.append(
        build_patient_box(
            p_name,
            p_id,
            mrn,
            "1980-01-01",
            "2026-02-01",
            "Dr. Test Physician, MD",
            styles,
        )
    )
    story.append(Spacer(1, 14))
    story.append(Paragraph("<b>Section 1: Hematology Assessment</b>", styles["h2"]))
    story.append(build_panel_table(cbc, styles))

    # PAGE 2: BMP + Signature
    story.append(PageBreak())
    story.append(
        Paragraph("<b>Annual Preventive Health Lab Report (Continued)</b>", styles["title"])
    )
    story.append(
        Paragraph(
            f"Patient: {p_name} | ID: {p_id} | Collection Date: 2026-02-01",
            styles["subtitle"],
        )
    )
    story.append(Paragraph("<b>Section 2: Metabolic Chemistry Assessment</b>", styles["h2"]))
    story.append(build_panel_table(bmp, styles))
    story.append(Spacer(1, 16))
    story.append(
        Paragraph(
            "<b>Clinical Attestation:</b> Results electronically reviewed and signed off by "
            "Dr. Test Physician, MD on 2026-02-02 at 09:30 AM EST.",
            styles["body"],
        )
    )

    doc.build(story, canvasmaker=LabReportCanvas)

    kv_items = [
        KeyValueItem(
            test_name=t.name,
            value=t.value,
            unit=t.unit,
            reference_range=t.ref_range,
            page_number=1,
        )
        for t in cbc.tests
    ] + [
        KeyValueItem(
            test_name=t.name,
            value=t.value,
            unit=t.unit,
            reference_range=t.ref_range,
            page_number=2,
        )
        for t in bmp.tests
    ]

    gt = GroundTruthSchema(
        filename=filename,
        document_type="lab_report",
        page_count=2,
        has_text_layer=True,
        pages=[
            PageItem(
                page_number=1,
                expected_phrases=[p_name, p_id, "Hematology Assessment", cbc.tests[0].name],
            ),
            PageItem(
                page_number=2,
                expected_phrases=[
                    p_name,
                    p_id,
                    "Metabolic Chemistry Assessment",
                    bmp.tests[0].name,
                ],
            ),
        ],
        key_values=kv_items,
    )

    with open(json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(gt.model_dump(), indent=2, sort_keys=True))


def generate_multi_page_report_08() -> None:
    filename = "synthetic_report_08_cardio_meta.pdf"
    pdf_path = REPORTS_DIR / filename
    json_path = REPORTS_GT_DIR / f"{Path(filename).stem}.json"

    styles = get_styles()
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=54,
        bottomMargin=54,
    )

    p_name = "Test Patient 008"
    p_id = "SYN-0008"
    mrn = "MRN-90008"

    lipid = get_lipid_panel()
    cmp_panel = get_cmp_panel()

    story: list[Any] = []
    # Page 1: Lipid Panel
    story.append(Paragraph("<b>Cardiovascular & Metabolic Evaluation</b>", styles["title"]))
    story.append(
        Paragraph(
            "Department of Cardiology & Internal Medicine | Synthetic Medical Center",
            styles["subtitle"],
        )
    )
    story.append(
        build_patient_box(
            p_name,
            p_id,
            mrn,
            "1980-01-01",
            "2026-02-10",
            "Dr. Test Physician, MD",
            styles,
        )
    )
    story.append(Spacer(1, 14))
    story.append(Paragraph("<b>Primary Lipid Subfractions</b>", styles["h2"]))
    story.append(build_panel_table(lipid, styles))
    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "<b>Cardiovascular Risk Summary:</b> Moderate elevation in calculated LDL-C and "
            "non-HDL particles observed. Continued dietary optimization advised.",
            styles["body"],
        )
    )

    # Page 2: CMP
    story.append(PageBreak())
    story.append(
        Paragraph("<b>Cardiovascular & Metabolic Evaluation (Page 2)</b>", styles["title"])
    )
    story.append(
        Paragraph(
            f"Patient: {p_name} | ID: {p_id} | Specimen: Serum Chemistry",
            styles["subtitle"],
        )
    )
    story.append(Paragraph("<b>Comprehensive Metabolic Status</b>", styles["h2"]))
    story.append(build_panel_table(cmp_panel, styles))

    doc.build(story, canvasmaker=LabReportCanvas)

    kv_items = [
        KeyValueItem(
            test_name=t.name,
            value=t.value,
            unit=t.unit,
            reference_range=t.ref_range,
            page_number=1,
        )
        for t in lipid.tests
    ] + [
        KeyValueItem(
            test_name=t.name,
            value=t.value,
            unit=t.unit,
            reference_range=t.ref_range,
            page_number=2,
        )
        for t in cmp_panel.tests
    ]

    gt = GroundTruthSchema(
        filename=filename,
        document_type="lab_report",
        page_count=2,
        has_text_layer=True,
        pages=[
            PageItem(
                page_number=1,
                expected_phrases=[p_name, p_id, "Primary Lipid Subfractions", lipid.tests[0].name],
            ),
            PageItem(
                page_number=2,
                expected_phrases=[
                    p_name,
                    p_id,
                    "Comprehensive Metabolic Status",
                    cmp_panel.tests[0].name,
                ],
            ),
        ],
        key_values=kv_items,
    )

    with open(json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(gt.model_dump(), indent=2, sort_keys=True))


def generate_multi_page_report_09() -> None:
    filename = "synthetic_report_09_longitudinal.pdf"
    pdf_path = REPORTS_DIR / filename
    json_path = REPORTS_GT_DIR / f"{Path(filename).stem}.json"

    styles = get_styles()
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=54,
        bottomMargin=54,
    )

    p_name = "Test Patient 009"
    p_id = "SYN-0009"
    mrn = "MRN-90009"

    cbc_baseline = PanelSpec(
        title="Baseline Complete Blood Count (Encounter 1: 2026-01-05)",
        tests=[
            TestSpec("Hemoglobin", "11.2", "g/dL", "13.5 - 17.5", flag="LOW"),
            TestSpec("Hematocrit", "34.5", "%", "41.0 - 53.0", flag="LOW"),
            TestSpec("MCV", "74.2", "fL", "80.0 - 100.0", flag="LOW"),
            TestSpec("Platelet Count", "260", "10*3/uL", "150 - 450"),
        ],
    )

    cbc_followup = PanelSpec(
        title="Follow-Up Complete Blood Count (Encounter 2: 2026-03-05)",
        tests=[
            TestSpec("Hemoglobin", "13.6", "g/dL", "13.5 - 17.5"),
            TestSpec("Hematocrit", "40.8", "%", "41.0 - 53.0"),
            TestSpec("MCV", "82.5", "fL", "80.0 - 100.0"),
            TestSpec("Platelet Count", "252", "10*3/uL", "150 - 450"),
        ],
    )

    story: list[Any] = []
    # Page 1
    story.append(Paragraph("<b>Longitudinal Anemia Tracking Profile</b>", styles["title"]))
    story.append(
        Paragraph("Hematology Longitudinal Management Record", styles["subtitle"])
    )
    story.append(
        build_patient_box(
            p_name,
            p_id,
            mrn,
            "1980-01-01",
            "2026-01-05",
            "Dr. Test Physician, MD",
            styles,
        )
    )
    story.append(Spacer(1, 14))
    story.append(Paragraph(f"<b>{cbc_baseline.title}</b>", styles["h2"]))
    story.append(build_panel_table(cbc_baseline, styles))
    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "<b>Clinical Assessment (Page 1):</b> Patient presented with microcytic indices. "
            "Oral iron therapy initiated following baseline evaluation.",
            styles["body"],
        )
    )

    # Page 2
    story.append(PageBreak())
    story.append(
        Paragraph(
            "<b>Longitudinal Anemia Tracking Profile — 60-Day Reassessment</b>",
            styles["title"],
        )
    )
    story.append(
        Paragraph(
            f"Patient: {p_name} | ID: {p_id} | Encounter Date: 2026-03-05",
            styles["subtitle"],
        )
    )
    story.append(Paragraph(f"<b>{cbc_followup.title}</b>", styles["h2"]))
    story.append(build_panel_table(cbc_followup, styles))
    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "<b>Clinical Assessment (Page 2):</b> Significant resolution of anemia with "
            "normalization of hemoglobin (13.6 g/dL) and red cell indices.",
            styles["body"],
        )
    )

    doc.build(story, canvasmaker=LabReportCanvas)

    kv_items = [
        KeyValueItem(
            test_name=f"{t.name} (Baseline)",
            value=t.value,
            unit=t.unit,
            reference_range=t.ref_range,
            page_number=1,
        )
        for t in cbc_baseline.tests
    ] + [
        KeyValueItem(
            test_name=f"{t.name} (Follow-Up)",
            value=t.value,
            unit=t.unit,
            reference_range=t.ref_range,
            page_number=2,
        )
        for t in cbc_followup.tests
    ]

    gt = GroundTruthSchema(
        filename=filename,
        document_type="lab_report",
        page_count=2,
        has_text_layer=True,
        pages=[
            PageItem(
                page_number=1,
                expected_phrases=[p_name, p_id, "Baseline Complete Blood Count", "11.2"],
            ),
            PageItem(
                page_number=2,
                expected_phrases=[p_name, p_id, "Follow-Up Complete Blood Count", "13.6"],
            ),
        ],
        key_values=kv_items,
    )

    with open(json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(gt.model_dump(), indent=2, sort_keys=True))


def generate_multi_page_report_10() -> None:
    filename = "synthetic_report_10_inpatient_summary.pdf"
    pdf_path = REPORTS_DIR / filename
    json_path = REPORTS_GT_DIR / f"{Path(filename).stem}.json"

    styles = get_styles()
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=54,
        bottomMargin=54,
    )

    p_name = "Test Patient 010"
    p_id = "SYN-0010"
    mrn = "MRN-90010"

    cbc = get_cbc_panel()
    bmp = get_bmp_panel()
    lipid = get_lipid_panel()
    coag = get_coag_panel()

    story: list[Any] = []
    # Page 1: Inpatient Summary Header + CBC
    story.append(Paragraph("<b>Inpatient Discharge Diagnostic Summary</b>", styles["title"]))
    story.append(
        Paragraph("Unit: Acute Inpatient Medicine | Floor 4W", styles["subtitle"])
    )
    story.append(
        build_patient_box(
            p_name,
            p_id,
            mrn,
            "1980-01-01",
            "2026-03-10",
            "Dr. Test Physician, MD",
            styles,
        )
    )
    story.append(Spacer(1, 14))
    story.append(Paragraph("<b>Module 1: Complete Blood Count</b>", styles["h2"]))
    story.append(build_panel_table(cbc, styles))

    # Page 2: BMP + Lipid
    story.append(PageBreak())
    story.append(
        Paragraph(
            "<b>Inpatient Discharge Diagnostic Summary (Module 2)</b>",
            styles["title"],
        )
    )
    story.append(
        Paragraph(
            f"Patient: {p_name} | ID: {p_id} | Admission Encounter: 90010-IP",
            styles["subtitle"],
        )
    )
    story.append(Paragraph("<b>Module 2A: Basic Metabolic Panel</b>", styles["h2"]))
    story.append(build_panel_table(bmp, styles))
    story.append(Spacer(1, 12))
    story.append(Paragraph("<b>Module 2B: Lipid Fractions</b>", styles["h2"]))
    story.append(build_panel_table(lipid, styles))

    # Page 3: Coagulation
    story.append(PageBreak())
    story.append(
        Paragraph(
            "<b>Inpatient Discharge Diagnostic Summary (Module 3)</b>",
            styles["title"],
        )
    )
    story.append(
        Paragraph(
            f"Patient: {p_name} | ID: {p_id} | Specimen: Citrated Plasma",
            styles["subtitle"],
        )
    )
    story.append(Paragraph("<b>Module 3: Coagulation Profile</b>", styles["h2"]))
    story.append(build_panel_table(coag, styles))
    story.append(Spacer(1, 18))
    story.append(
        Paragraph(
            "<b>Discharge Laboratory Attestation:</b> All panel parameters reviewed. "
            "No acute critical values present at the time of discharge clearance.",
            styles["body"],
        )
    )

    doc.build(story, canvasmaker=LabReportCanvas)

    kv_items = (
        [
            KeyValueItem(
                test_name=t.name,
                value=t.value,
                unit=t.unit,
                reference_range=t.ref_range,
                page_number=1,
            )
            for t in cbc.tests
        ]
        + [
            KeyValueItem(
                test_name=t.name,
                value=t.value,
                unit=t.unit,
                reference_range=t.ref_range,
                page_number=2,
            )
            for t in bmp.tests
        ]
        + [
            KeyValueItem(
                test_name=t.name,
                value=t.value,
                unit=t.unit,
                reference_range=t.ref_range,
                page_number=2,
            )
            for t in lipid.tests
        ]
        + [
            KeyValueItem(
                test_name=t.name,
                value=t.value,
                unit=t.unit,
                reference_range=t.ref_range,
                page_number=3,
            )
            for t in coag.tests
        ]
    )

    gt = GroundTruthSchema(
        filename=filename,
        document_type="lab_report",
        page_count=3,
        has_text_layer=True,
        pages=[
            PageItem(
                page_number=1,
                expected_phrases=[p_name, p_id, "Complete Blood Count", cbc.tests[0].name],
            ),
            PageItem(
                page_number=2,
                expected_phrases=[
                    p_name,
                    p_id,
                    "Basic Metabolic Panel",
                    "Lipid Fractions",
                ],
            ),
            PageItem(
                page_number=3,
                expected_phrases=[
                    p_name,
                    p_id,
                    "Coagulation Profile",
                    "Discharge Laboratory Attestation",
                ],
            ),
        ],
        key_values=kv_items,
    )

    with open(json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(gt.model_dump(), indent=2, sort_keys=True))


# =====================================================================
# Edge Cases
# =====================================================================


def generate_edge_split_table_report() -> None:
    filename = "synthetic_report_edge_split_table.pdf"
    pdf_path = REPORTS_DIR / filename
    json_path = REPORTS_GT_DIR / f"{Path(filename).stem}.json"

    styles = get_styles()
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=54,
        bottomMargin=54,
    )

    p_name = "Test Patient 011"
    p_id = "SYN-0011"
    mrn = "MRN-90011"

    # 24 biomarkers designed to cleanly split: rows 1-18 on page 1, rows 19-24 on page 2
    raw_tests = [
        TestSpec("Serum Osmolality", "292", "mOsm/kg", "275 - 295"),
        TestSpec("Anion Gap", "11", "mmol/L", "8 - 16"),
        TestSpec("Total Protein", "7.0", "g/dL", "6.0 - 8.3"),
        TestSpec("Albumin", "4.2", "g/dL", "3.5 - 5.0"),
        TestSpec("Globulin (Calculated)", "2.8", "g/dL", "2.0 - 3.5"),
        TestSpec("A/G Ratio", "1.5", "ratio", "1.1 - 2.5"),
        TestSpec("Total Bilirubin", "0.7", "mg/dL", "0.2 - 1.2"),
        TestSpec("Direct Bilirubin", "0.2", "mg/dL", "0.0 - 0.3"),
        TestSpec("Indirect Bilirubin", "0.5", "mg/dL", "0.2 - 0.8"),
        TestSpec("Alkaline Phosphatase", "74", "U/L", "44 - 147"),
        TestSpec("Gamma-Glutamyl Transferase (GGT)", "28", "U/L", "9 - 48"),
        TestSpec("Lactate Dehydrogenase (LDH)", "165", "U/L", "140 - 280"),
        TestSpec("Creatine Kinase (Total)", "95", "U/L", "30 - 200"),
        TestSpec("Uric Acid", "5.4", "mg/dL", "3.5 - 7.2"),
        TestSpec("Magnesium", "2.1", "mg/dL", "1.7 - 2.2"),
        TestSpec("Phosphorus", "3.6", "mg/dL", "2.5 - 4.5"),
        TestSpec("Iron (Total)", "88", "ug/dL", "60 - 170"),
        TestSpec("Total Iron Binding Capacity (TIBC)", "310", "ug/dL", "240 - 450"),
        # The following tests overflow onto Page 2
        TestSpec("Transferrin Saturation", "28.4", "%", "20.0 - 50.0"),
        TestSpec("Ferritin", "145", "ng/mL", "30 - 400"),
        TestSpec("Thyroid Stimulating Hormone (TSH)", "2.15", "uIU/mL", "0.45 - 4.50"),
        TestSpec("Free Thyroxine (Free T4)", "1.22", "ng/dL", "0.82 - 1.77"),
        TestSpec("Total Triiodothyronine (T3)", "118", "ng/dL", "71 - 180"),
        TestSpec("High Sensitivity CRP", "0.8", "mg/L", "< 1.0"),
    ]

    story: list[Any] = []
    story.append(
        Paragraph("<b>Extended Biomarker Screening Panel</b>", styles["title"])
    )
    story.append(
        Paragraph(
            "Clinical Edge Case Testing: Table Pagination Across Page Boundaries",
            styles["subtitle"],
        )
    )
    story.append(
        build_patient_box(
            p_name,
            p_id,
            mrn,
            "1980-01-01",
            "2026-03-12",
            "Dr. Test Physician, MD",
            styles,
        )
    )
    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "<b>Order Indication:</b> Comprehensive baseline biomarker validation. "
            "Continuous multi-analyte tabular output.",
            styles["body"],
        )
    )
    story.append(Spacer(1, 10))
    story.append(build_split_panel_table(raw_tests, styles))

    doc.build(story, canvasmaker=LabReportCanvas)

    # Programmatically inspect PyMuPDF output to verify exact page placement per test
    pdoc = pymupdf.open(str(pdf_path))
    page_count = len(pdoc)

    kv_items: list[KeyValueItem] = []
    page_phrase_map: dict[int, list[str]] = {p: [] for p in range(1, page_count + 1)}

    for test in raw_tests:
        found_page = 1
        for p_idx in range(page_count):
            page_text = pdoc[p_idx].get_text()
            if test.name in page_text:
                found_page = p_idx + 1
                break
        kv_items.append(
            KeyValueItem(
                test_name=test.name,
                value=test.value,
                unit=test.unit,
                reference_range=test.ref_range,
                page_number=found_page,
            )
        )
        page_phrase_map[found_page].append(test.name)

    pdoc.close()

    gt_pages = [
        PageItem(
            page_number=p,
            expected_phrases=[p_name, p_id] + page_phrase_map[p][:4]
            if p == 1
            else page_phrase_map[p][:4],
        )
        for p in range(1, page_count + 1)
    ]

    gt = GroundTruthSchema(
        filename=filename,
        document_type="lab_report",
        page_count=page_count,
        has_text_layer=True,
        pages=gt_pages,
        key_values=kv_items,
    )

    with open(json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(gt.model_dump(), indent=2, sort_keys=True))


def generate_edge_scanned_report() -> None:
    filename = "synthetic_report_edge_scanned.pdf"
    pdf_path = REPORTS_DIR / filename
    temp_vector_path = REPORTS_DIR / "_temp_vector_scanned.pdf"
    json_path = REPORTS_GT_DIR / f"{Path(filename).stem}.json"

    styles = get_styles()
    doc = SimpleDocTemplate(
        str(temp_vector_path),
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=54,
        bottomMargin=54,
    )

    p_name = "Test Patient 012"
    p_id = "SYN-0012"
    mrn = "MRN-90012"

    cbc = get_cbc_panel()

    story: list[Any] = []
    story.append(
        Paragraph("<b>Legacy Scanned Diagnostic Paper Chart</b>", styles["title"])
    )
    story.append(
        Paragraph(
            "Archival Record — Digitized Optical Scanning Emulation",
            styles["subtitle"],
        )
    )
    story.append(
        build_patient_box(
            p_name,
            p_id,
            mrn,
            "1980-01-01",
            "2026-03-15",
            "Dr. Test Physician, MD",
            styles,
        )
    )
    story.append(Spacer(1, 14))
    story.append(build_panel_table(cbc, styles))
    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "<b>Scanned Records Notice:</b> Hardcopy medical chart scanned at document intake. "
            "Original paper document filed in offsite medical archives.",
            styles["body"],
        )
    )

    doc.build(story, canvasmaker=LabReportCanvas)

    # Convert vector PDF into a 100% rasterized image-only PDF with deterministic metadata
    src_doc = pymupdf.open(str(temp_vector_path))
    temp_img_path = REPORTS_DIR / "_temp_scanned_page.png"
    pix = src_doc[0].get_pixmap(dpi=150)
    pix.save(str(temp_img_path))
    src_doc.close()

    c = canvas.Canvas(str(pdf_path), pagesize=letter)
    c.drawImage(str(temp_img_path), 0, 0, width=letter[0], height=letter[1])
    c.save()

    # Clean up temporary files
    if temp_vector_path.exists():
        temp_vector_path.unlink()
    if temp_img_path.exists():
        temp_img_path.unlink()

    # Ground truth records has_text_layer = False
    kv_items = [
        KeyValueItem(
            test_name=t.name,
            value=t.value,
            unit=t.unit,
            reference_range=t.ref_range,
            page_number=1,
        )
        for t in cbc.tests
    ]

    gt = GroundTruthSchema(
        filename=filename,
        document_type="lab_report",
        page_count=1,
        has_text_layer=False,
        pages=[
            PageItem(
                page_number=1,
                expected_phrases=[
                    p_name,
                    p_id,
                    "Legacy Scanned Diagnostic Paper Chart",
                    "Hemoglobin",
                ],
            )
        ],
        key_values=kv_items,
    )

    with open(json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(gt.model_dump(), indent=2, sort_keys=True))


# =====================================================================
# Clinical Guidelines Generators (Generic, Original Texts)
# =====================================================================


def generate_guideline_01_hemoglobin() -> None:
    filename = "guideline_hemoglobin_interpretation.pdf"
    pdf_path = GUIDELINES_DIR / filename
    json_path = GUIDELINES_GT_DIR / f"{Path(filename).stem}.json"

    styles = get_styles()
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=54,
        bottomMargin=54,
    )

    story: list[Any] = []
    story.append(
        Paragraph(
            "<b>Clinical Practice Guideline: Adult Hemoglobin Evaluation</b>",
            styles["title"],
        )
    )
    story.append(
        Paragraph(
            "Document ID: CPG-HEM-001 | Version: 2.1 | Synthetic Practice Document",
            styles["subtitle"],
        )
    )

    story.append(Paragraph("<b>1. Purpose & Scope</b>", styles["h2"]))
    story.append(
        Paragraph(
            "This guideline provides standard synthetic reference thresholds for evaluating adult "
            "hemoglobin levels, classifying anemia severity, and establishing consistent clinical "
            "triggers for further diagnostic workup. All parameters are defined for synthetic test "
            "validation.",
            styles["body"],
        )
    )

    story.append(Paragraph("<b>2. Normative Reference Intervals</b>", styles["h2"]))
    table_data = [
        [
            Paragraph("<b>Patient Population</b>", styles["cell_bold"]),
            Paragraph("<b>Target Reference Interval</b>", styles["cell_bold"]),
            Paragraph("<b>Clinical Unit</b>", styles["cell_bold"]),
        ],
        [
            Paragraph("Adult Males (>= 18 years)", styles["cell"]),
            Paragraph("13.5 - 17.5", styles["cell"]),
            Paragraph("g/dL", styles["cell"]),
        ],
        [
            Paragraph("Adult Females (Non-pregnant, >= 18 years)", styles["cell"]),
            Paragraph("12.0 - 15.5", styles["cell"]),
            Paragraph("g/dL", styles["cell"]),
        ],
    ]
    t1 = Table(table_data, colWidths=[200, 180, 140])
    t1.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t1)
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>3. Classification of Anemia Severity</b>", styles["h2"]))
    anemia_data = [
        [
            Paragraph("<b>Severity Tier</b>", styles["cell_bold"]),
            Paragraph("<b>Hemoglobin Level Threshold</b>", styles["cell_bold"]),
            Paragraph("<b>Clinical Action Trigger</b>", styles["cell_bold"]),
        ],
        [
            Paragraph("Mild Anemia", styles["cell"]),
            Paragraph("10.0 - 11.9 g/dL (Females) / 10.0 - 13.4 g/dL (Males)", styles["cell"]),
            Paragraph("Dietary assessment, iron indices, stool occult testing", styles["cell"]),
        ],
        [
            Paragraph("Moderate Anemia", styles["cell"]),
            Paragraph("8.0 - 9.9 g/dL", styles["cell"]),
            Paragraph("Comprehensive hematology evaluation, ferritin, B12/folate", styles["cell"]),
        ],
        [
            Paragraph("Severe Anemia", styles["cell_flag"]),
            Paragraph("< 8.0 g/dL", styles["cell_flag"]),
            Paragraph("Urgent hospital or transfusion consideration", styles["cell_flag"]),
        ],
    ]
    t2 = Table(anemia_data, colWidths=[130, 200, 190])
    t2.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t2)
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>4. Clinical Workup Recommendations</b>", styles["h2"]))
    story.append(
        Paragraph(
            "When hemoglobin falls below the sex-adjusted lower limit of normal, clinicians "
            "should order a complete blood count with mean corpuscular volume (MCV) and serum "
            "ferritin. Microcytic anemia (MCV < 80 fL) warrants iron deficiency exclusion, while "
            "macrocytic presentations (MCV > 100 fL) require evaluation for B12 deficiency or "
            "alcohol exposure.",
            styles["body"],
        )
    )

    doc.build(story, canvasmaker=GuidelineCanvas)

    gt_kvs = [
        KeyValueItem(
            test_name="Adult Male Hemoglobin Lower Bound",
            value="13.5",
            unit="g/dL",
            reference_range="13.5 - 17.5",
            page_number=1,
        ),
        KeyValueItem(
            test_name="Adult Female Hemoglobin Lower Bound",
            value="12.0",
            unit="g/dL",
            reference_range="12.0 - 15.5",
            page_number=1,
        ),
        KeyValueItem(
            test_name="Severe Anemia Upper Threshold",
            value="8.0",
            unit="g/dL",
            reference_range="< 8.0",
            page_number=1,
        ),
    ]

    gt = GroundTruthSchema(
        filename=filename,
        document_type="clinical_guideline",
        page_count=1,
        has_text_layer=True,
        pages=[
            PageItem(
                page_number=1,
                expected_phrases=[
                    "Adult Hemoglobin Evaluation",
                    "CPG-HEM-001",
                    "Severe Anemia",
                    "13.5 - 17.5",
                    "SYNTHETIC - NOT FOR CLINICAL USE",
                ],
            )
        ],
        key_values=gt_kvs,
    )

    with open(json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(gt.model_dump(), indent=2, sort_keys=True))


def generate_guideline_02_lipids() -> None:
    filename = "guideline_lipid_management_targets.pdf"
    pdf_path = GUIDELINES_DIR / filename
    json_path = GUIDELINES_GT_DIR / f"{Path(filename).stem}.json"

    styles = get_styles()
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=54,
        bottomMargin=54,
    )

    story: list[Any] = []
    story.append(
        Paragraph(
            "<b>Clinical Practice Guideline: Dyslipidemia Management Targets</b>",
            styles["title"],
        )
    )
    story.append(
        Paragraph(
            "Document ID: CPG-LIP-002 | Version: 1.4 | Synthetic Practice Document",
            styles["subtitle"],
        )
    )

    story.append(Paragraph("<b>1. Principle Overview</b>", styles["h2"]))
    story.append(
        Paragraph(
            "Atherosclerotic cardiovascular risk reduction requires target-driven management of "
            "circulating low-density lipoprotein cholesterol (LDL-C) and non-high-density "
            "lipoprotein cholesterol (non-HDL-C). This synthetic guideline specifies target strata "
            "for risk classification.",
            styles["body"],
        )
    )

    story.append(Paragraph("<b>2. Primary Lipid Target Thresholds</b>", styles["h2"]))
    lipid_targets = [
        [
            Paragraph("<b>Analyte Component</b>", styles["cell_bold"]),
            Paragraph("<b>Target Reference Level</b>", styles["cell_bold"]),
            Paragraph("<b>Unit</b>", styles["cell_bold"]),
            Paragraph("<b>Clinical Classification</b>", styles["cell_bold"]),
        ],
        [
            Paragraph("Total Cholesterol", styles["cell"]),
            Paragraph("< 200", styles["cell"]),
            Paragraph("mg/dL", styles["cell"]),
            Paragraph("Desirable Baseline", styles["cell"]),
        ],
        [
            Paragraph("LDL Cholesterol (Standard Risk)", styles["cell"]),
            Paragraph("< 100", styles["cell"]),
            Paragraph("mg/dL", styles["cell"]),
            Paragraph("Optimal Target", styles["cell"]),
        ],
        [
            Paragraph("LDL Cholesterol (High Risk)", styles["cell_flag"]),
            Paragraph("< 70", styles["cell_flag"]),
            Paragraph("mg/dL", styles["cell_flag"]),
            Paragraph("Secondary Prevention Target", styles["cell_flag"]),
        ],
        [
            Paragraph("HDL Cholesterol (Male)", styles["cell"]),
            Paragraph("> 40", styles["cell"]),
            Paragraph("mg/dL", styles["cell"]),
            Paragraph("Protective Range", styles["cell"]),
        ],
        [
            Paragraph("HDL Cholesterol (Female)", styles["cell"]),
            Paragraph("> 50", styles["cell"]),
            Paragraph("mg/dL", styles["cell"]),
            Paragraph("Protective Range", styles["cell"]),
        ],
        [
            Paragraph("Triglycerides", styles["cell"]),
            Paragraph("< 150", styles["cell"]),
            Paragraph("mg/dL", styles["cell"]),
            Paragraph("Normal Fasting Range", styles["cell"]),
        ],
    ]
    t = Table(lipid_targets, colWidths=[150, 110, 80, 180])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>3. Re-assessment Monitoring Cadence</b>", styles["h2"]))
    story.append(
        Paragraph(
            "Patients initiated on lipid-lowering pharmacotherapy should receive a follow-up "
            "fasting lipid profile at 6 to 12 weeks. Once stable target levels are achieved, "
            "ongoing monitoring is recommended every 12 months in asymptomatic patients.",
            styles["body"],
        )
    )

    doc.build(story, canvasmaker=GuidelineCanvas)

    gt_kvs = [
        KeyValueItem(
            test_name="Optimal Standard LDL-C Target",
            value="100",
            unit="mg/dL",
            reference_range="< 100",
            page_number=1,
        ),
        KeyValueItem(
            test_name="High Risk Secondary Prevention LDL-C Target",
            value="70",
            unit="mg/dL",
            reference_range="< 70",
            page_number=1,
        ),
        KeyValueItem(
            test_name="Normal Fasting Triglycerides",
            value="150",
            unit="mg/dL",
            reference_range="< 150",
            page_number=1,
        ),
    ]

    gt = GroundTruthSchema(
        filename=filename,
        document_type="clinical_guideline",
        page_count=1,
        has_text_layer=True,
        pages=[
            PageItem(
                page_number=1,
                expected_phrases=[
                    "Dyslipidemia Management Targets",
                    "CPG-LIP-002",
                    "LDL Cholesterol",
                    "SYNTHETIC - NOT FOR CLINICAL USE",
                ],
            )
        ],
        key_values=gt_kvs,
    )

    with open(json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(gt.model_dump(), indent=2, sort_keys=True))


def generate_guideline_03_metabolic() -> None:
    filename = "guideline_metabolic_electrolyte_evaluation.pdf"
    pdf_path = GUIDELINES_DIR / filename
    json_path = GUIDELINES_GT_DIR / f"{Path(filename).stem}.json"

    styles = get_styles()
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=54,
        bottomMargin=54,
    )

    story: list[Any] = []

    # PAGE 1: Electrolyte Homeostasis
    story.append(
        Paragraph(
            "<b>Clinical Practice Guideline: Metabolic & Electrolyte Homeostasis</b>",
            styles["title"],
        )
    )
    story.append(
        Paragraph(
            "Document ID: CPG-MET-003 | Page 1 of 2: Serum Electrolyte Parameters",
            styles["subtitle"],
        )
    )
    story.append(Paragraph("<b>1. Electrolyte Core Intervals and Alert Triggers</b>", styles["h2"]))
    story.append(
        Paragraph(
            "Electrolyte balance is vital for neuromuscular transmission and hemodynamic "
            "stability. The following synthetic reference ranges define standard and critical "
            "alert triggers.",
            styles["body"],
        )
    )

    elyte_data = [
        [
            Paragraph("<b>Electrolyte</b>", styles["cell_bold"]),
            Paragraph("<b>Normal Reference</b>", styles["cell_bold"]),
            Paragraph("<b>Critical Low</b>", styles["cell_bold"]),
            Paragraph("<b>Critical High</b>", styles["cell_bold"]),
            Paragraph("<b>Unit</b>", styles["cell_bold"]),
        ],
        [
            Paragraph("Serum Sodium (Na)", styles["cell"]),
            Paragraph("136 - 145", styles["cell"]),
            Paragraph("< 120", styles["cell_flag"]),
            Paragraph("> 160", styles["cell_flag"]),
            Paragraph("mmol/L", styles["cell"]),
        ],
        [
            Paragraph("Serum Potassium (K)", styles["cell"]),
            Paragraph("3.5 - 5.1", styles["cell"]),
            Paragraph("< 2.8", styles["cell_flag"]),
            Paragraph("> 6.2", styles["cell_flag"]),
            Paragraph("mmol/L", styles["cell"]),
        ],
        [
            Paragraph("Serum Chloride (Cl)", styles["cell"]),
            Paragraph("98 - 107", styles["cell"]),
            Paragraph("< 80", styles["cell_flag"]),
            Paragraph("> 120", styles["cell_flag"]),
            Paragraph("mmol/L", styles["cell"]),
        ],
        [
            Paragraph("Bicarbonate (CO2)", styles["cell"]),
            Paragraph("22 - 29", styles["cell"]),
            Paragraph("< 12", styles["cell_flag"]),
            Paragraph("> 40", styles["cell_flag"]),
            Paragraph("mmol/L", styles["cell"]),
        ],
    ]
    t1 = Table(elyte_data, colWidths=[120, 110, 95, 95, 80])
    t1.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t1)
    story.append(Spacer(1, 12))
    story.append(
        Paragraph(
            "<b>Clinical Action:</b> Values meeting critical criteria require immediate laboratory "
            "telephonic notification to the responsible ordering physician within 30 minutes.",
            styles["body"],
        )
    )

    # PAGE 2: Renal and Glycemic Biomarkers
    story.append(PageBreak())
    story.append(
        Paragraph(
            "<b>Clinical Practice Guideline: Metabolic Homeostasis (Renal & Glycemic)</b>",
            styles["title"],
        )
    )
    story.append(
        Paragraph(
            "Document ID: CPG-MET-003 | Page 2 of 2: Renal Biomarkers & Fasting Glucose",
            styles["subtitle"],
        )
    )
    story.append(Paragraph("<b>2. Renal Biomarkers & Glycemic Classification</b>", styles["h2"]))

    renal_data = [
        [
            Paragraph("<b>Biomarker</b>", styles["cell_bold"]),
            Paragraph("<b>Normal Reference</b>", styles["cell_bold"]),
            Paragraph("<b>Clinical Unit</b>", styles["cell_bold"]),
            Paragraph("<b>Diagnostic Interpretation</b>", styles["cell_bold"]),
        ],
        [
            Paragraph("Blood Urea Nitrogen (BUN)", styles["cell"]),
            Paragraph("7 - 20", styles["cell"]),
            Paragraph("mg/dL", styles["cell"]),
            Paragraph("Renal perfusion and protein catabolism index", styles["cell"]),
        ],
        [
            Paragraph("Serum Creatinine", styles["cell"]),
            Paragraph("0.70 - 1.30", styles["cell"]),
            Paragraph("mg/dL", styles["cell"]),
            Paragraph("Glomerular filtration surrogate", styles["cell"]),
        ],
        [
            Paragraph("Fasting Plasma Glucose", styles["cell"]),
            Paragraph("70 - 99", styles["cell"]),
            Paragraph("mg/dL", styles["cell"]),
            Paragraph("Normal Fasting Glycemia", styles["cell"]),
        ],
        [
            Paragraph("Impaired Fasting Glucose", styles["cell_flag"]),
            Paragraph("100 - 125", styles["cell_flag"]),
            Paragraph("mg/dL", styles["cell_flag"]),
            Paragraph("Prediabetes threshold", styles["cell_flag"]),
        ],
        [
            Paragraph("Provisional Diabetes", styles["cell_flag"]),
            Paragraph(">= 126", styles["cell_flag"]),
            Paragraph("mg/dL", styles["cell_flag"]),
            Paragraph("Requires confirmatory repeat testing", styles["cell_flag"]),
        ],
    ]
    t2 = Table(renal_data, colWidths=[140, 110, 80, 170])
    t2.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t2)
    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "<b>Summary Statement:</b> Combined electrolyte and renal panel assessments establish "
            "baseline biochemical integrity and guide safe pharmaceutical dose titrations.",
            styles["body"],
        )
    )

    doc.build(story, canvasmaker=GuidelineCanvas)

    gt_kvs = [
        KeyValueItem(
            test_name="Serum Sodium Lower Normal Bound",
            value="136",
            unit="mmol/L",
            reference_range="136 - 145",
            page_number=1,
        ),
        KeyValueItem(
            test_name="Serum Potassium Critical High Limit",
            value="6.2",
            unit="mmol/L",
            reference_range="> 6.2",
            page_number=1,
        ),
        KeyValueItem(
            test_name="Normal Fasting Glucose Upper Bound",
            value="99",
            unit="mg/dL",
            reference_range="70 - 99",
            page_number=2,
        ),
        KeyValueItem(
            test_name="Provisional Diabetes Fasting Glucose Threshold",
            value="126",
            unit="mg/dL",
            reference_range=">= 126",
            page_number=2,
        ),
    ]

    gt = GroundTruthSchema(
        filename=filename,
        document_type="clinical_guideline",
        page_count=2,
        has_text_layer=True,
        pages=[
            PageItem(
                page_number=1,
                expected_phrases=[
                    "Serum Electrolyte Parameters",
                    "CPG-MET-003",
                    "Serum Sodium (Na)",
                    "SYNTHETIC - NOT FOR CLINICAL USE",
                ],
            ),
            PageItem(
                page_number=2,
                expected_phrases=[
                    "Renal Biomarkers & Fasting Glucose",
                    "Blood Urea Nitrogen",
                    "Fasting Plasma Glucose",
                ],
            ),
        ],
        key_values=gt_kvs,
    )

    with open(json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(gt.model_dump(), indent=2, sort_keys=True))


# =====================================================================
# Main Orchestration
# =====================================================================


def generate_all_synthetic_data() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_GT_DIR.mkdir(parents=True, exist_ok=True)
    GUIDELINES_DIR.mkdir(parents=True, exist_ok=True)
    GUIDELINES_GT_DIR.mkdir(parents=True, exist_ok=True)

    print("Generating 10 standard synthetic lab reports...")
    generate_single_panel_report("synthetic_report_01_cbc.pdf", 1, get_cbc_panel())
    generate_single_panel_report("synthetic_report_02_bmp.pdf", 2, get_bmp_panel())
    generate_single_panel_report("synthetic_report_03_lipid.pdf", 3, get_lipid_panel())
    generate_single_panel_report("synthetic_report_04_cmp.pdf", 4, get_cmp_panel())
    generate_single_panel_report("synthetic_report_05_renal.pdf", 5, get_renal_panel())
    generate_single_panel_report("synthetic_report_06_hepatic.pdf", 6, get_hepatic_panel())
    generate_multi_page_report_07()
    generate_multi_page_report_08()
    generate_multi_page_report_09()
    generate_multi_page_report_10()

    print("Generating 2 edge cases...")
    generate_edge_split_table_report()
    generate_edge_scanned_report()

    print("Generating 3 synthetic clinical guidelines...")
    generate_guideline_01_hemoglobin()
    generate_guideline_02_lipids()
    generate_guideline_03_metabolic()

    print("All synthetic documents and ground-truth JSON generated successfully.")


if __name__ == "__main__":
    generate_all_synthetic_data()
