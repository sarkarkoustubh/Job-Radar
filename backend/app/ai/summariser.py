"""Plain-English AI Role Overview generator for recruitment posts (Gemini + offline domain library)."""

from __future__ import annotations

import re

from app.ai.provider import get_provider
from app.schemas import ExtractedPost, RoleOverview


# Rich offline role-archetype library so even ads that list zero job duties
# (e.g., government tables listing only "Superintendent — Level 6 — 5 posts")
# get an accurate, helpful, plain-English role guide.
_ROLE_ARCHETYPES: list[tuple[str, dict[str, object]]] = [
    (
        r"\b(?:senior\s+)?superintendent\b",
        {
            "summary": (
                "A mid-level supervisory administrative post overseeing a functional section "
                "(such as Academics, Establishment, Recruitment, Accounts, or Stores & Purchase). "
                "You guide Junior/Senior Assistants and serve as the operational bridge between "
                "clerical staff and the Assistant Registrar or Section Head."
            ),
            "day_to_day": [
                "Drafting and reviewing official file notes, office orders, and correspondence (noting & drafting on e-Office).",
                "Checking compliance with Government of India / institute rules (GFR, FRSR, recruitment & leave rules).",
                "Supervising work allocation, file movement, and deadlines across section assistants.",
                "Preparing agenda notes, audit replies, budget/utilization statements, and committee minutes.",
            ],
            "career_path": (
                "Superintendent (Pay Level 6) → Senior Superintendent (Level 7) → "
                "Assistant Registrar / Administrative Officer (Level 10) → Deputy Registrar (Level 12)."
            ),
        },
    ),
    (
        r"\b(?:senior\s+)?technical\s+(?:assistant|superintendent|officer)\b",
        {
            "summary": (
                "A hands-on academic/R&D laboratory and technical support role responsible for "
                "operating departmental labs, assisting faculty and students during practicals, "
                "and maintaining scientific or computing infrastructure."
            ),
            "day_to_day": [
                "Setting up laboratory experiments, software/computing environments, and demonstration rigs.",
                "Assisting B.Tech., M.Sc., and Ph.D. students during lab sessions and project work.",
                "Calibrating, troubleshooting, and scheduling preventive maintenance of lab equipment.",
                "Managing lab inventory, consumables procurement indents (GeM), and safety compliance.",
            ],
            "career_path": (
                "Technical Assistant (Pay Level 6) → Senior Technical Assistant (Level 7) → "
                "Technical Officer (Level 10) → Senior Technical Officer (Level 12)."
            ),
        },
    ),
    (
        r"\b(?:assistant\s+professor|lecturer|guest\s+faculty|teaching\s+assistant)\b",
        {
            "summary": (
                "A core university/institute faculty role combining undergraduate and postgraduate "
                "classroom teaching, student mentorship, and independent academic research."
            ),
            "day_to_day": [
                "Preparing and delivering lectures, tutorials, and problem-solving sessions in your discipline.",
                "Designing assignments/examinations, evaluating scripts, and mentoring student projects/dissertations.",
                "Conducting original research, publishing in peer-reviewed journals, and applying for extramural grants.",
                "Participating in curriculum design, admissions, and departmental academic committees.",
            ],
            "career_path": (
                "Assistant Professor (Academic Level 10 → Level 11 → Level 12 under CAS) → "
                "Associate Professor (Level 13A) → Professor (Level 14)."
            ),
        },
    ),
    (
        r"\b(?:associate\s+professor|\bprofessor\b)\b",
        {
            "summary": (
                "A senior academic leadership and faculty role leading research groups, teaching advanced "
                "courses, supervising doctoral scholars, and shaping departmental academic programmes."
            ),
            "day_to_day": [
                "Teaching advanced undergraduate/postgraduate courses and guiding Ph.D. and post-doctoral researchers.",
                "Leading sponsored research projects and national/international academic collaborations.",
                "Publishing high-impact research and serving on institutional senate, board, and review committees.",
            ],
            "career_path": "Associate Professor (Academic Level 13A) → Professor (Level 14) → Senior/HAG Professor (Level 15) / Dean / Head of Department.",
        },
    ),
    (
        r"\b(?:junior\s+research\s+fellow|\bjrf\b|senior\s+research\s+fellow|\bsrf\b|project\s+associate|research\s+associate|project\s+fellow)\b",
        {
            "summary": (
                "A full-time sponsored research position working under a Principal Investigator (PI) "
                "on a funded scientific or mathematical project, frequently offering a pathway to Ph.D. registration."
            ),
            "day_to_day": [
                "Reviewing research literature and formulating mathematical models, algorithms, or experimental protocols.",
                "Running simulations/computations or laboratory investigations and analysing results.",
                "Co-authoring research manuscripts, conference presentations, and periodic funding-agency progress reports.",
                "Collaborating with doctoral scholars and faculty in departmental seminars.",
            ],
            "career_path": (
                "JRF / Project Associate-I → SRF / Project Associate-II → Ph.D. degree → "
                "Post-Doctoral Fellow / Assistant Professor / R&D Scientist."
            ),
        },
    ),
    (
        r"\b(?:data\s+scientist|data\s+analyst|statistician|quantitative\s+analyst)\b",
        {
            "summary": (
                "A quantitative analytics and modelling role turning operational and scientific datasets "
                "into predictive models, statistical insights, and decision-support systems."
            ),
            "day_to_day": [
                "Cleaning, querying, and validating structured and unstructured datasets using Python/R/SQL.",
                "Building statistical, optimization, or machine-learning models and evaluating accuracy.",
                "Creating automated dashboards, analytical reports, and technical briefings for leadership.",
                "Partnering with engineering and domain teams to deploy data-driven tools into production.",
            ],
            "career_path": (
                "Data Scientist / Analyst → Senior Data Scientist → Principal Data Scientist / "
                "Head of Analytics & Digital Transformation."
            ),
        },
    ),
    (
        r"\b(?:scientist\s*['\-]?\s*[b-g]|scientific\s+officer|research\s+scientist|project\s+scientist)\b",
        {
            "summary": (
                "A gazetted scientific R&D role at a national laboratory, mission agency, or ministry, "
                "focused on applied research, system development, and national technical programmes."
            ),
            "day_to_day": [
                "Designing and executing R&D investigations, mathematical/computational models, or system prototypes.",
                "Testing, validating, and documenting technical deliverables against mission standards.",
                "Publishing technical reports/papers and coordinating with partner labs or industry vendors.",
                "Reviewing project milestones, procurement specifications, and technical proposals.",
            ],
            "career_path": (
                "Scientist 'B' (Level 10) → Scientist 'C' (Level 11) → Scientist 'D' (Level 12) → "
                "Scientist 'E' / 'F' / 'G' via time-bound Flexible Complementing Scheme (FCS)."
            ),
        },
    ),
    (
        r"\b(?:assistant\s+registrar|section\s+officer|administrative\s+officer)\b",
        {
            "summary": (
                "A Group-A/B officer post heading one or more administrative divisions (Academics, "
                "Establishment, Finance, Legal, or Examinations) and ensuring statutory governance."
            ),
            "day_to_day": [
                "Leading section superintendents and staff across core institutional workflows.",
                "Scrutinising policy proposals, recruitment files, contracts, and statutory compliance.",
                "Serving as secretary/coordinator to institutional committees and drafting official notifications.",
                "Liaising with ministries (MoE/UGC), auditors (CAG), and academic heads.",
            ],
            "career_path": (
                "Section Officer / Assistant Registrar (Level 8–10) → Deputy Registrar (Level 12) → "
                "Joint Registrar / Registrar (Level 14)."
            ),
        },
    ),
    (
        r"\b(?:junior\s+assistant|senior\s+assistant|lower\s+division\s+clerk|\bldc\b|upper\s+division\s+clerk|\budc\b)\b",
        {
            "summary": (
                "An essential administrative office role handling digital record-keeping, routine correspondence, "
                "billing/accounts support, and front-desk student or citizen coordination."
            ),
            "day_to_day": [
                "Maintaining files, registers, and spreadsheets; initiating receipts and drafts on e-Office.",
                "Typing official letters, notices, purchase orders, and reimbursement bills.",
                "Handling student, employee, or public queries and routing documents across sections.",
                "Assisting the Section Superintendent during audits, exams, admissions, and recruitment drives.",
            ],
            "career_path": (
                "Junior Assistant / LDC (Level 3) → Senior Assistant / UDC (Level 4–5) → "
                "Superintendent (Level 6) → Senior Superintendent / Assistant Registrar."
            ),
        },
    ),
    (
        r"\b(?:junior\s+engineer|assistant\s+engineer|executive\s+engineer)\b",
        {
            "summary": (
                "An engineering execution and supervision role managing campus or public infrastructure, "
                "construction works, electrical/mechanical maintenance, and contractor quality checks."
            ),
            "day_to_day": [
                "Inspecting civil, electrical, or network works on site and verifying adherence to CPWD/IS specs.",
                "Preparing cost estimates, bills of quantities (BoQ), tender documents, and measurement books.",
                "Supervising preventive maintenance of campus utilities and resolving breakdown tickets.",
                "Certifying vendor bills and tracking project schedules.",
            ],
            "career_path": (
                "Junior Engineer (Level 6) → Assistant Engineer (Level 7–10) → "
                "Executive Engineer (Level 11) → Superintending Engineer."
            ),
        },
    ),
    (
        r"\b(?:senior\s+)?technician\b|\blab(?:oratory)?\s+attendant\b",
        {
            "summary": (
                "A practical technical support post responsible for day-to-day workshop/laboratory upkeep, "
                "equipment operation, wiring/assembly tasks, and assisting technical officers and students."
            ),
            "day_to_day": [
                "Preparing tools, instruments, reagents, or hardware benches ahead of daily lab classes.",
                "Performing routine maintenance, minor repairs, and safety checks on lab equipment.",
                "Maintaining logbooks of equipment usage, consumables, and sample storage.",
            ],
            "career_path": (
                "Lab Attendant (Level 1) / Technician (Level 3) → Senior Technician (Level 4) → "
                "Technical Assistant (Level 6) via departmental promotion/LDCE."
            ),
        },
    ),
    (
        r"\b(?:library\s+(?:and\s+information\s+)?assistant|assistant\s+librarian|deputy\s+librarian)\b",
        {
            "summary": (
                "An academic library and knowledge-services role managing print and digital collections, "
                "cataloguing, research databases, and reader support."
            ),
            "day_to_day": [
                "Cataloguing books/journals using MARC21/Koha and managing e-journal subscriptions.",
                "Helping students and researchers locate literature, citations, and plagiarism-check reports.",
                "Overseeing circulation desks, institutional repositories, and inter-library loans.",
            ],
            "career_path": (
                "Library & Information Assistant (Level 6) → Assistant Librarian (Level 10) → "
                "Deputy Librarian (Level 12) → Librarian (Level 14)."
            ),
        },
    ),
    (
        r"\bsas\s+assistant\b|\bsports\s+officer\b|\bphysical\s+training\s+instructor\b",
        {
            "summary": (
                "A student-activities and sports administration role coordinating campus athletics, "
                "coaching programmes, tournaments, and student cultural/extracurricular clubs."
            ),
            "day_to_day": [
                "Organising daily sports training, fitness sessions, and inter-institute tournaments.",
                "Managing sports complexes, gymnasium equipment, and student club budgets.",
                "Mentoring student teams and coordinating campus wellness events.",
            ],
            "career_path": "SAS Assistant (Level 6) → Senior SAS Assistant (Level 7) → SAS Officer / Assistant Director of Physical Education (Level 10).",
        },
    ),
    (
        r"\b(?:stenographer|personal\s+assistant|private\s+secretary)\b",
        {
            "summary": (
                "An executive secretariat support role managing schedules, confidential dictation/correspondence, "
                "and meeting coordination for senior officers or directors."
            ),
            "day_to_day": [
                "Taking shorthand/dictation and preparing accurate official letters, minutes, and briefings.",
                "Managing the officer's calendar, appointments, travel itineraries, and incoming files.",
                "Following up on action items across departments.",
            ],
            "career_path": "Stenographer (Level 4) → Personal Assistant (Level 6) → Private Secretary (Level 7) → Senior Private Secretary (Level 8).",
        },
    ),
    (
        r"\b(?:office\s+attendant|multi[\-\s]*tasking\s+staff|\bmts\b|peon)\b",
        {
            "summary": (
                "A foundational office operations role supporting physical file movement, upkeep of office spaces, "
                "photocopying/dispatch, and day-to-day section logistics."
            ),
            "day_to_day": [
                "Opening and maintaining neatness of section rooms and assisting visitors/meetings.",
                "Carrying physical files, dak/mail dispatch, photocopying, and scanning records.",
                "Supporting office staff during examinations, convocations, and official events.",
            ],
            "career_path": "Office Attendant / MTS (Level 1) → Senior Attendant (Level 2) → Junior Assistant / LDC (Level 3) via departmental qualifying exam.",
        },
    ),
    (
        r"\b(?:programmer|system\s+analyst|software\s+engineer|software\s+developer|it\s+officer)\b",
        {
            "summary": (
                "An information-technology engineering role developing, maintaining, and securing "
                "institutional ERP portals, web applications, databases, and campus networks."
            ),
            "day_to_day": [
                "Developing and maintaining internal web portals, academic/recruitment ERP modules, and APIs.",
                "Managing relational databases, backups, server uptime, and cybersecurity patches.",
                "Resolving technical escalations and gathering requirements from administrative/academic users.",
            ],
            "career_path": "Programmer / IT Officer (Level 6–10) → System Analyst / Senior Programmer → Principal System Analyst / Head of Computer Centre.",
        },
    ),
]


