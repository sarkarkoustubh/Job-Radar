"""Resume / CV parser: reads any resume (PDF, DOCX, TXT, images) into the shared profile form fields.

Entry point: ``parse_resume(filename, content, api_key)``. See docs/RESUME_PARSER.md.
"""

from app.resume.models import ResumeParseResult, ResumeProfile
from app.resume.parser import parse_resume
from app.resume.text import UnsupportedResumeFormat, extract_resume_text

__all__ = ["ResumeParseResult", "ResumeProfile", "UnsupportedResumeFormat", "extract_resume_text", "parse_resume"]
