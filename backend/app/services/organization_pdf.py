"""In-memory recruitment report generation from bounded screening summaries."""

from datetime import date
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas import OrganizationReportRequest
from app.services.scoring import SCORE_WEIGHTS

FOOTER_TEXT = "Scores are decision support, not hiring decisions. Review candidates manually."


def render_organization_report(payload: OrganizationReportRequest) -> bytes:
    """Render a ranked summary and selected scorecards without writing to disk."""
    output = BytesIO()
    styles = getSampleStyleSheet()
    document = SimpleDocTemplate(
        output, pagesize=letter, rightMargin=0.55 * inch, leftMargin=0.55 * inch,
        topMargin=0.55 * inch, bottomMargin=0.7 * inch,
        title="ResumeLens Recruitment Screening Report", author="ResumeLens",
    )
    story = [
        Paragraph("ResumeLens Recruitment Screening Report", styles["Title"]),
        Paragraph(f"Job title: {_text(payload.job_title)}", styles["Heading2"]),
        Paragraph(f"Generated: {date.today().isoformat()}", styles["BodyText"]),
        Spacer(1, 10),
        Paragraph("Scoring criteria", styles["Heading2"]),
        Paragraph(
            f"Keyword match: {SCORE_WEIGHTS['keyword_match']:.0%}; "
            f"semantic similarity: {SCORE_WEIGHTS['semantic_similarity']:.0%}; "
            f"structure quality: {SCORE_WEIGHTS['structure_quality']:.0%}. "
            "Available component weights are renormalized when a component is unavailable.",
            styles["BodyText"],
        ),
        Spacer(1, 8),
    ]
    counts = Table([
        ["Total uploaded", "Processed", "Failed", "Shortlist target"],
        [str(payload.total_uploaded), str(payload.total_processed), str(max(0, payload.total_uploaded - payload.total_processed)), str(payload.shortlist_size)],
    ], colWidths=[1.85 * inch] * 4)
    counts.setStyle(_table_style())
    story.extend([counts, Spacer(1, 12), Paragraph("Ranked candidate summary", styles["Heading2"])])

    rows = [["Rank", "Candidate", "Overall", "Keyword", "Semantic", "Structure", "Experience", "Selected"]]
    for candidate in sorted(payload.candidates, key=lambda item: item.rank):
        rows.append([
            str(candidate.rank), _text(candidate.candidate_name or "Name not detected"),
            str(candidate.overall_score), _score(candidate.keyword_match),
            _score(candidate.semantic_similarity), str(candidate.structure_quality),
            _experience(candidate.experience_months_estimate), "Yes" if candidate.selected else "No",
        ])
    ranked = Table(rows, repeatRows=1, colWidths=[0.4 * inch, 1.2 * inch, 0.58 * inch, 0.58 * inch, 0.58 * inch, 0.58 * inch, 0.85 * inch, 0.55 * inch])
    ranked.setStyle(_table_style())
    story.extend([ranked, Spacer(1, 14)])

    selected = sorted((item for item in payload.candidates if item.selected), key=lambda item: item.rank)
    story.append(Paragraph("Selected candidate scorecards", styles["Heading2"]))
    if not selected:
        story.append(Paragraph("No candidates selected for individual review.", styles["BodyText"]))
    for candidate in selected:
        story.extend([
            Paragraph(f"Rank {candidate.rank}: {_text(candidate.candidate_name or 'Name not detected')}", styles["Heading3"]),
            Paragraph(
                f"Overall: {candidate.overall_score}/100; keyword: {_score(candidate.keyword_match)}; "
                f"semantic: {_score(candidate.semantic_similarity)}; structure: {candidate.structure_quality}/100; "
                f"relevant experience estimate: {_experience(candidate.experience_months_estimate)}.",
                styles["BodyText"],
            ),
            Paragraph("Matched skills: " + _text_list(candidate.matched_keywords), styles["BodyText"]),
            Paragraph("Missing skills: " + _text_list(candidate.missing_keywords), styles["BodyText"]),
            Paragraph("Parsing warnings: " + _text_list(candidate.warnings), styles["BodyText"]),
            Spacer(1, 6),
        ])
    story.extend([
        Spacer(1, 10), Paragraph("Recruiter review", styles["Heading2"]),
        Paragraph("Notes: ______________________________________________________________", styles["BodyText"]),
        Spacer(1, 18),
        Paragraph("Reviewer signature: ______________________________    Date: ______________", styles["BodyText"]),
    ])

    def draw_footer(canvas, _document) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.drawString(0.55 * inch, 0.35 * inch, FOOTER_TEXT)
        canvas.restoreState()

    document.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
    return output.getvalue()


def _text(value: str) -> str:
    """Escape text and discard unsupported control characters for Paragraph markup."""
    filtered = "".join(char for char in value if char in "\t\n" or ord(char) >= 32)
    return escape(filtered)


def _score(value: int | None) -> str:
    """Format an unavailable component without inventing a score."""
    return f"{value}/100" if value is not None else "Not available"


def _experience(months: int | None) -> str:
    """Format the existing month estimate as years and residual months."""
    if months is None:
        return "Not determined"
    return f"{months // 12}y {months % 12}m"


def _text_list(values: list[str]) -> str:
    """Join escaped labels with a neutral empty state."""
    return ", ".join(_text(value) for value in values) if values else "None detected"


def _table_style() -> TableStyle:
    """Return a small shared style for report tables."""
    return TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAF5FC")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#183B5B")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D9E7F0")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ])
