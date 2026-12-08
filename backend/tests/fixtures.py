"""Reusable test fixtures: realistic recruitment notifications, CVs, and PDF generators."""

from __future__ import annotations

from pathlib import Path

import pymupdf

REAL_EN_PDF_PATH = Path(
    r"d:\Downloads\eneversion.nic.in_epaper_edition_1239_Issue+no+34+%2C+21+-+27+November+2026_page_40.pdf"
)

# ---------------------------------------------------------------------------
# Realistic Official Advertisement Text Fixtures
# ---------------------------------------------------------------------------

MANIT_BHOPAL_MULTI_POST_TEXT = """
MAULANA AZAD NATIONAL INSTITUTE OF TECHNOLOGY (MANIT), BHOPAL
(An Institute of National Importance under Ministry of Education, Govt. of India)
Website: https://www.manit.ac.in

RECRUITMENT NOTICE FOR NON-TEACHING POSITIONS
Advertisement No.: Rectt/NT/2026/07
Date of Publication: 21/11/2026
Opening Date for Online Application: 22/11/2026
Last Date for Submission of Online Application: 22/12/2026
Location: Bhopal, Madhya Pradesh
Application Fee: Rs. 1000/- for UR/OBC/EWS; Exempted for SC/ST/PwBD/Women.
Selection Process: Written Test and Skill/Trade Test as applicable.

Online applications are invited from Indian Nationals for the following regular Non-Teaching posts:

1. Post: Superintendent
Pay Level: Level-6 (Rs. 35400 - 112400)
Total Vacancies: 6 (UR-3, OBC-2, SC-1)
Age Limit: Not exceeding 30 years as on last date of application.
Essential Qualification: First Class Bachelor's Degree or its equivalent from a recognized University or Institute in any discipline OR Master's Degree in any discipline from a recognized University or Institute with at least 50% marks or equivalent grade. Knowledge of Computer applications viz. Word processing, Spread Sheet.
Experience: Nil (0 years experience required; freshers eligible).
Apply Online: https://www.manit.ac.in/recruitment/nt2026

2. Post: Technical Assistant (Mathematics / Computing)
Pay Level: Level-6 (Rs. 35400 - 112400)
Total Vacancies: 4 (UR-2, OBC-1, EWS-1)
Age Limit: Not exceeding 30 years.
Essential Qualification: First Class or equivalent Grade in B.E./B.Tech./MCA in relevant subject OR First Class Bachelor's Degree in Science (B.Sc.) in Mathematics / Computer Science OR Master's Degree in Science (M.Sc.) in Mathematics with at least 50% marks from a recognized University.
Experience: Nil.

3. Post: Assistant Registrar
Pay Level: Level-10 (Rs. 56100 - 177500)
Total Vacancies: 2 (UR-2)
Age Limit: Not exceeding 35 years.
Essential Qualification: Master's Degree in any discipline with at least 55% marks or its equivalent grade of B in the UGC 7-point scale.
Experience: At least 5 years of relevant administrative experience in Level-6 or equivalent in a Central/State Government University or Institute.
""".strip()


NCRTC_DATA_SCIENTIST_TEXT = """
NATIONAL CAPITAL REGION TRANSPORT CORPORATION LIMITED (NCRTC)
(A Joint Venture of Govt. of India and participating State Governments)
Website: https://ncrtc.in
Advertisement No.: NCRTC/HR/2026/19
Opening Date: 20/11/2026
Last Date: 20/12/2026
Location: New Delhi / NCR
Application Fee: Nil
Selection Process: Shortlisting followed by Personal Interview.

Post: Data Scientist / Analytics Executive
Pay Level: Level-10 (IDA E-2 Scale Rs. 50000 - 160000)
Total Vacancies: 3 (UR-2, OBC-1)
Age Limit: Maximum 35 years as on crucial date.
Essential Qualification: M.Sc. in Mathematics / Statistics / Data Science or B.Tech in Computer Science with minimum 60% marks from a recognized University.
Experience: Minimum 2 years of post-qualification experience in Machine Learning, Python analytics, or enterprise data pipelines is mandatory.
Apply Online: https://ncrtc.in/careers
""".strip()


AMBIGUOUS_SUBJECT_SCIENTIST_TEXT = """
NATIONAL INSTITUTE OF APPLIED RESEARCH (NIAR)
(Autonomous Body under Dept. of Science & Technology, Govt. of India)
Website: https://niar.res.in
Advertisement No.: NIAR/ESTT/2026/04
Opening Date: 21/11/2026
Last Date: 28/12/2026
Location: Pune, Maharashtra
Application Fee: Rs. 500/-
Selection Process: Written Test and Interview.

Post: Project Scientist - I
Pay Level: Level-10 (Rs. 56100 + HRA)
Total Vacancies: 2 (UR-1, OBC-1)
Age Limit: Not exceeding 35 years.
Essential Qualification: Master's Degree in a relevant subject or allied discipline from a recognized University with at least 60% marks and valid CSIR-UGC NET or GATE qualification.
Experience: 0 years (Freshers may apply).
Apply Online: https://niar.res.in/apply
""".strip()