def _generate_deterministic_overview(post: ExtractedPost) -> RoleOverview:
    title = (post.post_title or "Post").strip()
    org = (post.organization or "the hiring organisation").strip()
    pay_note = f" ({post.pay_level})" if post.pay_level else ""

    for pattern, template in _ROLE_ARCHETYPES:
        if re.search(pattern, title, flags=re.IGNORECASE):
            base_summary = str(template["summary"])
            summary = f"At {org}, the {title}{pay_note} role is: {base_summary[0].lower()}{base_summary[1:]}"
            return RoleOverview(
                summary=summary,
                day_to_day=list(template["day_to_day"]),  # type: ignore[arg-type]
                career_path=str(template["career_path"]),
                is_ai_generated=True,
            )

    # Tailored fallback for uncatalogued job titles
    subj_hint = (
        f" drawing on {', '.join(post.required_subjects[:3])}"
        if post.required_subjects and post.required_subjects != ["Relevant Subject"]
        else ""
    )
    summary = (
        f"{title}{pay_note} at {org} is a public-sector / institutional position{subj_hint}, "
        "responsible for executing core operational, technical, or administrative deliverables "
        "assigned to the department in accordance with organisational rules."
    )
    day_to_day = [
        f"Executing core {title} responsibilities and domain tasks within {org}.",
        "Preparing official records, technical/operational reports, and compliance documentation.",
        "Coordinating with reporting officers, cross-functional sections, and external stakeholders.",
        "Supporting departmental audits, periodic reviews, and service-delivery timelines.",
    ]
    career_path = (
        f"{title}{pay_note} → Senior / Next Grade {title} via departmental promotion or MACP/CAS progression → "
        "Section / Divisional Leadership."
    )
    return RoleOverview(
        summary=summary,
        day_to_day=day_to_day,
        career_path=career_path,
        is_ai_generated=True,
    )


