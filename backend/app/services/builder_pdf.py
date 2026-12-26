"""ATS-friendly, selectable-text resume PDF templates."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer

from app.schemas import ResumeDoc


PDF_STYLES = {
    "modern": {
        "font": "Helvetica", "bold": "Helvetica-Bold", "accent": "#183B5B",
        "muted": "#66747C", "name_size": 24, "section_size": 11,
        "section_spacing": 7, "entry_spacing": 5, "rule": "under",
    },
    "minimal": {
        "font": "Times-Roman", "bold": "Times-Bold", "accent": "#111111",
        "muted": "#666666", "name_size": 24, "section_size": 12,
        "section_spacing": 15, "entry_spacing": 8, "rule": "none",
    },
    "contemporary": {
        "font": "Helvetica", "bold": "Helvetica-Bold", "accent": "#0F766E",
        "muted": "#66747C", "name_size": 24, "section_size": 11,
        "section_spacing": 9, "entry_spacing": 8, "rule": "above",
    },
}


def render_resume_pdf(resume: ResumeDoc, template: str = "modern") -> bytes:
    """Render one selected single-column design with built-in fonts only."""
    config = PDF_STYLES.get(template, PDF_STYLES["modern"])
    accent = colors.HexColor(config["accent"])
    muted = colors.HexColor(config["muted"])
    styles = getSampleStyleSheet()
    name_style = ParagraphStyle(
        "ResumeName", parent=styles["Title"], fontName=config["bold"], fontSize=config["name_size"],
        leading=config["name_size"] + 4, textColor=accent, alignment=TA_LEFT, spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "ResumeBody", parent=styles["BodyText"], fontName=config["font"], fontSize=9.5,
        leading=13, textColor=colors.HexColor("#222222"), spaceAfter=2,
    )
    contact_style = ParagraphStyle("ResumeContact", parent=body_style, textColor=muted, leading=13, spaceAfter=10)
    heading_style = ParagraphStyle(
        "ResumeHeading", parent=body_style, fontName=config["bold"], fontSize=config["section_size"],
        leading=config["section_size"] + 3, textColor=accent, spaceBefore=config["section_spacing"],
        spaceAfter=4,
    )
    bullet_style = ParagraphStyle(
        "ResumeBullet", parent=body_style, leftIndent=13, firstLineIndent=-8,
        bulletIndent=0, spaceAfter=3,
    )
    output = BytesIO()
    document = SimpleDocTemplate(
        output, pagesize=letter, rightMargin=0.7 * inch, leftMargin=0.7 * inch,
        topMargin=0.6 * inch, bottomMargin=0.6 * inch,
    )
    story = [Paragraph(_safe(resume.name or "Resume"), name_style)]
    contact = [resume.designation or "", resume.email or "", resume.phone or "", resume.address or "", *resume.links.values()]
    contact = [item for item in contact if item]
    if contact:
        story.append(Paragraph(_safe(" | ".join(contact)), contact_style))

    _section(story, "Professional Summary", [resume.summary] if resume.summary else [], heading_style, body_style, config, accent)
    _section(story, "Skills", resume.skills, heading_style, body_style, config, accent)

    experience = []
    for item in resume.experience:
        title = " | ".join(value for value in (item.title, item.company, item.dates) if value)
        experience.append((title, item.bullets))
    _entries(story, "Experience", experience, heading_style, body_style, bullet_style, config, accent)

    projects = [(item.name + (f" | {', '.join(item.tech)}" if item.tech else ""), item.bullets) for item in resume.projects]
    _entries(story, "Projects", projects, heading_style, body_style, bullet_style, config, accent)
    _section(story, "Education", resume.education, heading_style, body_style, config, accent)
    document.build(story)
    return output.getvalue()


def _section(story, title, lines, heading_style, body_style, config, accent):
    """Append a section with the template's uppercase heading treatment."""
    if not lines:
        return
    if config["rule"] == "above":
        story.append(HRFlowable(width=34, thickness=2, color=accent, hAlign="LEFT", spaceBefore=7, spaceAfter=3))
    story.append(Paragraph(_safe(title.upper()), heading_style))
    if config["rule"] == "under":
        story.append(HRFlowable(width="100%", thickness=0.65, color=accent, spaceAfter=5))
    story.extend(Paragraph(_safe(line), body_style) for line in lines)


def _entries(story, title, entries, heading_style, body_style, bullet_style, config, accent):
    """Keep compact entries together while allowing long ones to split naturally."""
    if not entries:
        return
    if config["rule"] == "above":
        story.append(HRFlowable(width=34, thickness=2, color=accent, hAlign="LEFT", spaceBefore=7, spaceAfter=3))
    story.append(Paragraph(_safe(title.upper()), heading_style))
    if config["rule"] == "under":
        story.append(HRFlowable(width="100%", thickness=0.65, color=accent, spaceAfter=5))
    for heading, bullets in entries:
        block = []
        if heading:
            block.append(Paragraph(_safe(heading), body_style))
        block.extend(Paragraph("• " + _safe(bullet), bullet_style) for bullet in bullets)
        if len(heading) + sum(map(len, bullets)) < 700:
            story.append(KeepTogether(block))
        else:
            story.extend(block)
        story.append(Spacer(1, config["entry_spacing"]))


def _safe(value: str) -> str:
    """Escape user text for ReportLab paragraph parsing and remove controls."""
    filtered = "".join(char for char in value if char in "\t\n" or ord(char) >= 32)
    return escape(filtered)