CU_ASSISTANT_PROFESSOR_TEXT = """
CENTRAL UNIVERSITY OF RAJASTHAN
(Established by an Act of Parliament, Govt. of India)
Website: https://www.curaj.ac.in
Advertisement No.: CURAJ/R/F.158/2026/12
Opening Date: 18/11/2026
Last Date: 31/12/2026
Location: Ajmer, Rajasthan
Application Fee: Rs. 1500/- for UR/OBC/EWS
Selection Process: API Shortlisting and Interview as per UGC Regulations 2018.

Post: Assistant Professor (Mathematics)
Pay Level: Academic Level-10 (Rs. 57700 - 182400)
Total Vacancies: 2 (UR-1, SC-1)
Age Limit: As per UGC norms.
Essential Qualification: Master's degree with 55% marks in Mathematics from an Indian University. Besides fulfilling the above qualifications, the candidate must have cleared the National Eligibility Test (NET) conducted by the UGC or the CSIR. Ph.D. is not mandatory for candidates who have cleared NET.
Experience: Nil (0 years).
Apply Online: https://curec.samarth.ac.in
""".strip()


# ---------------------------------------------------------------------------
# Sample Candidate CV Texts
# ---------------------------------------------------------------------------

SAMPLE_CV_TEXT = """
CURRICULUM VITAE
Name: Aarav Sharma
Date of Birth: 15/06/2001 (Age: 25 years)
Category: General (UR)

EDUCATION:
- M.Sc. in Mathematics, University of Delhi (2024) - 68.5% (First Division)
- B.Sc. (Hons.) in Mathematics, University of Delhi (2022) - 74.2% (First Division)

NATIONAL EXAMS QUALIFIED:
- CSIR-UGC NET (Mathematical Sciences) - Qualified (2024)
- GATE (Mathematics - MA) - Qualified (2024)

WORK EXPERIENCE:
- Fresher (0 years full-time experience)

SKILLS:
- Python, MATLAB, LaTeX, NumPy, Statistical Modeling, MS Excel, Word Processing
""".strip()


# ---------------------------------------------------------------------------
# PDF Byte Generators (via PyMuPDF)
# ---------------------------------------------------------------------------


