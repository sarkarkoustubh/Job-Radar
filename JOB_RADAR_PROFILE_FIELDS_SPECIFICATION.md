# Job Radar - Profile Fields Specification & CV Auto-fill Guide

**Document Version:** 1.0  
**Last Updated:** December 8, 2026  
**Purpose:** Complete field specification for Job Radar profile form and CV auto-fill implementation  
**Audience:** Frontend & CV Parser Development Team

---

## Table of Contents

1. [Overview](#overview)
2. [Section 1: Personal Information](#section-1-personal-information)
3. [Section 2: Education Details](#section-2-education-details)
4. [Section 3: Work Experience](#section-3-work-experience)
5. [Section 4: Eligibility Criteria](#section-4-eligibility-criteria)
6. [Section 5: Preferences & Constraints](#section-5-preferences--constraints)
7. [Section 6: Language & Skills](#section-6-language--skills)
8. [Section 7: Additional Qualifications](#section-7-additional-qualifications)
9. [Section 8: Government-Specific Fields](#section-8-government-specific-fields)
10. [Validation Rules & Constraints](#validation-rules--constraints)
11. [CV Auto-fill Mapping](#cv-auto-fill-mapping)
12. [Priority for Auto-fill](#priority-for-auto-fill)
13. [Error Handling](#error-handling-for-cv-auto-fill)
14. [Data Model](#data-model)
15. [API Response Format](#api-response-format)

---

## Overview

This document defines all fields required for the Job Radar user profile form. The form supports:
- **Manual entry** by users
- **CV auto-fill** by parsing uploaded CV documents (agniv's responsibility)
- **Multi-step form flow** with validation
- **Indian government job eligibility** criteria

### Key Principles

✅ **Inclusive:** Works for all candidate types (fresher to experienced, any education background)  
✅ **Flexible:** Repeatable sections for education and experience  
✅ **Smart:** Auto-calculated fields (age, duration, eligibility)  
✅ **Mandatory Only When Essential:** Everything else is optional  
✅ **Government-Ready:** Supports all Indian job categories and reservations

---

## SECTION 1: Personal Information

**Form Step:** Step 1  
**Repeatable:** No  
**Required Fields:** 5/7  

| # | Field Name | Data Type | Required | Validation Rules | CV Source | Frontend Type |
|---|---|---|---|---|---|---|
| 1.1 | Full Name | Text (Max 100) | ✅ | Non-empty, alphabets + spaces only, min 3 chars | CV Header | Text Input |
| 1.2 | Email | Email | ✅ | Valid email format (xyz@domain.com) | CV Header/Contact | Email Input |
| 1.3 | Phone Number | Numeric (10 digits) | ✅ | Exactly 10 digits, Indian number format | CV Header/Contact | Tel Input (with +91 prefix) |
| 1.4 | Date of Birth | Date (DD/MM/YYYY) | ✅ | Past date, age 18-70 years | CV Personal Info | Date Picker |
| 1.5 | Gender | Radio | ✅ | Single selection: Male / Female / Other / Prefer Not to Say | CV Personal Info | Radio Buttons |
| 1.6 | Current City/Location | Text + Autocomplete | ❌ | Optional, autocomplete from major Indian cities list | CV Address | Autocomplete Input |
| 1.7 | Willing to Relocate | Radio | ❌ | Yes / No (shows only if city is filled) | CV Personal Info | Radio Buttons |

**Validation Logic:**
```
- Email: /^[^\s@]+@[^\s@]+\.[^\s@]+$/
- Phone: /^[0-9]{10}$/
- DOB: new Date(dob) < new Date() AND age >= 18 AND age <= 70
- Name: /^[a-zA-Z\s]{3,100}$/
```

**Auto-fill Priority:** Tier 1 (Critical)  
**UI Notes:** 
- Phone: Show with +91 prefix, allow only digits
- DOB: Show age calculation below date picker
- City: Searchable dropdown with autocomplete

---

## SECTION 2: Education Details

**Form Step:** Step 2  
**Repeatable:** Yes (Min: 1, Max: 5)  
**Required Fields:** 3/7 per entry

| # | Field Name | Data Type | Required | Validation Rules | CV Source | Dropdown Options |
|---|---|---|---|---|---|---|
| 2.1 | Degree/Qualification | Dropdown | ✅ | Single selection | CV Education | 12th, Diploma, B.A, B.Sc, B.Tech, B.Com, B.Ed, BCA, B.Pharm, M.A, M.Sc, M.Tech, M.Com, M.Ed, MBA, MCA, M.Pharm, PhD, Post Doc, Other |
| 2.2 | Stream/Major/Subject | Dropdown + Search + "Other" | ✅ | Single selection OR custom text | CV Education | Computer Science, Information Technology, Mechanical Engineering, Civil Engineering, Electrical Engineering, Electronics Engineering, Chemical Engineering, Aerospace Engineering, Biotechnology, Physics, Chemistry, Biology, Botany, Zoology, Mathematics, Statistics, Economics, Commerce, Accountancy, English, Hindi, History, Geography, Sociology, Psychology, Environmental Science, Agriculture, Nursing, Pharmacy, Architecture, **Other (please specify)** |
| 2.3 | University/Institute Name | Text + Autocomplete | ✅ | Recognized institute (govt/private) | CV Education | Autocomplete from database of 5000+ Indian universities |
| 2.4 | University/Institute Category | Dropdown | ❌ | Optional, pre-fill based on institute name | CV Education | Central Government University, State Government University, Central University, State University, Private University, Autonomous Institute, NIT, IIT, AIIMS, IISER, IMSC, IISC, Deemed University, Other |
| 2.5 | Graduation Year | Year Picker | ✅ | Past year ≤ current year | CV Education | 1990 - Current Year |
| 2.6 | Marks/Percentage/CGPA | Decimal | ❌ | Optional, 0-100 OR 0-10 (user selects scale) | CV Education | Number Input with toggle for scale |
| 2.7 | Specialization | Text (Max 100) | ❌ | Optional, free text | CV Education | Text Input with common suggestions |

**Validation Logic:**
```
- Degree: not empty
- Stream: not empty OR user selected "Other" and provided text
- University: not empty, must exist in DB or validate later
- Year: past_year AND year < current_year
- CGPA: 0 <= cgpa <= 10 OR 0 <= percentage <= 100
- Multiple Educations: Lower degree year < Higher degree year
```

**Specialization Suggestions:**
- For B.Tech/M.Tech: AI, ML, Data Science, Cybersecurity, Web Development, Cloud Computing, IoT, Robotics, Big Data
- For B.Sc/M.Sc: Astrophysics, Quantum Physics, Bioinformatics, Environmental Science, Microbiology
- For B.Com/M.Com: Finance, Accounting, Taxation, Business Management, Economics
- For B.A/M.A: Literature, Philosophy, Linguistics, Political Science, Public Administration

**Auto-fill Priority:** Tier 1 (Critical)  
**UI Notes:**
- Allow adding/editing/removing education entries
- Show "Add More Education" button after first entry
- Auto-detect degree level and warn if order is wrong
- If user has PhD, show "Currently Pursuing" checkbox for recent PhDs

---

## SECTION 3: Work Experience

**Form Step:** Step 3  
**Repeatable:** Yes (Min: 0, Max: 10)  
**Required Fields:** 0 (Entire section optional)

| # | Field Name | Data Type | Required | Validation Rules | CV Source | Dropdown Options |
|---|---|---|---|---|---|---|
| 3.1 | Job Title/Designation | Text + Dropdown | ❌ | Free text OR select from common list | CV Experience | Software Engineer, Data Scientist, Analyst, Manager, Team Lead, Senior Manager, Director, Teacher, Professor, Researcher, Consultant, Developer, Designer, Architect, Executive, Specialist, Coordinator, Officer, Assistant, Intern, Other |
| 3.2 | Organization/Company Name | Text + Autocomplete | ❌ | Free text OR autocomplete from org database | CV Experience | Autocomplete from database of 10000+ companies |
| 3.3 | Sector | Dropdown | ❌ | Single selection | CV Experience | IT, Software, Healthcare, Banking & Finance, PSU, Government, Academia, Manufacturing, Consulting, Retail, E-commerce, Education, Telecommunications, Energy, Automotive, Pharmaceuticals, NGO, Startup, Other |
| 3.4 | Employment Type | Dropdown | ❌ | Single selection | CV Experience | Full-time, Part-time, Contractual, Deputation, Temporary, Internship, Freelance, Project-based, Other |
| 3.5 | Start Date | Date (MM/YYYY) | ❌ | Past date, before or equal to end date | CV Experience | Month-Year Picker |
| 3.6 | End Date | Date (MM/YYYY) or "Currently Working" | ❌ | Past date ≥ Start Date OR toggle "Still Working" | CV Experience | Month-Year Picker OR Checkbox "Current" |
| 3.7 | Duration in Years | Decimal (Auto-calculated) | ❌ | System calculates (End - Start) in years | System Generated | Display only (not editable) |
| 3.8 | Key Responsibilities | Text Area (Max 500) | ❌ | Optional, free text | CV Experience | Text Area |

**Validation Logic:**
```
- If start_date AND end_date: end_date >= start_date
- If "Currently Working": no end_date required
- Duration: (end_date - start_date) in decimal years
- Experience dates: should logically fall after highest education graduation date (warning only, not blocking)
- If duration > 50 years: warn user to verify
```

**Auto-fill Priority:** Tier 1 (Critical: Job Title, Company, Dates) | Tier 2 (Important: Sector, Type)  
**UI Notes:**
- Allow adding/editing/removing experience entries
- Show "Add More Experience" button after first entry
- Auto-detect sector from company name if possible
- Calculate and display total experience in years at top of section
- Show timeline visualization of all experiences

---

## SECTION 4: Eligibility Criteria

**Form Step:** Step 4  
**Repeatable:** No  
**Required Fields:** 1/5

| # | Field Name | Data Type | Required | Validation Rules | CV Source | Options |
|---|---|---|---|---|---|---|
| 4.1 | Category | Radio | ✅ | Single selection, mandatory for all government jobs | CV Personal Info OR Self-select | UR (Unreserved), OBC, SC, ST, EWS, General |
| 4.2 | Person with Disability (PwD) | Dropdown | ❌ | Select only if applicable | CV Personal Info OR Self-select | None (default), Blindness (B), Low Vision (LV), Deafness (D), Hard of Hearing (HH), Locomotor Disability (OL), One Arm (OA), One Leg (OB), Both Legs (BL), Both Arms (BA), Cerebral Palsy (CP), Leprosy Cured (LC), Dwarfism (Dw), Acid Attack Victims (AAV), Autism (A), Intellectual Disability (ID), Specific Learning Disability (SLD), Mental Illness (MI), Multiple Disabilities (MD), Hemophilia (Hm), Thalassemia (Th), Sickle Cell Disease (SCD), Muscular Dystrophy (MD) |
| 4.3 | Is Ex-Serviceman/Woman | Radio | ❌ | Yes / No, show service date range if Yes | CV Work History OR Self-select | Yes / No |
| 4.4 | Service Period (if Ex-Serviceman) | Date Range | ❌ | From-To dates, only shown if 4.3 = Yes | CV Work History | Date Picker Range |
| 4.5 | Is Widow/Widower | Radio | ❌ | Yes / No (sensitive field, handle carefully) | Self-select only | Yes / No |
| 4.6 | Is Government Servant | Radio | ❌ | Yes / No, show department if Yes | CV Work History OR Self-select | Yes / No |
| 4.7 | Government Department | Text | ❌ | Free text, only shown if 4.6 = Yes | CV Work History | Text Input (Autocomplete: Central/State ministries) |

**Validation Logic:**
```
- Category: mandatory, one selection only
- PwD: if selected, must choose valid option from list
- Ex-Serviceman: if Yes, service_end_date >= service_start_date
- Service dates: should not overlap with recorded work experience
- Government Servant: if Yes, department should be non-empty
```

**Auto-fill Priority:** Tier 4 (Manual Input) - Cannot reliably extract from CV  
**UI Notes:**
- Show clear explanations for each field (what qualifies as EWS, PwD categories, etc.)
- Link to official definitions (DoPT, NIC guidelines)
- PwD dropdown only shows if explicitly selected
- Warn if user selects multiple conflicting categories

---

## SECTION 5: Preferences & Constraints

**Form Step:** Step 4  
**Repeatable:** No  
**Required Fields:** 1/7

| # | Field Name | Data Type | Required | Validation Rules | Options |
|---|---|---|---|---|---|
| 5.1 | Match Mode | Radio | ✅ | Single selection, mandatory | Strict (match all criteria), Moderate (match 80% criteria), Lenient (match 60% criteria) |
| 5.2 | Preferred Job Categories | Multi-select Checkboxes | ❌ | Multiple selection allowed | Teaching, Research, Administrative, Technical, Management, Design, Finance, HR, Operations, Quality Assurance, Sales, Marketing, Consulting, Other |
| 5.3 | Preferred Sectors | Multi-select Checkboxes | ❌ | Multiple selection allowed | Government, PSU, Academia, Private Sector, NGO, Startup, Autonomous Body, Cooperative, Joint Venture, Other |
| 5.4 | Expected Salary Range (Min) | Numeric | ❌ | Optional, in Indian Rupees (₹) | Number Input (shows ₹ prefix) |
| 5.5 | Expected Salary Range (Max) | Numeric | ❌ | Optional, >= Min value, in Indian Rupees (₹) | Number Input (shows ₹ prefix) |
| 5.6 | Job Type Preference | Multi-select Checkboxes | ❌ | Multiple selection allowed | Regular/Permanent, Contractual, Deputation, Temporary, Project-based, Apprenticeship, Other |
| 5.7 | Willing for Deputation | Radio | ❌ | Yes / No | Yes / No |

**Validation Logic:**
```
- Match Mode: mandatory, one selection
- Job Categories: 0 or more selections (empty = no preference)
- Sectors: 0 or more selections (empty = no preference)
- Salary Min: >= 0
- Salary Max: >= Salary Min (if both filled)
- Job Type: 0 or more selections
```

**Auto-fill Priority:** Tier 4 (Manual Input - User Preference)  
**UI Notes:**
- Match Mode should have tooltips explaining differences
- Salary range: show slider for quick selection (₹0 - ₹100 LPA)
- Deputation: define what deputation means in government job context
- Job Type: allow "No preference" as default

---

## SECTION 6: Language & Skills

**Form Step:** Step 5  
**Repeatable:** Yes (Languages: Max 10, Skills: Max 20)  
**Required Fields:** 0

| # | Field Name | Data Type | Required | Validation Rules | CV Source |
|---|---|---|---|---|---|
| 6.1 | Languages Known | Multi-select Checkboxes | ❌ | Multiple selection allowed | CV Personal Info |
| 6.2 | Language Proficiency (per language) | Dropdown per language | ❌ | Select one proficiency per selected language | CV Personal Info |
| 6.3 | Professional Certifications | Text Area (Repeatable) | ❌ | Optional, one per line OR structured fields | CV Certifications |
| 6.4 | Professional Skills | Text Tags (Repeatable) | ❌ | Optional, free text tags with suggestions | CV Technical Skills |

**6.1 Languages Options:**
```
English, Hindi, 
Regional: Tamil, Telugu, Kannada, Malayalam, Marathi, Gujarati, 
Bengali, Punjabi, Odia, Assamese, Urdu, Sanskrit,
International: French, Spanish, German, Mandarin, Japanese, Arabic
```

**6.2 Language Proficiency Options:**
- Native
- Fluent (C2)
- Proficient (C1)
- Intermediate (B1-B2)
- Basic (A1-A2)

**6.3 Professional Certifications Format:**
```
Certification Name | Issuing Organization | Issue Date | Expiry Date (optional)
Example:
AWS Certified Solutions Architect | Amazon | 2024-01-15 | 2026-01-15
ISTQB Certified Tester | ISTQB | 2023-06-20 | (No Expiry)
```

**6.4 Professional Skills Suggestions:**
```
Programming: Python, Java, C++, C#, JavaScript, Go, Rust, PHP, Ruby, R, MATLAB
Web: HTML, CSS, React, Angular, Vue.js, Node.js, Django, Flask, ASP.NET
Database: SQL, MySQL, PostgreSQL, MongoDB, Redis, Cassandra, Oracle
Data: Excel, Tableau, Power BI, Matplotlib, Pandas, NumPy, Spark
Cloud: AWS, Azure, Google Cloud, Docker, Kubernetes
Other: Project Management, Machine Learning, Data Analysis, System Design
```

**Auto-fill Priority:** Tier 2 (Important: Languages) | Tier 3 (Nice-to-have: Certifications, Skills)  
**UI Notes:**
- Show language proficiency dropdown only after language is selected
- For certifications: provide structured input with separate fields
- For skills: provide autocomplete suggestions with ability to add custom

---

## SECTION 7: Additional Qualifications

**Form Step:** Step 5  
**Repeatable:** Yes  
**Required Fields:** 0

| # | Field Name | Data Type | Required | Validation Rules | CV Source |
|---|---|---|---|---|---|
| 7.1 | Research Publications | Text Area (Repeatable) | ❌ | Optional, free text | CV Publications |
| 7.2 | Awards & Scholarships | Text Area (Repeatable) | ❌ | Optional, free text | CV Awards |
| 7.3 | Professional Affiliations | Text Area (Repeatable) | ❌ | Optional, free text | CV Affiliations |
| 7.4 | Patents (if any) | Text Area (Repeatable) | ❌ | Optional, free text | CV Patents |
| 7.5 | Additional Information | Text Area | ❌ | Optional, 1000 char limit | CV Additional Info |

**Format Examples:**

**7.1 Research Publications:**
```
Title | Journal/Conference | Year | Link (optional)
Example:
"Machine Learning in Healthcare" | IEEE Access | 2023 | https://...
"Deep Learning Applications" | International Conference on AI | 2022 |
```

**7.2 Awards & Scholarships:**
```
Award Name | Issuing Organization | Year | Description (optional)
Example:
National Scholarship | Ministry of Education | 2020 | Full tuition coverage
Best Researcher Award | University | 2022 | For exceptional research work
```

**7.3 Professional Affiliations:**
```
Organization Name | Role/Position | Duration | Description (optional)
Example:
IEEE | Member | 2020-Present | Computer Science Chapter
Indian Medical Association | Life Member | 2018-Present |
```

**7.4 Patents:**
```
Title | Patent Number | Country | Year | Status
Example:
"IoT Device Patent" | IN2023001234 | India | 2023 | Granted
"Software Algorithm" | WO/2024/001234 | WIPO | 2024 | Pending
```

**Auto-fill Priority:** Tier 3 (Nice-to-have)  
**UI Notes:**
- Provide "Add More" button for repeatable sections
- Show character count for text areas with limits
- Provide structured templates or free text options

---

## SECTION 8: Government-Specific Fields

**Form Step:** Summary/Auto-calculated  
**Repeatable:** No  
**Required Fields:** 0 (All derived from other fields)

| # | Field Name | Data Type | Required | Validation Rules | Auto-calculation Logic |
|---|---|---|---|---|---|
| 8.1 | Age (Calculated from DOB) | Integer | ❌ | Auto-calculated, display only | Current Year - DOB Year |
| 8.2 | Age Relaxation Eligibility | Dropdown (Display) | ❌ | Auto-suggested based on category & status | Based on government rules |
| 8.3 | Date of Birth (for Eligibility) | Date | ✅ | Used in eligibility checks | From Section 1 |
| 8.4 | Total Experience (Years) | Decimal | ❌ | Auto-calculated from Section 3 | Sum of all job durations |
| 8.5 | Highest Qualification | Text (Display) | ❌ | Auto-derived from Section 2 | Highest degree from education list |
| 8.6 | Eligibility for Deputation | Boolean (Display) | ❌ | Auto-suggested | Based on experience & government service status |

**Age Relaxation Rules:**
```
UR: 0 years (no relaxation)
OBC: 3 years relaxation
SC/ST: 5 years relaxation
Ex-Servicemen: 3 years relaxation (or as per rules)
PWD: 10 years relaxation (or as per rules)
Government Servants on Deputation: Per government rules
```

**Display Logic:**
- Show all auto-calculated fields in a summary section before final submission
- Highlight if user is eligible for age relaxation
- Warn if user appears ineligible for selected opportunities

**UI Notes:**
- Display as read-only fields
- Provide explanations for each auto-calculated value
- Link to official government guidelines for relaxations

---

## Validation Rules & Constraints

### Global Validation

```javascript
// Email Validation
const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

// Phone Validation (10 digits)
const phoneRegex = /^[0-9]{10}$/;

// Name Validation (3-100 chars, alphabets + spaces)
const nameRegex = /^[a-zA-Z\s]{3,100}$/;

// Age Validation
const dob = new Date(dobInput);
const age = new Date().getFullYear() - dob.getFullYear();
if (age < 18 || age > 70) {
  throw new Error("Age must be between 18 and 70 years");
}

// Date Validation (Past dates only)
if (new Date(dateInput) > new Date()) {
  throw new Error("Date must be in the past");
}

// CGPA/Marks Validation
if (scale === "10") {
  if (value < 0 || value > 10) throw new Error("CGPA must be 0-10");
} else if (scale === "100") {
  if (value < 0 || value > 100) throw new Error("Marks must be 0-100");
}
```

### Education Validation

```javascript
// Multiple educations must be in chronological order
educations.forEach((edu, index) => {
  if (index > 0) {
    const prevYear = educations[index - 1].graduation_year;
    if (edu.graduation_year <= prevYear) {
      console.warn("Education years are not in chronological order");
    }
  }
});

// Degree hierarchy check
const degreeHierarchy = {
  "12th": 1, "Diploma": 2, "B.Sc": 3, "B.Tech": 3, "B.A": 3, 
  "M.Sc": 4, "M.Tech": 4, "M.A": 4, "MBA": 4,
  "PhD": 5, "Post Doc": 6
};
// Verify order
```

### Experience Validation

```javascript
// Date range validation
if (experience.start_date && experience.end_date) {
  if (experience.end_date < experience.start_date) {
    throw new Error("End date must be after start date");
  }
}

// Duration calculation
const months = (endDate - startDate) / (1000 * 60 * 60 * 24 * 30.44);
const years = months / 12;

// Experience timeline should follow education
const latestEducationYear = Math.max(...educations.map(e => e.graduation_year));
const earliestExperienceYear = Math.min(...experiences.map(e => e.start_date.getFullYear()));

if (earliestExperienceYear < latestEducationYear) {
  console.warn("Work experience starts before latest education completion");
}

// Warn if experience > 50 years
if (totalExperience > 50) {
  console.warn("Total experience exceeds 50 years - please verify");
}
```

### Salary Validation

```javascript
// Max must be >= Min
if (salaryMin && salaryMax) {
  if (salaryMax < salaryMin) {
    throw new Error("Maximum salary must be >= minimum salary");
  }
}

// Both must be non-negative
if (salaryMin < 0 || salaryMax < 0) {
  throw new Error("Salary cannot be negative");
}
```

### Eligibility Validation

```javascript
// Category is mandatory
if (!category) {
  throw new Error("Category selection is mandatory");
}

// PwD: if selected, type must be chosen
if (isPwD && !pwdType) {
  throw new Error("Please specify the type of disability");
}

// Age relaxation eligibility
function getAgeRelaxation(category, isExServiceman, isPwD) {
  if (isPwD) return 10;
  if (isExServiceman) return 3;
  if (category === "SC" || category === "ST") return 5;
  if (category === "OBC") return 3;
  return 0;
}
```

---

## CV Auto-fill Mapping

### What Agniv's CV Parser Should Extract

| CV Document Section | Extract Data | Maps To Profile Field | Confidence Level |
|---|---|---|---|
| **Header/Contact** | Name, Email, Phone, Address | 1.1, 1.2, 1.3, 1.6 | High |
| **Personal Info/Summary** | DOB, Gender, Nationality | 1.4, 1.5 | Medium |
| **Professional Summary** | Key skills, designations | 6.4, Job Title patterns | Low |
| **Education/Qualification** | Degree, Stream, University, Year, CGPA | 2.1-2.7 | High |
| **Work Experience** | Job Title, Company, Sector, Duration, Dates | 3.1-3.8 | High |
| **Skills Section** | Programming, tools, frameworks | 6.4 | High |
| **Languages** | Languages mentioned | 6.1-6.2 | Medium |
| **Certifications** | Certificate names, issuing org, dates | 6.3 | High |
| **Awards & Recognition** | Award names, year, organization | 7.2 | Medium |
| **Publications** | Paper titles, journals, years | 7.1 | Medium |
| **Professional Affiliations** | Organization names, roles | 7.3 | Low |
| **Patents** | Patent titles, numbers, dates | 7.4 | Low |
| **Declarations** | Category, PwD status, Ex-serviceman | 4.1-4.7 | Low (Ask user to verify) |

### Auto-fill Processing Rules

```
1. EXTRACT: Parse CV and extract all relevant data
2. VALIDATE: Check if extracted data matches expected format
3. MATCH: Match extracted data to predefined lists (universities, companies, degrees, etc.)
4. FILL: Pre-populate form fields
5. HIGHLIGHT: Mark fields that need user verification
6. PROVIDE_SUGGESTIONS: Offer dropdown options if extraction was ambiguous
```

### Confidence Scoring for Extraction

```
HIGH (>80%): Full-time job title, University name, Degree, Email, Phone
MEDIUM (50-80%): Sector from company name, Years of experience, CGPA
LOW (<50%): Category, PwD status, Age relaxation eligibility, Government service status

Action:
- HIGH: Auto-fill with confirmation
- MEDIUM: Auto-fill with checkbox for user to verify
- LOW: Show suggestions but require user to select/confirm
```

---

## Priority for Auto-fill

### Tier 1: Critical (Auto-fill with Confirmation)
These fields must be pre-filled and user should verify:
- **1.1** Full Name
- **1.2** Email
- **1.3** Phone Number
- **1.4** Date of Birth
- **2.1** Degree (from each education entry)
- **2.2** Stream/Major (from each education entry)
- **2.3** University (from each education entry)
- **2.5** Graduation Year (from each education entry)
- **3.1** Job Title (from each experience entry)
- **3.2** Company Name (from each experience entry)
- **3.5-3.6** Experience dates (from each entry)

**UI Action:** Show checkbox "✓ Information extracted from CV. Please verify."

### Tier 2: Important (Auto-fill with Verification Flag)
These fields should be pre-filled but flagged for verification:
- **1.5** Gender
- **2.6** Marks/CGPA
- **2.7** Specialization
- **3.3** Sector
- **3.4** Employment Type
- **3.7** Duration (auto-calculated)
- **6.1-6.2** Languages Known & Proficiency
- **6.3** Professional Certifications

**UI Action:** Show warning icon "⚠️ Verify this field"

### Tier 3: Nice-to-have (Auto-fill if High Confidence)
These fields can be pre-filled if extraction confidence is high:
- **1.6** Current City
- **2.4** Institute Category
- **6.4** Skills
- **7.1** Publications
- **7.2** Awards
- **7.3** Affiliations
- **7.4** Patents

**UI Action:** Show "Information extracted - [Edit]" link

### Tier 4: Manual Input Only (Do Not Auto-fill)
These fields MUST be manually filled by user (cannot reliably extract):
- **1.7** Willing to Relocate
- **4.1** Category (ask user to self-identify)
- **4.2** PwD Status (sensitive - ask directly)
- **4.3** Ex-Serviceman Status
- **4.5** Widow/Widower Status
- **4.6** Government Servant Status
- **5.1** Match Mode Preference
- **5.2-5.7** All Preferences
- **8.6** Eligibility for Deputation

**UI Action:** Radio buttons or dropdown - require selection before submit

---

## Error Handling for CV Auto-fill

| Scenario | Handling Strategy | User Message |
|---|---|---|
| **Field extracted but empty** | Show field as empty, focus for user input | "Please enter your {field_name}" |
| **Date format unclear** | Ask user to confirm in DD/MM/YYYY format | "We found a date, but please confirm: {extracted_date}" |
| **Multiple education entries found** | Create separate education rows, allow editing | "We found {count} education entries. Review and edit if needed." |
| **Multiple experience entries found** | Create separate experience rows, allow editing | "We found {count} work experience entries. Review and edit if needed." |
| **Category not found in CV** | Show dropdown, make mandatory | "We couldn't extract your category. Please select:" |
| **Partial extraction** | Pre-fill available, highlight missing mandatory | "Some fields are missing: {fields}. Please fill these." |
| **Data format mismatch** | Show extracted value with suggestion | "We found '{extracted}'. Did you mean this? Or enter correct value." |
| **Duplicate entries detected** | Ask user to confirm/merge/delete | "We found duplicate entries. Keep or remove?" |
| **Phone/Email invalid format** | Suggest correction | "Phone number format invalid. Expected: 10 digits" |
| **Future date detected** | Warn and ask for correction | "{Field} appears to be a future date. Please verify." |
| **Unusually long experience** | Warn if >50 years | "Total experience is {years} years. Is this correct?" |
| **Education-Experience overlap** | Warn about timeline issues | "Experience starts before education ends. Please verify." |

---

## Data Model

### TypeScript/JavaScript Interface

```typescript
interface UserProfile {
  // Section 1: Personal Information
  personalInfo: {
    fullName: string;              // Required
    email: string;                 // Required, email format
    phoneNumber: string;           // Required, 10 digits
    dateOfBirth: Date;             // Required, age 18-70
    gender: 'Male' | 'Female' | 'Other' | 'PreferNotToSay';  // Required
    currentCity?: string;          // Optional
    willingToRelocate?: boolean;   // Optional
  };

  // Section 2: Education (Array)
  education: Array<{
    id: string;                    // Unique identifier
    degree: string;                // Required: 12th, B.Sc, B.Tech, etc.
    stream: string;                // Required: CS, Mechanical, etc.
    university: string;            // Required
    universityCategory?: string;   // Optional
    graduationYear: number;        // Required, past year
    marksOrCgpa?: {
      value: number;
      scale: '10' | '100';
    };
    specialization?: string;       // Optional
    createdAt: Date;
  }>;

  // Section 3: Work Experience (Array)
  experience: Array<{
    id: string;                    // Unique identifier
    jobTitle: string;              // Optional
    organization: string;          // Optional
    sector?: string;               // Optional
    employmentType?: string;       // Optional
    startDate?: Date;              // Optional, Month-Year
    endDate?: Date;                // Optional, Month-Year or "Currently Working"
    isCurrentJob?: boolean;        // Optional
    durationInYears?: number;      // Auto-calculated
    responsibilities?: string;     // Optional, text
    createdAt: Date;
  }>;

  // Section 4: Eligibility Criteria
  eligibility: {
    category: 'UR' | 'OBC' | 'SC' | 'ST' | 'EWS' | 'General';  // Required
    pwdStatus?: {
      isPwd: boolean;
      pwdType?: string;
    };
    isExServiceman?: boolean;
    serviceStartDate?: Date;
    serviceEndDate?: Date;
    isWidow?: boolean;
    isGovernmentServant?: boolean;
    governmentDepartment?: string;
  };

  // Section 5: Preferences
  preferences: {
    matchMode: 'Strict' | 'Moderate' | 'Lenient';  // Required
    jobCategories?: string[];      // Multi-select
    sectors?: string[];            // Multi-select
    salaryRange?: {
      min?: number;                // In Rupees
      max?: number;                // In Rupees
    };
    jobTypes?: string[];           // Multi-select
    willingForDeputation?: boolean;
  };

  // Section 6: Languages & Skills
  languagesAndSkills: {
    languages?: Array<{
      language: string;
      proficiency: 'Native' | 'Fluent' | 'Proficient' | 'Intermediate' | 'Basic';
    }>;
    certifications?: string[];     // Array of certification strings
    skills?: string[];             // Tags/array of skills
  };

  // Section 7: Additional Qualifications
  additionalQualifications: {
    publications?: string[];
    awards?: string[];
    affiliations?: string[];
    patents?: string[];
    additionalInfo?: string;       // Max 1000 chars
  };

  // Section 8: Computed Fields
  computed: {
    age: number;                   // Calculated from DOB
    totalExperience: number;       // Calculated from all jobs
    highestQualification: string;  // Derived from education array
    ageRelaxationYears: number;    // Calculated from category + status
    createdAt: Date;
    updatedAt: Date;
  };
}
```

---

## API Response Format

### Create/Update Profile Response

```json
{
  "success": true,
  "message": "Profile created/updated successfully",
  "data": {
    "profileId": "uuid-string",
    "userId": "uuid-string",
    "profileCompleteness": {
      "percentage": 85,
      "mandatory_fields": {
        "completed": 12,
        "total": 15
      },
      "missing_fields": [
        "preferences.matchMode",
        "eligibility.category"
      ]
    },
    "eligibility_status": {
      "is_eligible": true,
      "age_relaxation_applicable": "SC/ST",
      "calculated_age_relaxation_years": 5,
      "warnings": []
    },
    "cv_extraction_status": {
      "extraction_completed": true,
      "confidence_scores": {
        "personal_info": 0.95,
        "education": 0.88,
        "experience": 0.92
      },
      "fields_requiring_verification": [
        "education.0.marksOrCgpa",
        "experience.0.sector"
      ]
    },
    "createdAt": "2026-12-08T10:30:00Z",
    "updatedAt": "2026-12-08T10:30:00Z"
  }
}
```

### CV Auto-fill Response

```json
{
  "success": true,
  "message": "CV parsed and auto-filled successfully",
  "data": {
    "extracted_fields": {
      "tier_1_high_confidence": {
        "fullName": "John Doe",
        "email": "john@example.com",
        "phoneNumber": "9876543210",
        "dateOfBirth": "1990-05-15",
        "education": [
          {
            "degree": "B.Tech",
            "stream": "Computer Science",
            "university": "Indian Institute of Technology Delhi",
            "graduationYear": 2012,
            "marksOrCgpa": {
              "value": 7.8,
              "scale": "10"
            }
          }
        ],
        "experience": [
          {
            "jobTitle": "Senior Software Engineer",
            "organization": "Tech Company XYZ",
            "startDate": "2015-06",
            "endDate": "2024-12",
            "durationInYears": 9.5
          }
        ]
      },
      "tier_2_medium_confidence": {
        "gender": "Male",
        "sector": "IT",
        "languages": ["English", "Hindi"]
      },
      "tier_3_low_confidence": {
        "skills": ["Python", "Java", "AWS"]
      },
      "tier_4_requires_manual_input": {
        "category": null,
        "pwdStatus": null,
        "matchMode": null,
        "preferences": null
      }
    },
    "extraction_metadata": {
      "total_confidence_score": 0.89,
      "extraction_time_ms": 2341,
      "cv_format_detected": "PDF",
      "pages_processed": 2,
      "warnings": [
        "GPA format unclear - please verify value",
        "Sector not explicitly mentioned - inferred from company"
      ]
    },
    "next_steps": [
      "Review extracted information",
      "Verify tier_2 fields (marked with ⚠️)",
      "Fill in tier_4 fields manually (category, preferences, etc.)",
      "Complete missing mandatory fields"
    ]
  }
}
```

---

## Implementation Checklist for Agniv (CV Auto-fill)

### Phase 1: CV Parser Development
- [ ] Set up CV parsing library (pdf-parse, pdfjs, tesseract for image PDFs)
- [ ] Extract text from PDF documents
- [ ] Implement OCR for image-only PDFs
- [ ] Build regex patterns for each field extraction

### Phase 2: Field Extraction
- [ ] Name extraction (from header)
- [ ] Email extraction (regex pattern)
- [ ] Phone extraction (10-digit pattern)
- [ ] DOB extraction (various date formats)
- [ ] Education extraction (degrees, universities, years)
- [ ] Experience extraction (job titles, companies, dates)
- [ ] Skills extraction (from skills section)
- [ ] Languages extraction
- [ ] Certifications extraction

### Phase 3: Data Validation & Matching
- [ ] Validate extracted formats (date, email, phone)
- [ ] Match universities against database (fuzzy matching)
- [ ] Match companies against database (fuzzy matching)
- [ ] Classify sectors from company names
- [ ] Extract experience duration calculation

### Phase 4: Confidence Scoring
- [ ] Implement confidence scoring algorithm
- [ ] Tier-based classification (High/Medium/Low)
- [ ] Identify fields requiring user verification
- [ ] Flag suspicious or conflicting data

### Phase 5: Error Handling
- [ ] Handle empty/missing fields gracefully
- [ ] Provide user-friendly error messages
- [ ] Suggest corrections for format mismatches
- [ ] Warn about potential timeline issues

### Phase 6: Testing & Validation
- [ ] Test with 100+ sample CVs
- [ ] Verify extraction accuracy >85% for Tier 1 fields
- [ ] User testing with actual candidates
- [ ] Iterate based on feedback

---

## Notes for Development Team

### Important Reminders
1. **Mandatory Fields:** Only 5-7 fields are truly mandatory; rest are optional to maximize accessibility
2. **Repeatable Sections:** Education and Experience can have multiple entries
3. **Auto-calculated Fields:** Age, Duration, Total Experience should update automatically
4. **Government Rules:** Follow official DoPT guidelines for age relaxation, category definitions
5. **Sensitive Fields:** Category, PwD status, Widow status should be handled with care
6. **Validation:** Always validate date ranges, education chronology, and salary logic

### UI/UX Best Practices
- Use step-by-step form wizard (Section 1→2→3→4→5)
- Show progress bar (5 steps)
- Allow saving drafts at each step
- Provide "Edit" buttons for completed sections
- Show helper text and tooltips for confusing fields
- Use date pickers instead of text input for dates
- Provide autocomplete for universities, companies, cities
- Show confirmation message after CV upload before proceeding

### Data Security
- Do not store raw CV files
- Hash sensitive personal data
- Follow GDPR/data privacy guidelines
- Secure transmission of data (HTTPS only)
- Clear temporary files after extraction

---

**Document Version:** 1.0  
**Last Updated:** December 8, 2026  
**Status:** Ready for Development  
**Next Review:** When implementation begins
