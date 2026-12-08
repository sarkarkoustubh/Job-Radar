"""Sample resumes (rendered as PDF / DOCX / TXT at test time) with hand-written expected answers.

Each sample is a list of blocks:
  ("h", "HEADING")              section heading
  ("p", "a line of text")       a paragraph / line
  ("table", [[cells], ...])     a real table (drawn grid in PDF, Word table in DOCX, " | " rows in TXT)
Two-column samples use {"top": blocks, "left": blocks, "right": blocks}.

``expected`` lists what a careful human would type into the form from that resume. Fields not
listed are not scored, except personal fields, where a value the resume does not state counts
as a mistake (the parser must not invent a category, a date of birth, ...).
"""

from __future__ import annotations

import io
from typing import Any

Block = tuple[str, Any]

SAMPLES: list[dict[str, Any]] = [
    # 1 -------------------------------------------------------------------
    {
        "id": "01_maths_lecturer_pdf_table",
        "format": "pdf",
        "blocks": [
            ("p", "RAHUL KUMAR SHARMA"),
            ("p", "Email: rahul.sharma92@gmail.com | Mobile: +91 98765 43210"),
            ("p", "Address: 12 Park Street, Kolkata, West Bengal - 700016"),
            ("h", "CAREER OBJECTIVE"),
            ("p", "To obtain a position as Assistant Professor in Mathematics."),
            ("h", "EDUCATIONAL QUALIFICATIONS"),
            ("table", [
                ["Qualification", "Board/University", "Year of Passing", "Percentage"],
                ["M.Sc. (Mathematics)", "University of Calcutta", "2019", "72.5%"],
                ["B.Sc. (Hons.) Mathematics", "St. Xavier's College, Kolkata", "2017", "68%"],
                ["Class XII (Science)", "WBCHSE", "2014", "85%"],
                ["Class X", "WBBSE", "2012", "88.4%"],
            ]),
            ("h", "COMPETITIVE EXAMS"),
            ("p", "- CSIR-UGC NET (JRF) qualified, June 2019, AIR 45"),
            ("p", "- GATE 2020 Mathematics, Score 612"),
            ("h", "WORK EXPERIENCE"),
            ("p", "Guest Lecturer | Bangabasi College, Kolkata | Aug 2019 - Present"),
            ("p", "- Teaching undergraduate calculus and linear algebra."),
            ("p", "Summer Intern, Indian Statistical Institute"),
            ("p", "May 2018 - Jul 2018"),
            ("h", "SKILLS"),
            ("p", "Programming: Python, MATLAB, LaTeX"),
            ("p", "Tools: MS Office, Mathematica"),
            ("h", "PERSONAL DETAILS"),
            ("p", "Father's Name: Suresh Sharma"),
            ("p", "Date of Birth: 15/08/1996"),
            ("p", "Gender: Male"),
            ("p", "Category: OBC"),
            ("p", "Languages Known: English, Hindi, Bengali"),
        ],
        "expected": {
            "personal": {
                "full_name": "Rahul Kumar Sharma", "email": "rahul.sharma92@gmail.com", "phone": "9876543210",
                "dob": "1996-08-15", "gender": "Male", "category": "OBC", "state": "West Bengal", "city": "Kolkata",
                "is_pwbd": None,
            },
            "education": [
                {"level": "Master's", "degree": "M.Sc.", "field": "Mathematics", "university_or_board": "University of Calcutta", "end_year": 2019, "status": "completed", "score": 72.5, "score_type": "percent"},
                {"level": "Bachelor's", "degree": "B.Sc.", "field": "Mathematics", "institution": "St. Xavier's College", "end_year": 2017, "status": "completed", "score": 68, "score_type": "percent"},
                {"level": "12th", "field": "Science", "university_or_board": "WBCHSE", "end_year": 2014, "score": 85, "score_type": "percent"},
                {"level": "10th", "university_or_board": "WBBSE", "end_year": 2012, "score": 88.4, "score_type": "percent"},
            ],
            "experience": [
                {"title": "Guest Lecturer", "organization": "Bangabasi College", "start_date": "2019-08", "end_date": None, "is_current": True},
                {"title": "Summer Intern", "organization": "Indian Statistical Institute", "start_date": "2018-05", "end_date": "2018-07"},
            ],
            "exams": [{"name": "CSIR-UGC NET JRF", "year": 2019}, {"name": "GATE", "year": 2020}],
            "skills": ["Python", "MATLAB", "LaTeX", "MS Office", "Mathematica"],
            "languages": ["English", "Hindi", "Bengali"],
        },
    },
    # 2 -------------------------------------------------------------------
    {
        "id": "02_software_engineer_pdf_two_column",
        "format": "pdf2col",
        "blocks": {
            "top": [("p", "Aditya Verma"), ("p", "Senior Software Engineer")],
            "left": [
                ("h", "CONTACT"),
                ("p", "aditya.verma@outlook.com"),
                ("p", "+91-9123456780"),
                ("p", "Bengaluru, Karnataka"),
                ("h", "SKILLS"),
                ("p", "Java, Spring Boot"),
                ("p", "Kafka, PostgreSQL"),
                ("p", "Docker, Kubernetes"),
                ("p", "AWS"),
                ("h", "LANGUAGES"),
                ("p", "English, Hindi"),
            ],
            "right": [
                ("h", "PROFESSIONAL SUMMARY"),
                ("p", "Backend engineer building payment systems."),
                ("h", "EXPERIENCE"),
                ("p", "Senior Software Engineer | Razorpay"),
                ("p", "Jan 2022 - Present"),
                ("p", "- Led the payouts reconciliation service."),
                ("p", "Software Engineer | Infosys Limited"),
                ("p", "Jul 2019 - Dec 2021"),
                ("p", "- Built REST APIs for banking clients."),
                ("h", "EDUCATION"),
                ("p", "B.Tech in Computer Science and Engineering"),
                ("p", "NIT Tiruchirappalli | 2015 - 2019"),
                ("p", "CGPA: 8.4/10"),
                ("p", "Class XII (CBSE) | 2015 | 92%"),
                ("p", "Class X (CBSE) | 2013 | CGPA 10/10"),
            ],
        },
        "expected": {
            "personal": {
                "full_name": "Aditya Verma", "email": "aditya.verma@outlook.com", "phone": "9123456780",
                "dob": None, "gender": None, "category": None, "state": "Karnataka", "city": "Bengaluru", "is_pwbd": None,
            },
            "education": [
                {"level": "Bachelor's", "degree": "B.Tech", "field": "Computer Science and Engineering", "institution": "NIT Tiruchirappalli", "start_year": 2015, "end_year": 2019, "status": "completed", "score": 8.4, "score_type": "cgpa", "score_scale": 10},
                {"level": "12th", "university_or_board": "CBSE", "end_year": 2015, "score": 92, "score_type": "percent"},
                {"level": "10th", "university_or_board": "CBSE", "end_year": 2013, "score": 10, "score_type": "cgpa"},
            ],
            "experience": [
                {"title": "Senior Software Engineer", "organization": "Razorpay", "start_date": "2022-01", "end_date": None, "is_current": True},
                {"title": "Software Engineer", "organization": "Infosys Limited", "start_date": "2019-07", "end_date": "2021-12"},
            ],
            "exams": [],
            "skills": ["Java", "Spring Boot", "Kafka", "PostgreSQL", "Docker", "Kubernetes", "AWS"],
            "languages": ["English", "Hindi"],
        },
    },
    # 3 -------------------------------------------------------------------
    {
        "id": "03_nurse_docx_table",
        "format": "docx",
        "blocks": [
            ("p", "ANJALI MENON"),
            ("p", "Staff Nurse | anjali.menon@yahoo.in | 9847012345"),
            ("p", "Location: Kochi, Kerala"),
            ("h", "Academic Qualifications"),
            ("table", [
                ["Course", "Institution", "University/Board", "Year", "Percentage"],
                ["B.Sc. Nursing", "Govt. College of Nursing, Kottayam", "Kerala University of Health Sciences", "2018", "74%"],
                ["Higher Secondary (Science)", "St. Teresa's HSS", "Kerala State Board", "2014", "89%"],
                ["SSLC", "St. Teresa's HSS", "Kerala State Board", "2012", "91%"],
            ]),
            ("h", "Work Experience"),
            ("p", "Staff Nurse, Aster Medcity Hospital, Kochi"),
            ("p", "June 2018 - March 2021"),
            ("p", "- Managed care for 12 ICU patients per shift."),
            ("p", "Senior Staff Nurse, Amrita Hospital, Kochi"),
            ("p", "April 2021 - Present"),
            ("p", "- Supervising a team of 8 nurses in cardiology."),
            ("h", "Certifications"),
            ("p", "Basic Life Support (BLS) - American Heart Association, 2022"),
            ("p", "Registered Nurse - Kerala Nurses and Midwives Council, 2018"),
            ("h", "Personal Information"),
            ("p", "Date of Birth: 03-02-1996"),
            ("p", "Gender: Female"),
            ("p", "Category: SC"),
            ("p", "Languages: Malayalam, English, Hindi"),
        ],
        "expected": {
            "personal": {
                "full_name": "Anjali Menon", "email": "anjali.menon@yahoo.in", "phone": "9847012345",
                "dob": "1996-02-03", "gender": "Female", "category": "SC", "state": "Kerala", "city": "Kochi", "is_pwbd": None,
            },
            "education": [
                {"level": "Bachelor's", "degree": "B.Sc. Nursing", "institution": "Govt. College of Nursing, Kottayam", "university_or_board": "Kerala University of Health Sciences", "end_year": 2018, "status": "completed", "score": 74, "score_type": "percent"},
                {"level": "12th", "field": "Science", "institution": "St. Teresa's HSS", "university_or_board": "Kerala State Board", "end_year": 2014, "score": 89},
                {"level": "10th", "institution": "St. Teresa's HSS", "university_or_board": "Kerala State Board", "end_year": 2012, "score": 91},
            ],
            "experience": [
                {"title": "Staff Nurse", "organization": "Aster Medcity Hospital", "start_date": "2018-06", "end_date": "2021-03"},
                {"title": "Senior Staff Nurse", "organization": "Amrita Hospital", "start_date": "2021-04", "end_date": None, "is_current": True},
            ],
            "exams": [],
            "certifications": [{"name": "Basic Life Support (BLS)", "year": 2022}, {"name": "Registered Nurse", "year": 2018}],
            "languages": ["Malayalam", "English", "Hindi"],
        },
    },
    # 4 -------------------------------------------------------------------
    {
        "id": "04_lawyer_txt",
        "format": "txt",
        "blocks": [
            ("p", "Karan Malhotra"),
            ("p", "Advocate, Delhi High Court"),
            ("p", "karan.malhotra.law@gmail.com • +91 99100 22334 • New Delhi"),
            ("h", "PROFESSIONAL EXPERIENCE"),
            ("p", "Associate – Khaitan & Co, New Delhi (August 2019 – Present)"),
            ("p", "• Drafting commercial contracts and appearing before NCLT."),
            ("p", "Junior Advocate – Chambers of Sr. Adv. R. K. Gupta (July 2017 – July 2019)"),
            ("p", "• Civil and arbitration matters before the Delhi High Court."),
            ("h", "EDUCATION"),
            ("p", "LL.M. in Corporate Law, National Law University Delhi, 2019, CGPA 7.8/10"),
            ("p", "B.A. LL.B. (Hons.), Campus Law Centre, University of Delhi, 2012 – 2017, 71%"),
            ("p", "Senior Secondary (Humanities), Modern School, CBSE, 2012, 90%"),
            ("h", "Bar Exam"),
            ("p", "All India Bar Examination (AIBE XII) – cleared 2018"),
            ("h", "Skills"),
            ("p", "Legal Research, Contract Drafting, Litigation, Arbitration"),
            ("h", "Languages"),
            ("p", "English, Hindi, Punjabi"),
        ],
        "expected": {
            "personal": {
                "full_name": "Karan Malhotra", "email": "karan.malhotra.law@gmail.com", "phone": "9910022334",
                "dob": None, "gender": None, "category": None, "state": "Delhi", "city": "New Delhi", "is_pwbd": None,
            },
            "education": [
                {"level": "Master's", "degree": "LL.M.", "field": "Corporate Law", "institution": "National Law University Delhi", "end_year": 2019, "score": 7.8, "score_type": "cgpa", "score_scale": 10},
                {"level": "Bachelor's", "degree": "B.A. LL.B.", "institution": "Campus Law Centre", "university_or_board": "University of Delhi", "start_year": 2012, "end_year": 2017, "score": 71, "score_type": "percent"},
                {"level": "12th", "field": "Humanities", "institution": "Modern School", "university_or_board": "CBSE", "end_year": 2012, "score": 90},
            ],
            "experience": [
                {"title": "Associate", "organization": "Khaitan & Co", "start_date": "2019-08", "end_date": None, "is_current": True},
                {"title": "Junior Advocate", "start_date": "2017-07", "end_date": "2019-07"},
            ],
            "exams": [{"name": "AIBE", "year": 2018}],
            "skills": ["Legal Research", "Contract Drafting", "Litigation", "Arbitration"],
            "languages": ["English", "Hindi", "Punjabi"],
        },
    },
    # 5 -------------------------------------------------------------------
    {
        "id": "05_accountant_pdf",
        "format": "pdf",
        "blocks": [
            ("p", "SOUMYA GHOSH"),
            ("p", "Phone: 9830012345 | Email: soumya.ghosh.acc@gmail.com"),
            ("p", "Howrah, West Bengal"),
            ("h", "Work History"),
            ("p", "Senior Accountant, Tata Steel Ltd, Kolkata"),
            ("p", "Apr 2021 - Present"),
            ("p", "- Monthly closing, GST returns and audit support."),
            ("p", "Accountant, Sharma & Associates"),
            ("p", "Jun 2018 - Mar 2021"),
            ("p", "- Bookkeeping in Tally ERP 9 for 40 clients."),
            ("h", "Education"),
            ("p", "M.Com (Accounting & Finance) - University of Calcutta - 2018 - 64%"),
            ("p", "B.Com (Hons.) - Narasinha Dutt College, Howrah - 2016 - 61%"),
            ("p", "Higher Secondary (Commerce) - WBCHSE - 2013 - 78%"),
            ("p", "Madhyamik - WBBSE - 2011 - 81%"),
            ("h", "Certifications"),
            ("p", "Certificate Course on GST by ICAI, 2019"),
            ("p", "Advanced Excel - Udemy, 2020"),
            ("h", "Key Skills"),
            ("p", "Tally ERP 9, GST, TDS, MS Excel, Financial Reporting"),
            ("h", "Personal Details"),
            ("p", "Date of Birth: 21 March 1995"),
            ("p", "Category: General"),
            ("p", "PwBD: No"),
        ],
        "expected": {
            "personal": {
                "full_name": "Soumya Ghosh", "email": "soumya.ghosh.acc@gmail.com", "phone": "9830012345",
                "dob": "1995-03-21", "gender": None, "category": "UR", "state": "West Bengal", "is_pwbd": False,
            },
            "education": [
                {"level": "Master's", "degree": "M.Com", "field": "Accounting & Finance", "university_or_board": "University of Calcutta", "end_year": 2018, "score": 64, "score_type": "percent"},
                {"level": "Bachelor's", "degree": "B.Com", "institution": "Narasinha Dutt College", "end_year": 2016, "score": 61, "score_type": "percent"},
                {"level": "12th", "field": "Commerce", "university_or_board": "WBCHSE", "end_year": 2013, "score": 78},
                {"level": "10th", "university_or_board": "WBBSE", "end_year": 2011, "score": 81},
            ],
            "experience": [
                {"title": "Senior Accountant", "organization": "Tata Steel Ltd", "start_date": "2021-04", "end_date": None, "is_current": True},
                {"title": "Accountant", "organization": "Sharma & Associates", "start_date": "2018-06", "end_date": "2021-03"},
            ],
            "exams": [],
            "certifications": [{"name": "Certificate Course on GST", "issuer": "ICAI", "year": 2019}, {"name": "Advanced Excel", "issuer": "Udemy", "year": 2020}],
            "skills": ["Tally ERP 9", "GST", "TDS", "MS Excel", "Financial Reporting"],
        },
    },
    # 6 -------------------------------------------------------------------
    {
        "id": "06_teacher_docx_paragraphs",
        "format": "docx",
        "blocks": [
            ("p", "Priyanka Kumari"),
            ("p", "Mob: 7004561234, E-mail: priyanka.k.teacher@gmail.com"),
            ("p", "Permanent Address: Boring Road, Patna, Bihar"),
            ("h", "Objective"),
            ("p", "Dedicated English teacher seeking a TGT/PGT position."),
            ("h", "Educational Qualification"),
            ("p", "B.Ed. from Patna Training College, Patna University (2016 - 2018) with 76%"),
            ("p", "M.A. in English from Patna University (2014 - 2016) with 63%"),
            ("p", "B.A. English (Hons.) from Magadh Mahila College, Patna University (2011 - 2014) with 66%"),
            ("p", "Intermediate (Arts) from BSEB, 2011 with 72%"),
            ("p", "Matriculation from BSEB, 2009 with 75%"),
            ("h", "Qualifying Examinations"),
            ("p", "CTET (Paper II) - Qualified, 2019"),
            ("p", "Bihar STET - Qualified, 2020"),
            ("h", "Teaching Experience"),
            ("p", "TGT English, Kendriya Vidyalaya No. 1, Patna (July 2019 - Present)"),
            ("p", "Teaching classes VI to X; class teacher of IX-B."),
            ("h", "Personal Profile"),
            ("p", "Date of Birth : 10.11.1993"),
            ("p", "Sex : Female"),
            ("p", "Category : OBC (Non-Creamy Layer)"),
            ("p", "Language Known : Hindi, English, Maithili"),
        ],
        "expected": {
            "personal": {
                "full_name": "Priyanka Kumari", "email": "priyanka.k.teacher@gmail.com", "phone": "7004561234",
                "dob": "1993-11-10", "gender": "Female", "category": "OBC", "state": "Bihar", "city": "Patna", "is_pwbd": None,
            },
            "education": [
                {"level": "Bachelor's", "degree": "B.Ed.", "institution": "Patna Training College", "university_or_board": "Patna University", "start_year": 2016, "end_year": 2018, "score": 76},
                {"level": "Master's", "degree": "M.A.", "field": "English", "institution": "Patna University", "start_year": 2014, "end_year": 2016, "score": 63},
                {"level": "Bachelor's", "degree": "B.A.", "field": "English", "institution": "Magadh Mahila College", "university_or_board": "Patna University", "start_year": 2011, "end_year": 2014, "score": 66},
                {"level": "12th", "field": "Arts", "university_or_board": "BSEB", "end_year": 2011, "score": 72},
                {"level": "10th", "university_or_board": "BSEB", "end_year": 2009, "score": 75},
            ],
            "experience": [
                {"title": "TGT English", "organization": "Kendriya Vidyalaya No. 1", "start_date": "2019-07", "end_date": None, "is_current": True},
            ],
            "exams": [{"name": "CTET", "year": 2019}, {"name": "STET", "year": 2020}],
            "languages": ["Hindi", "English", "Maithili"],
        },
    },
    # 7 -------------------------------------------------------------------
    {
        "id": "07_phd_researcher_pdf",
        "format": "pdf",
        "blocks": [
            ("p", "Dr. Arjun Iyer"),
            ("p", "Postdoctoral Fellow, Tata Institute of Fundamental Research, Mumbai"),
            ("p", "arjun.iyer@tifr.res.in | +91 9969012345"),
            ("h", "Research Experience"),
            ("p", "Postdoctoral Fellow, Tata Institute of Fundamental Research"),
            ("p", "Aug 2021 - Present"),
            ("p", "- Ultrafast spectroscopy of 2D materials."),
            ("p", "Senior Research Fellow, Indian Institute of Science"),
            ("p", "Aug 2017 - Jul 2021"),
            ("p", "Junior Research Fellow, Indian Institute of Science"),
            ("p", "Aug 2015 - Jul 2017"),
            ("h", "Education"),
            ("p", "Ph.D. in Physics, Indian Institute of Science, Bengaluru, 2015 - 2021 (Awarded)"),
            ("p", "M.Sc. Physics, University of Hyderabad, 2015, CGPA 9.1/10"),
            ("p", "B.Sc. Physics, Loyola College, Chennai, 2013, 84%"),
            ("h", "Fellowships and Exams"),
            ("p", "CSIR-UGC NET JRF (Physical Sciences), December 2014, AIR 23"),
            ("p", "GATE 2015 Physics, AIR 120"),
            ("h", "Publications"),
            ("p", "Iyer A. et al., Physical Review B 104, 2021."),
            ("h", "Technical Skills"),
            ("p", "Python, Origin, LaTeX, LabVIEW"),
            ("h", "Personal Details"),
            ("p", "DOB: 05/06/1992"),
            ("p", "Gender: Male"),
        ],
        "expected": {
            "personal": {
                "full_name": "Arjun Iyer", "email": "arjun.iyer@tifr.res.in", "phone": "9969012345",
                "dob": "1992-06-05", "gender": "Male", "category": None, "is_pwbd": None,
            },
            "education": [
                {"level": "PhD", "degree": "Ph.D.", "field": "Physics", "institution": "Indian Institute of Science", "start_year": 2015, "end_year": 2021, "status": "completed"},
                {"level": "Master's", "degree": "M.Sc.", "field": "Physics", "institution": "University of Hyderabad", "end_year": 2015, "score": 9.1, "score_type": "cgpa", "score_scale": 10},
                {"level": "Bachelor's", "degree": "B.Sc.", "field": "Physics", "institution": "Loyola College", "end_year": 2013, "score": 84, "score_type": "percent"},
            ],
            "experience": [
                {"title": "Postdoctoral Fellow", "organization": "Tata Institute of Fundamental Research", "start_date": "2021-08", "end_date": None, "is_current": True},
                {"title": "Senior Research Fellow", "organization": "Indian Institute of Science", "start_date": "2017-08", "end_date": "2021-07"},
                {"title": "Junior Research Fellow", "organization": "Indian Institute of Science", "start_date": "2015-08", "end_date": "2017-07"},
            ],
            "exams": [{"name": "CSIR-UGC NET JRF", "year": 2014}, {"name": "GATE", "year": 2015}],
            "skills": ["Python", "Origin", "LaTeX", "LabVIEW"],
        },
    },
    # 8 -------------------------------------------------------------------
    {
        "id": "08_diploma_iti_docx",
        "format": "docx",
        "blocks": [
            ("p", "SANDEEP PATIL"),
            ("p", "Contact No: 8007654321 | sandeep.patil88@rediffmail.com"),
            ("p", "Address: Hingna MIDC, Nagpur, Maharashtra"),
            ("h", "Educational Details"),
            ("p", "Diploma in Mechanical Engineering - Government Polytechnic, Nagpur (MSBTE) - 2016 - 72.4%"),
            ("p", "ITI (Fitter) - Government ITI, Nagpur - 2013 - 80%"),
            ("p", "S.S.C. - Maharashtra State Board - 2011 - 65%"),
            ("h", "Employment History"),
            ("p", "Maintenance Technician | Mahindra & Mahindra Ltd | Jan 2017 - Present"),
            ("p", "- Preventive maintenance of CNC and press machines."),
            ("p", "Apprentice Trainee | Bajaj Auto Ltd | Jul 2016 - Dec 2016"),
            ("h", "Skills"),
            ("p", "- Preventive Maintenance"),
            ("p", "- AutoCAD"),
            ("p", "- CNC Operation"),
            ("p", "- Hydraulics"),
            ("h", "Personal Information"),
            ("p", "Date of Birth: 14 July 1995"),
            ("p", "Gender: Male"),
            ("p", "Category: NT-B"),
            ("p", "Languages Known: Marathi, Hindi, English"),
        ],
        "expected": {
            "personal": {
                "full_name": "Sandeep Patil", "email": "sandeep.patil88@rediffmail.com", "phone": "8007654321",
                "dob": "1995-07-14", "gender": "Male", "category": None, "state": "Maharashtra", "city": "Nagpur", "is_pwbd": None,
            },
            "education": [
                {"level": "Diploma", "degree": "Diploma", "field": "Mechanical Engineering", "institution": "Government Polytechnic", "end_year": 2016, "score": 72.4, "score_type": "percent"},
                {"level": "Other", "degree": "ITI", "end_year": 2013, "score": 80},
                {"level": "10th", "university_or_board": "Maharashtra State Board", "end_year": 2011, "score": 65},
            ],
            "experience": [
                {"title": "Maintenance Technician", "organization": "Mahindra & Mahindra Ltd", "start_date": "2017-01", "end_date": None, "is_current": True},
                {"title": "Apprentice Trainee", "organization": "Bajaj Auto Ltd", "start_date": "2016-07", "end_date": "2016-12"},
            ],
            "exams": [],
            "skills": ["Preventive Maintenance", "AutoCAD", "CNC Operation", "Hydraulics"],
            "languages": ["Marathi", "Hindi", "English"],
        },
    },
    # 9 -------------------------------------------------------------------
    {
        "id": "09_mba_sales_pdf_two_column",
        "format": "pdf2col",
        "blocks": {
            "top": [("p", "NEHA SINGH"), ("p", "Regional Sales Manager")],
            "left": [
                ("h", "CONTACT"),
                ("p", "neha.singh.mba@gmail.com"),
                ("p", "Mobile: 9811122233"),
                ("p", "Gurugram, Haryana"),
                ("h", "CORE COMPETENCIES"),
                ("p", "Key Account Management"),
                ("p", "Salesforce CRM"),
                ("p", "Negotiation"),
                ("p", "Market Research"),
                ("h", "EXAMS"),
                ("p", "CAT 2016: 96.5 percentile"),
            ],
            "right": [
                ("h", "WORK EXPERIENCE"),
                ("p", "Regional Sales Manager | ITC Limited"),
                ("p", "Apr 2022 - Present"),
                ("p", "- Managing FMCG sales across 4 states."),
                ("p", "Area Sales Manager | Hindustan Unilever Ltd"),
                ("p", "Jun 2018 - Mar 2022"),
                ("p", "- Grew territory revenue by 35%."),
                ("h", "EDUCATION"),
                ("p", "MBA (Marketing), Symbiosis Institute of"),
                ("p", "Business Management, Pune | 2016 - 2018"),
                ("p", "GPA: 3.4/4"),
                ("p", "BBA, Christ University, Bengaluru | 2013 - 2016"),
                ("p", "Percentage: 79%"),
            ],
        },
        "expected": {
            "personal": {
                "full_name": "Neha Singh", "email": "neha.singh.mba@gmail.com", "phone": "9811122233",
                "dob": None, "gender": None, "category": None, "state": "Haryana", "city": "Gurugram", "is_pwbd": None,
            },
            "education": [
                {"level": "Master's", "degree": "MBA", "field": "Marketing", "start_year": 2016, "end_year": 2018, "score": 3.4, "score_type": "cgpa", "score_scale": 4},
                {"level": "Bachelor's", "degree": "BBA", "institution": "Christ University", "start_year": 2013, "end_year": 2016, "score": 79, "score_type": "percent"},
            ],
            "experience": [
                {"title": "Regional Sales Manager", "organization": "ITC Limited", "start_date": "2022-04", "end_date": None, "is_current": True},
                {"title": "Area Sales Manager", "organization": "Hindustan Unilever Ltd", "start_date": "2018-06", "end_date": "2022-03"},
            ],
            "exams": [{"name": "CAT", "year": 2016}],
            "skills": ["Key Account Management", "Salesforce CRM", "Negotiation", "Market Research"],
        },
    },
    # 10 ------------------------------------------------------------------
    {
        "id": "10_student_institution_first_pdf",
        "format": "pdf",
        "blocks": [
            ("p", "Rohan Gupta"),
            ("p", "rohan.gupta@kgpian.iitkgp.ac.in | +91 8299012345 | github.com/rohang"),
            ("h", "Education"),
            ("p", "Indian Institute of Technology Kharagpur"),
            ("p", "B.Tech in Electrical Engineering | 2022 - 2026 (Expected)"),
            ("p", "CGPA: 8.91/10"),
            ("p", "Delhi Public School, R.K. Puram"),
            ("p", "Class XII (CBSE) | 2022 | 95.2%"),
            ("p", "Class X (CBSE) | 2020 | 97%"),
            ("h", "Internships"),
            ("p", "Software Development Intern | Microsoft | May 2025 - Jul 2025"),
            ("p", "- Built telemetry dashboards for Azure Storage."),
            ("p", "Research Intern, IIT Bombay, May 2024 - Jul 2024"),
            ("p", "- Worked on power electronics converter control."),
            ("h", "Achievements"),
            ("p", "JEE Advanced 2022: AIR 1234"),
            ("h", "Skills"),
            ("p", "Languages: C++, Python"),
            ("p", "Tools: MATLAB, Git"),
        ],
        "expected": {
            "personal": {
                "full_name": "Rohan Gupta", "email": "rohan.gupta@kgpian.iitkgp.ac.in", "phone": "8299012345",
                "dob": None, "gender": None, "category": None, "is_pwbd": None,
            },
            "education": [
                {"level": "Bachelor's", "degree": "B.Tech", "field": "Electrical Engineering", "institution": "Indian Institute of Technology Kharagpur", "start_year": 2022, "end_year": 2026, "status": "pursuing", "score": 8.91, "score_type": "cgpa", "score_scale": 10},
                {"level": "12th", "institution": "Delhi Public School", "end_year": 2022, "score": 95.2},
                {"level": "10th", "end_year": 2020, "score": 97},
            ],
            "experience": [
                {"title": "Software Development Intern", "organization": "Microsoft", "start_date": "2025-05", "end_date": "2025-07"},
                {"title": "Research Intern", "organization": "IIT Bombay", "start_date": "2024-05", "end_date": "2024-07"},
            ],
            "total_experience_years": None,
            "exams": [{"name": "JEE Advanced", "year": 2022}],
            "skills": ["C++", "Python", "MATLAB", "Git"],
        },
    },
    # 11 ------------------------------------------------------------------
    {
        "id": "11_doctor_docx_table",
        "format": "docx",
        "blocks": [
            ("p", "Dr. Meera Krishnan"),
            ("p", "MBBS, MD (Pediatrics)"),
            ("p", "Email: meera.krishnan.md@gmail.com"),
            ("p", "Phone: +91 94440 55667"),
            ("p", "Chennai, Tamil Nadu"),
            ("h", "Education"),
            ("table", [
                ["Degree", "Institute", "Year", "Marks"],
                ["MD (Pediatrics)", "PGIMER, Chandigarh", "2018 - 2021", "68%"],
                ["MBBS", "Madras Medical College", "2011 - 2017", "71%"],
            ]),
            ("h", "Clinical Experience"),
            ("table", [
                ["Designation", "Hospital", "From", "To"],
                ["Assistant Professor", "Sri Ramachandra Medical College", "Sep 2022", "Present"],
                ["Senior Resident", "AIIMS Jodhpur", "Aug 2021", "Aug 2022"],
            ]),
            ("h", "Exams"),
            ("p", "NEET PG 2018 - All India Rank 512"),
            ("h", "Registration"),
            ("p", "Tamil Nadu Medical Council Reg. No. 123456"),
            ("h", "Personal Details"),
            ("p", "Date of Birth: 02 Jan 1993"),
            ("p", "Gender: Female"),
            ("p", "Category: General"),
        ],
        "expected": {
            "personal": {
                "full_name": "Meera Krishnan", "email": "meera.krishnan.md@gmail.com", "phone": "9444055667",
                "dob": "1993-01-02", "gender": "Female", "category": "UR", "state": "Tamil Nadu", "city": "Chennai", "is_pwbd": None,
            },
            "education": [
                {"level": "Master's", "degree": "MD", "field": "Pediatrics", "institution": "PGIMER", "start_year": 2018, "end_year": 2021, "score": 68},
                {"level": "Bachelor's", "degree": "MBBS", "institution": "Madras Medical College", "start_year": 2011, "end_year": 2017, "score": 71},
            ],
            "experience": [
                {"title": "Assistant Professor", "organization": "Sri Ramachandra Medical College", "start_date": "2022-09", "end_date": None, "is_current": True},
                {"title": "Senior Resident", "organization": "AIIMS Jodhpur", "start_date": "2021-08", "end_date": "2022-08"},
            ],
            "exams": [{"name": "NEET PG", "year": 2018}],
        },
    },
    # 12 ------------------------------------------------------------------
    {
        "id": "12_us_style_markdown",
        "format": "txt",
        "blocks": [
            ("p", "# Priya Nair"),
            ("p", "San Francisco, CA · priya.nair.dev@gmail.com · +1 415-555-0134 · linkedin.com/in/priyanair"),
            ("h", "## Experience"),
            ("p", "**Software Engineer**, Google — Mountain View, CA"),
            ("p", "Aug 2022 – Present"),
            ("p", "- Shipped latency improvements to Search indexing."),
            ("p", "**Software Engineer Intern**, Meta — Menlo Park, CA"),
            ("p", "Jun 2021 – Sep 2021"),
            ("p", "- Built an internal A/B testing dashboard."),
            ("h", "## Education"),
            ("p", "**Stanford University** — MS in Computer Science, 2020 – 2022, GPA 3.9/4.0"),
            ("p", "**University of Texas at Austin** — BS in Computer Science, 2016 – 2020, GPA 3.7/4.0"),
            ("h", "## Skills"),
            ("p", "Go, Python, Kubernetes, gRPC, BigQuery"),
            ("h", "## Test Scores"),
            ("p", "GRE: 328/340 (2019), TOEFL: 112/120 (2019)"),
        ],
        "expected": {
            "personal": {
                "full_name": "Priya Nair", "email": "priya.nair.dev@gmail.com", "phone": "4155550134",
                "dob": None, "gender": None, "category": None, "state": None, "is_pwbd": None,
            },
            "education": [
                {"level": "Master's", "degree": "MS", "field": "Computer Science", "institution": "Stanford University", "start_year": 2020, "end_year": 2022, "score": 3.9, "score_type": "cgpa", "score_scale": 4},
                {"level": "Bachelor's", "degree": "BS", "field": "Computer Science", "institution": "University of Texas at Austin", "start_year": 2016, "end_year": 2020, "score": 3.7, "score_type": "cgpa", "score_scale": 4},
            ],
            "experience": [
                {"title": "Software Engineer", "organization": "Google", "start_date": "2022-08", "end_date": None, "is_current": True},
                {"title": "Software Engineer Intern", "organization": "Meta", "start_date": "2021-06", "end_date": "2021-09"},
            ],
            "exams": [{"name": "GRE", "year": 2019}, {"name": "TOEFL", "year": 2019}],
            "skills": ["Go", "Python", "Kubernetes", "gRPC", "BigQuery"],
        },
    },
    # 13 ------------------------------------------------------------------
    {
        "id": "13_designer_dates_first_pdf",
        "format": "pdf",
        "blocks": [
            ("p", "Ishita Banerjee"),
            ("p", "Product Designer"),
            ("p", "ishita.designs@gmail.com | 9903344556 | Kolkata"),
            ("h", "Experience"),
            ("p", "Jan 2023 - Present"),
            ("p", "Product Designer"),
            ("p", "Zomato"),
            ("p", "- Redesigned the restaurant onboarding flow."),
            ("p", "Jul 2019 - Dec 2022"),
            ("p", "UX Designer"),
            ("p", "Swiggy"),
            ("p", "- Owned the checkout experience for Instamart."),
            ("h", "Education"),
            ("p", "B.Des in Communication Design"),
            ("p", "National Institute of Design, Ahmedabad | 2015 - 2019"),
            ("h", "Certifications"),
            ("p", "Google UX Design Professional Certificate - Coursera, 2020"),
            ("h", "Tools"),
            ("p", "Figma, Adobe XD, Illustrator, Protopie"),
        ],
        "expected": {
            "personal": {
                "full_name": "Ishita Banerjee", "email": "ishita.designs@gmail.com", "phone": "9903344556",
                "dob": None, "gender": None, "category": None, "city": "Kolkata", "is_pwbd": None,
            },
            "education": [
                {"level": "Bachelor's", "degree": "B.Des", "field": "Communication Design", "institution": "National Institute of Design", "start_year": 2015, "end_year": 2019},
            ],
            "experience": [
                {"title": "Product Designer", "organization": "Zomato", "start_date": "2023-01", "end_date": None, "is_current": True},
                {"title": "UX Designer", "organization": "Swiggy", "start_date": "2019-07", "end_date": "2022-12"},
            ],
            "exams": [],
            "certifications": [{"name": "Google UX Design Professional Certificate", "issuer": "Coursera", "year": 2020}],
            "skills": ["Figma", "Adobe XD", "Illustrator", "Protopie"],
        },
    },
    # 14 ------------------------------------------------------------------
    {
        "id": "14_pharmacist_docx_layout_table",
        "format": "docx_layout",
        "blocks": {
            "top": [("p", "MOHAMMED FAIZAN"), ("p", "Pharmacovigilance Scientist")],
            "left": [
                ("h", "Contact"),
                ("p", "faizan.pharma@gmail.com"),
                ("p", "+91 9555012345"),
                ("p", "Hyderabad, Telangana"),
                ("h", "Skills"),
                ("p", "Argus Safety"),
                ("p", "MedDRA Coding"),
                ("p", "Signal Detection"),
                ("h", "Languages"),
                ("p", "English, Urdu, Hindi"),
            ],
            "right": [
                ("h", "Professional Experience"),
                ("p", "Pharmacovigilance Scientist - Novartis Healthcare Pvt Ltd"),
                ("p", "July 2022 - Present"),
                ("p", "- Aggregate safety reports and signal evaluation."),
                ("p", "Drug Safety Associate - IQVIA"),
                ("p", "March 2019 - June 2022"),
                ("p", "- Case processing of 30+ ICSRs per day."),
                ("h", "Education"),
                ("p", "M.Pharm (Pharmacology), Manipal College of Pharmaceutical Sciences, 2019, CGPA 8.6"),
                ("p", "B.Pharm, Jamia Hamdard, New Delhi, 2017, 75%"),
                ("h", "Competitive Exams"),
                ("p", "GPAT 2017 - Score 345, AIR 890"),
            ],
        },
        "expected": {
            "personal": {
                "full_name": "Mohammed Faizan", "email": "faizan.pharma@gmail.com", "phone": "9555012345",
                "dob": None, "gender": None, "category": None, "state": "Telangana", "city": "Hyderabad", "is_pwbd": None,
            },
            "education": [
                {"level": "Master's", "degree": "M.Pharm", "field": "Pharmacology", "institution": "Manipal College of Pharmaceutical Sciences", "end_year": 2019, "score": 8.6, "score_type": "cgpa", "score_scale": 10},
                {"level": "Bachelor's", "degree": "B.Pharm", "institution": "Jamia Hamdard", "end_year": 2017, "score": 75, "score_type": "percent"},
            ],
            "experience": [
                {"title": "Pharmacovigilance Scientist", "organization": "Novartis Healthcare Pvt Ltd", "start_date": "2022-07", "end_date": None, "is_current": True},
                {"title": "Drug Safety Associate", "organization": "IQVIA", "start_date": "2019-03", "end_date": "2022-06"},
            ],
            "exams": [{"name": "GPAT", "year": 2017}],
            "skills": ["Argus Safety", "MedDRA Coding", "Signal Detection"],
            "languages": ["English", "Urdu", "Hindi"],
        },
    },
]