def make_text_pdf_bytes(text: str, title: str = "Official Notification") -> bytes:
    """Create a valid multi-page text-extractable PDF in memory using PyMuPDF."""
    doc = pymupdf.open()
    full_text = f"{title}\n\n{text}"
    lines = full_text.splitlines()
    chunk_size = 42  # fits comfortably on A4 at fontsize 9
    for start in range(0, max(1, len(lines)), chunk_size):
        page = doc.new_page(width=595, height=842)
        chunk = "\n".join(lines[start : start + chunk_size])
        y = 45.0
        for line in chunk.splitlines():
            # Wrap long lines so nothing clips off-page
            while len(line) > 95:
                page.insert_text((40, y), line[:95], fontsize=8.5, fontname="helv")
                line = line[95:]
                y += 11.5
            page.insert_text((40, y), line, fontsize=8.5, fontname="helv")
            y += 12.5
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def make_scanned_blank_pdf_bytes() -> bytes:
    """Create a PDF with a drawn graphic and < 100 chars of extractable text (simulates scanned PDF)."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    # Draw a rectangle simulating a scanned image without selectable text
    page.draw_rect(pymupdf.Rect(50, 50, 545, 792), color=(0.2, 0.2, 0.2), fill=(0.95, 0.95, 0.95))
    page.insert_text((60, 80), "Page 1", fontsize=10)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


# ---------------------------------------------------------------------------
# Mock Multi-Page Aggregator HTML Pages
# ---------------------------------------------------------------------------


def build_mock_site_pages(base_url: str) -> dict[str, tuple[int, str, bytes]]:
    """Build an in-memory mock website response map: url -> (status, content_type, body_bytes).

    Contains:
    - /jobs?page=1: 2 listings inside [2026-11-20, 2026-11-27] (MANIT valid official PDF + No-Official-Link ad)
    - /jobs?page=2: 2 listings inside [2026-11-20, 2026-11-27] (NCRTC valid official PDF + Scanned PDF ad)
    - /jobs?page=3: 1 listing dated 2026-11-15 (< date_from=2026-11-20) proving boundary reached!
    """
    manit_pdf = make_text_pdf_bytes(MANIT_BHOPAL_MULTI_POST_TEXT, "MANIT Bhopal Rectt/NT/2026/07")
    ncrtc_pdf = make_text_pdf_bytes(NCRTC_DATA_SCIENTIST_TEXT, "NCRTC Data Scientist")
    scanned_pdf = make_scanned_blank_pdf_bytes()

    page1_html = f"""<!doctype html><html><body>
    <div class="job-list">
      <article class="job-card">
        <a class="job-title" href="{base_url}/listing/manit-nt-2026">MANIT Bhopal Non-Teaching Recruitment 2026 (Rectt/NT/2026/07)</a>
        <span class="job-date">2026-11-25</span>
      </article>
      <article class="job-card">
        <a class="job-title" href="{base_url}/listing/blog-only-ad">Unverified Blog Job Notice Without Official Link</a>
        <span class="job-date">2026-11-24</span>
      </article>
    </div>
    <a class="next-page" href="{base_url}/jobs?page=2">Next</a>
    </body></html>"""

    page2_html = f"""<!doctype html><html><body>
    <div class="job-list">
      <article class="job-card">
        <a class="job-title" href="{base_url}/listing/ncrtc-ds-2026">NCRTC Data Scientist Recruitment 2026</a>
        <span class="job-date">2026-11-22</span>
      </article>
      <article class="job-card">
        <a class="job-title" href="{base_url}/listing/scanned-ad-2026">DRDO Scanned Notification 2026</a>
        <span class="job-date">2026-11-21</span>
      </article>
    </div>
    <a class="next-page" href="{base_url}/jobs?page=3">Next</a>
    </body></html>"""

    page3_html = f"""<!doctype html><html><body>
    <div class="job-list">
      <article class="job-card">
        <a class="job-title" href="{base_url}/listing/old-ad-2026">Older Recruitment Before Boundary</a>
        <span class="job-date">2026-11-15</span>
      </article>
    </div>
    </body></html>"""

    # Aggregator detail pages
    manit_listing_html = """<!doctype html><html><body>
    <h1>MANIT Bhopal Non-Teaching Recruitment 2026</h1>
    <p>Visit official website and download detailed advertisement PDF:</p>
    <a href="https://www.manit.ac.in/recruitment/Rectt_NT_2026_07.pdf">Official Notification PDF</a>
    <a href="https://www.manit.ac.in/recruitment">Official Recruitment Page</a>
    </body></html>"""

    blog_only_listing_html = """<!doctype html><html><body>
    <h1>Unverified Blog Job Notice</h1>
    <p>Some unofficial summary with only social media links and no official portal.</p>
    <a href="https://t.me/fakejobs">Join Telegram</a>
    <a href="https://randomblog.example/post">Read More</a>
    </body></html>"""

    ncrtc_listing_html = """<!doctype html><html><body>
    <h1>NCRTC Data Scientist Recruitment 2026</h1>
    <a href="https://ncrtc.gov.in/careers/notice-19.html">Official Notice Page</a>
    </body></html>"""

    # Official landing page linking 1-hop deeper to the actual PDF
    ncrtc_official_page_html = """<!doctype html><html><body>
    <h1>NCRTC Official Careers</h1>
    <a href="https://ncrtc.gov.in/careers/NCRTC_HR_2026_19.pdf">Download Detailed Advertisement PDF</a>
    </body></html>"""

    scanned_listing_html = """<!doctype html><html><body>
    <h1>DRDO Scanned Notification 2026</h1>
    <a href="https://rac.gov.in/notices/scanned_2026.pdf">Official Notification PDF</a>
    </body></html>"""

    return {
        f"{base_url}/jobs?page=1": (200, "text/html", page1_html.encode("utf-8")),
        f"{base_url}/jobs?page=2": (200, "text/html", page2_html.encode("utf-8")),
        f"{base_url}/jobs?page=3": (200, "text/html", page3_html.encode("utf-8")),
        f"{base_url}/listing/manit-nt-2026": (200, "text/html", manit_listing_html.encode("utf-8")),
        f"{base_url}/listing/blog-only-ad": (200, "text/html", blog_only_listing_html.encode("utf-8")),
        f"{base_url}/listing/ncrtc-ds-2026": (200, "text/html", ncrtc_listing_html.encode("utf-8")),
        f"{base_url}/listing/scanned-ad-2026": (200, "text/html", scanned_listing_html.encode("utf-8")),
        "https://www.manit.ac.in/recruitment/Rectt_NT_2026_07.pdf": (200, "application/pdf", manit_pdf),
        "https://ncrtc.gov.in/careers/notice-19.html": (200, "text/html", ncrtc_official_page_html.encode("utf-8")),
        "https://ncrtc.gov.in/careers/NCRTC_HR_2026_19.pdf": (200, "application/pdf", ncrtc_pdf),
        "https://rac.gov.in/notices/scanned_2026.pdf": (200, "application/pdf", scanned_pdf),
    }