def generate_role_overview(
    post: ExtractedPost,
    api_key: str | None = None,
) -> RoleOverview:
    """Generate a plain-English AI Role Overview explaining duties & career growth.

    Always sets ``is_ai_generated=True`` so the UI can clearly badge it as an
    AI-generated guide separate from verbatim official advertisement text.
    """
    provider = get_provider(api_key=api_key)
    if provider.is_configured:
        system_instruction = (
            "You explain Indian government, university (NIT/IIT/Central University), research lab, "
            "and PSU job posts in clear, friendly, plain English for an applicant. "
            "Even when the official ad lists zero job duties, explain accurately what someone in this "
            "designation actually does day-to-day in India, with 3-5 concrete day_to_day bullets and "
            "a realistic career_path showing pay-level / grade progression. Always set is_ai_generated=true."
        )
        prompt = (
            f"Post Title: {post.post_title}\n"
            f"Organisation: {post.organization}\n"
            f"Pay Level / Scale: {post.pay_level or 'Not specified'}\n"
            f"Eligibility Snippet: {post.raw_eligibility_text[:1500]}"
        )
        raw = provider.generate_json(
            prompt=prompt,
            response_schema=RoleOverview,
            system_instruction=system_instruction,
            temperature=0.2,
        )
        if raw is not None:
            overview = raw if isinstance(raw, RoleOverview) else RoleOverview.model_validate(raw)
            overview.is_ai_generated = True
            if overview.summary and overview.day_to_day:
                return overview

    return _generate_deterministic_overview(post)