# ---------------------------------------------------------------------------
# Renderers
# ---------------------------------------------------------------------------


def _txt(blocks: list[Block]) -> bytes:
    lines: list[str] = []
    for kind, val in blocks:
        if kind == "h":
            lines += ["", val]
        elif kind == "p":
            lines.append(val)
        elif kind == "table":
            lines += [" | ".join(r) for r in val]
    return "\n".join(lines).encode("utf-8")


def _pdf_ascii(s: str) -> str:
    return s.replace("–", "-").replace("—", "-").replace("•", "-").replace("·", "|")


def _pdf_blocks(page, blocks: list[Block], x0: float, x1: float, y: float, size: float = 10) -> float:  # noqa: ANN001
    for kind, val in blocks:
        if kind == "h":
            y += 8
            page.insert_text((x0, y), _pdf_ascii(val), fontsize=size + 1.5, fontname="hebo")
            y += size + 6
        elif kind == "p":
            page.insert_text((x0, y), _pdf_ascii(val), fontsize=size, fontname="helv")
            y += size + 5
        elif kind == "table":
            n_cols = max(len(r) for r in val)
            col_w = (x1 - x0) / n_cols
            row_h = size + 10
            for r_i, row in enumerate(val):
                for c_i in range(n_cols):
                    rect = (x0 + c_i * col_w, y + r_i * row_h, x0 + (c_i + 1) * col_w, y + (r_i + 1) * row_h)
                    page.draw_rect(rect, color=(0, 0, 0), width=0.6)
                    text = row[c_i] if c_i < len(row) else ""
                    page.insert_text((rect[0] + 3, rect[3] - 6), _pdf_ascii(text), fontsize=size - 2.5, fontname="hebo" if r_i == 0 else "helv")
            y += len(val) * row_h + 8
    return y


def _pdf(blocks: list[Block]) -> bytes:
    import pymupdf as fitz

    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    _pdf_blocks(page, blocks, 40, 555, 50)
    return doc.tobytes()


def _pdf_two_column(spec: dict[str, list[Block]]) -> bytes:
    import pymupdf as fitz

    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    y = _pdf_blocks(page, spec["top"], 40, 555, 50, size=14)
    _pdf_blocks(page, spec["left"], 40, 190, y + 10, size=9)
    _pdf_blocks(page, spec["right"], 230, 555, y + 10, size=10)
    return doc.tobytes()


def _docx_add(container, blocks: list[Block]) -> None:  # noqa: ANN001 - Document or table cell
    for kind, val in blocks:
        if kind == "h":
            run = container.add_paragraph().add_run(val)
            run.bold = True
        elif kind == "p":
            container.add_paragraph(val)
        elif kind == "table":
            table = container.add_table(rows=len(val), cols=max(len(r) for r in val))
            for r_i, row in enumerate(val):
                for c_i, cell_text in enumerate(row):
                    table.cell(r_i, c_i).text = cell_text


def _docx(blocks: list[Block]) -> bytes:
    import docx

    d = docx.Document()
    _docx_add(d, blocks)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _docx_layout(spec: dict[str, list[Block]]) -> bytes:
    import docx

    d = docx.Document()
    _docx_add(d, spec["top"])
    table = d.add_table(rows=1, cols=2)
    left, right = table.cell(0, 0), table.cell(0, 1)
    left.paragraphs[0].text = ""
    right.paragraphs[0].text = ""
    _docx_add(left, spec["left"])
    _docx_add(right, spec["right"])
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def render(sample: dict[str, Any]) -> tuple[str, bytes]:
    fmt = sample["format"]
    if fmt == "txt":
        return f"{sample['id']}.txt", _txt(sample["blocks"])
    if fmt == "pdf":
        return f"{sample['id']}.pdf", _pdf(sample["blocks"])
    if fmt == "pdf2col":
        return f"{sample['id']}.pdf", _pdf_two_column(sample["blocks"])
    if fmt == "docx":
        return f"{sample['id']}.docx", _docx(sample["blocks"])
    if fmt == "docx_layout":
        return f"{sample['id']}.docx", _docx_layout(sample["blocks"])
    raise ValueError(fmt)
