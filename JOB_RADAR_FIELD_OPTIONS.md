# Job Radar: Dropdown Options for the Manual Profile Form

**Companion to:** `JOB_RADAR_PROFILE_FIELDS_SPECIFICATION.md`
**Purpose:** The complete option list for every pop-up menu in the manual-fill profile form. The CV auto-fill should map extracted values onto these same options.
**Version:** 1.0, 8 December 2026

---

## How to use this document

### Rules that apply to every pop-up menu

1. **Searchable.** Every menu with more than about 10 options has a search box at the top. Matching ignores case, dots and spaces, so typing `btech`, `B.Tech` or `b tech` all find "B.Tech (Bachelor of Technology)".
2. **"Other (please specify)" comes last.** Choosing it opens a text box. Save the typed value as `{ value: "other", otherText: "<typed text>" }` so the backend can still tell it was a free-text entry.
3. **Grouped lists.** Long lists are shown in groups (the `###` headings below are group names). Search covers every group.
4. **Aliases.** Where an option shows "aliases", those words should also match it in search. For example, "Matriculation" finds "10th".
5. **Backend mapping.** For the education fields, the `→` value is the key the eligibility engine already understands (`backend/app/eligibility/taxonomy.py`, `DEGREE_RANK`). Store both the label the user chose and this key.

### Changes from the field specification

While researching the options I found problems in `JOB_RADAR_PROFILE_FIELDS_SPECIFICATION.md`. This document uses the corrected versions:

| Field | Problem in the spec | Correction used here |
|---|---|---|
| Category (4.1) | Listed both "UR" and "General", which are the same thing | One option: "General / Unreserved (UR)". Added "OBC (Creamy Layer)", which counts as UR |
| PwD (4.2) | Wrong list: duplicate "MD", "A" for autism, some conditions missing | The 21 disabilities from the RPwD Act 2016, grouped into reservation clauses (a) to (e) |
| Match mode (5.1) | "Strict / Moderate / Lenient" | The backend's real values: `cv_only`, `manual_only`, `hybrid` |
| Age relaxation (Section 8) | PwBD shown as a flat 10 years; ex-servicemen as a flat 3 years | PwBD is 10 / 13 / 15 years (General / OBC / SC-ST). Ex-servicemen deduct their military service and then get 3 more years |
| Widow (4.5) | Yes/No for widows only | Replaced by Marital Status, because the relaxation also covers divorced and judicially separated women who have not remarried |

### Fields added

These fields were missing from the spec. Real advertisements ask for them, and some are already in the backend profile (`ProfileWhoIAm` / `ProfileWhatIWant` in `backend/app/schemas.py`):

| New field | Why it's needed | Section |
|---|---|---|
| Qualifying exams (NET, GATE, CTET and others) | Already in the backend profile (`exams`). Many academic and PSU posts require them | 9 |
| Board (for 10th and 12th) | Ads say "from a recognised Board" | 2 |
| Result status (Completed / Final year / Awaited) | Final-year students can apply to many posts | 2 |
| Mode of study (Regular / Distance) | Ads such as NTPC and NHTET require full-time, non-ODL degrees | 2 |
| Domicile state | Needed for state-government jobs and for state OBC certificates such as "OBC (Delhi)" | 4 |
| Nationality | Every central ad has a citizenship condition | 4 |
| Preferred states | Already in the backend profile (`preferred_states`) | 5 |
| Minimum pay level (7th CPC Level 1 to 18) | Already in the backend profile (`min_pay_level`); ads quote pay levels | 5 |
| Government-service details (pay level, group, nature of appointment) | Deputation ads ask for these in their bio-data forms | 3 |
| Typing and stenography speed | Clerk, LDC and stenographer ads set minimum speeds | 6 |
| Computer certificates (CCC, O Level) | Common requirement for clerical posts | 6 |
| NCC certificate and sports level | Used for bonus marks and sports-quota relaxation | 7 |

---

## SECTION 1: Personal Information

### 1.5 Gender

- Male
- Female
- Transgender
- Prefer not to say

The government term "Transgender" is used because ads and fee waivers refer to it. No "Other" option is needed here.

### 1.6 Current Location: State / Union Territory (first menu)

**States (28)**
Andhra Pradesh, Arunachal Pradesh, Assam, Bihar, Chhattisgarh, Goa, Gujarat, Haryana, Himachal Pradesh, Jharkhand, Karnataka, Kerala, Madhya Pradesh, Maharashtra, Manipur, Meghalaya, Mizoram, Nagaland, Odisha, Punjab, Rajasthan, Sikkim, Tamil Nadu, Telangana, Tripura, Uttar Pradesh, Uttarakhand, West Bengal

**Union Territories (8)**
Andaman and Nicobar Islands, Chandigarh, Dadra and Nagar Haveli and Daman and Diu, Delhi (NCT), Jammu and Kashmir, Ladakh, Lakshadweep, Puducherry

**Outside India** (opens a country text box)

### 1.6 Current Location: City (second menu, filtered by the state chosen)

The list below covers the main cities in each state. Every state's list ends with "Other (please specify)" for towns and villages. If you need every town, use the Census of India town directory.

| State / UT | Cities |
|---|---|
| Andhra Pradesh | Visakhapatnam, Vijayawada, Guntur, Nellore, Kurnool, Tirupati, Rajahmundry, Kakinada, Kadapa, Anantapur, Amaravati, Eluru, Ongole, Srikakulam, Vizianagaram |
| Arunachal Pradesh | Itanagar, Naharlagun, Pasighat, Tawang, Ziro, Bomdila |
| Assam | Guwahati, Silchar, Dibrugarh, Jorhat, Nagaon, Tezpur, Tinsukia, Bongaigaon, Dhubri, Diphu |
| Bihar | Patna, Gaya, Bhagalpur, Muzaffarpur, Darbhanga, Purnia, Arrah, Begusarai, Katihar, Munger, Chhapra, Hajipur, Sasaram, Bodh Gaya |
| Chhattisgarh | Raipur, Bhilai, Bilaspur, Korba, Durg, Rajnandgaon, Jagdalpur, Raigarh, Ambikapur |
| Goa | Panaji, Margao, Vasco da Gama, Mapusa, Ponda |
| Gujarat | Ahmedabad, Surat, Vadodara, Rajkot, Gandhinagar, Bhavnagar, Jamnagar, Junagadh, Anand, Bharuch, Navsari, Morbi, Mehsana, Vapi, Bhuj |
| Haryana | Gurugram, Faridabad, Panipat, Ambala, Hisar, Rohtak, Karnal, Sonipat, Panchkula, Yamunanagar, Kurukshetra, Sirsa, Bhiwani, Rewari |
| Himachal Pradesh | Shimla, Mandi, Solan, Dharamshala, Kullu, Manali, Hamirpur, Una, Bilaspur, Palampur, Chamba |
| Jharkhand | Ranchi, Jamshedpur, Dhanbad, Bokaro Steel City, Hazaribagh, Deoghar, Giridih, Ramgarh, Dumka |
| Karnataka | Bengaluru, Mysuru, Mangaluru, Hubballi, Dharwad, Belagavi, Kalaburagi, Ballari, Shivamogga, Tumakuru, Davanagere, Udupi, Vijayapura, Hassan, Manipal |
| Kerala | Thiruvananthapuram, Kochi, Kozhikode, Thrissur, Kollam, Kannur, Alappuzha, Palakkad, Kottayam, Malappuram, Kasaragod, Pathanamthitta |
| Madhya Pradesh | Bhopal, Indore, Jabalpur, Gwalior, Ujjain, Sagar, Rewa, Satna, Ratlam, Dewas, Katni, Chhindwara, Khandwa, Burhanpur, Mandsaur |
| Maharashtra | Mumbai, Pune, Nagpur, Nashik, Thane, Aurangabad (Chhatrapati Sambhajinagar), Solapur, Kolhapur, Navi Mumbai, Amravati, Nanded, Sangli, Jalgaon, Akola, Latur, Ahmednagar (Ahilyanagar), Satara, Ratnagiri |
| Manipur | Imphal, Thoubal, Bishnupur, Churachandpur, Ukhrul |
| Meghalaya | Shillong, Tura, Jowai, Nongpoh |
| Mizoram | Aizawl, Lunglei, Champhai, Kolasib |
| Nagaland | Kohima, Dimapur, Mokokchung, Tuensang, Wokha, Chumukedima |
| Odisha | Bhubaneswar, Cuttack, Rourkela, Berhampur, Sambalpur, Puri, Balasore, Bhadrak, Baripada, Jharsuguda, Angul |
| Punjab | Ludhiana, Amritsar, Jalandhar, Patiala, Bathinda, Mohali (SAS Nagar), Pathankot, Hoshiarpur, Moga, Firozpur, Kapurthala, Sangrur |
| Rajasthan | Jaipur, Jodhpur, Udaipur, Kota, Ajmer, Bikaner, Alwar, Bhilwara, Sikar, Bharatpur, Sri Ganganagar, Pali, Tonk, Chittorgarh, Jhunjhunu |
| Sikkim | Gangtok, Namchi, Gyalshing, Mangan |
| Tamil Nadu | Chennai, Coimbatore, Madurai, Tiruchirappalli, Salem, Tirunelveli, Tiruppur, Vellore, Erode, Thoothukudi, Thanjavur, Dindigul, Kanchipuram, Hosur, Nagercoil, Karur |
| Telangana | Hyderabad, Warangal, Nizamabad, Karimnagar, Khammam, Secunderabad, Mahbubnagar, Nalgonda, Adilabad, Siddipet |
| Tripura | Agartala, Udaipur, Dharmanagar, Kailashahar |
| Uttar Pradesh | Lucknow, Kanpur, Ghaziabad, Agra, Varanasi, Meerut, Prayagraj, Noida, Greater Noida, Bareilly, Aligarh, Moradabad, Gorakhpur, Saharanpur, Jhansi, Mathura, Ayodhya, Firozabad, Muzaffarnagar, Rampur, Shahjahanpur |
| Uttarakhand | Dehradun, Haridwar, Roorkee, Haldwani, Rudrapur, Rishikesh, Nainital, Kashipur, Almora, Pithoragarh |
| West Bengal | Kolkata, Howrah, Durgapur, Asansol, Siliguri, Kharagpur, Bardhaman, Malda, Haldia, Krishnanagar, Barasat, Darjeeling, Jalpaiguri, Bolpur |
| Andaman and Nicobar Islands | Sri Vijaya Puram (Port Blair), Car Nicobar, Diglipur |
| Chandigarh | Chandigarh |
| Dadra and Nagar Haveli and Daman and Diu | Silvassa, Daman, Diu |
| Delhi (NCT) | New Delhi, Delhi (North / South / East / West / Central), Dwarka, Rohini |
| Jammu and Kashmir | Srinagar, Jammu, Anantnag, Baramulla, Udhampur, Kathua, Sopore |
| Ladakh | Leh, Kargil |
| Lakshadweep | Kavaratti, Agatti, Minicoy |
| Puducherry | Puducherry, Karaikal, Mahe, Yanam |

### 1.7 Willing to Relocate

- Yes, anywhere in India
- Yes, only within my state
- Yes, only to the states I choose (opens the Preferred States menu)
- No

---

## SECTION 2: Education

### 2.0 Qualification Level (first menu; it filters the Degree menu)

| Option | → Backend key |
|---|---|
| 10th / Matriculation / SSC | `10th` |
| 12th / Intermediate / HSC / 10+2 | `12th` |
| ITI (Industrial Training Institute) | `ITI` |
| Diploma / Polytechnic | `Diploma` |
| Bachelor's Degree (Graduation) | `Bachelor's` |
| Postgraduate Diploma (PG Diploma) | `Bachelor's` (counts as graduation-level unless the ad says otherwise) |
| Master's Degree (Post-Graduation) | `Master's` |
| M.Phil | `Master's` |
| Ph.D / Doctorate | `Ph.D.` |
| Post-Doctoral Fellowship | `Ph.D.` |
| Professional Qualification (CA / CS / CMA and similar) | see 2.1 |

### 2.1 Degree / Qualification Name (filtered by level)

Options show the short form, with the full name in brackets. The `→` shows the backend key; where none is given, the key is the level's key from 2.0.

#### 10th
- Secondary School Certificate (10th) → `10th` (aliases: Matric, Matriculation, SSC, SSLC, HSLC)
- 8th Pass (for posts that only need 8th)

#### 12th
- Higher Secondary (12th) → `12th` (aliases: Intermediate, HSC, PUC, 10+2, Senior Secondary)
- Stream for 12th: see 2.2, "12th streams"

#### ITI
- ITI Certificate, NCVT (National Trade Certificate) → `ITI`
- ITI Certificate, SCVT (State Trade Certificate) → `ITI`
- National Apprenticeship Certificate (NAC) → `ITI`
- Trade: see 2.2, "ITI trades"

#### Diploma
- Diploma in Engineering / Polytechnic Diploma → `Diploma`
- Diploma in Pharmacy (D.Pharm) → `Diploma`
- Diploma in Elementary Education (D.El.Ed) / JBT / D.Ed → `Diploma`
- General Nursing and Midwifery (GNM) → `Diploma`
- Auxiliary Nurse Midwife (ANM) → `Diploma`
- Diploma in Medical Laboratory Technology (DMLT) → `Diploma`
- Diploma in Computer Applications (DCA) → `Diploma`
- Advanced Diploma in Computer Applications (ADCA) → `Diploma`
- Diploma in Hotel Management → `Diploma`
- Diploma in Architecture → `Diploma`
- Diploma in Fashion / Interior Design → `Diploma`
- Diploma in Agriculture → `Diploma`
- Diploma in Library Science → `Diploma`
- Diploma in Physiotherapy / Radiology / X-Ray / OT Technician → `Diploma`
- Other Diploma (please specify)

#### Bachelor's: General
- B.A (Bachelor of Arts) → `B.A.`
- B.A (Honours) → `B.A.`
- B.Sc (Bachelor of Science) → `B.Sc.`
- B.Sc (Honours) → `B.Sc.`
- B.S / BS (4-year Bachelor of Science) → `B.Sc.`
- B.Com (Bachelor of Commerce) → `B.Com.`
- B.Com (Honours) → `B.Com.`
- BBA (Bachelor of Business Administration) → `BBA`
- BBM (Bachelor of Business Management) → `BBA`
- BMS (Bachelor of Management Studies) → `BBA`
- BCA (Bachelor of Computer Applications) → `BCA`
- B.Voc (Bachelor of Vocation) → `Bachelor's`
- BSW (Bachelor of Social Work) → `Bachelor's`
- B.Lib.I.Sc (Bachelor of Library and Information Science) → `Bachelor's`
- BJMC (Bachelor of Journalism and Mass Communication) → `Bachelor's`
- BFA (Bachelor of Fine Arts) → `Bachelor's`
- BPA (Bachelor of Performing Arts) → `Bachelor's`
- B.Des (Bachelor of Design) → `Bachelor's`
- BHM / BHMCT (Bachelor of Hotel Management and Catering Technology) → `Bachelor's`
- B.Sc Hospitality and Hotel Administration → `B.Sc.`
- BTTM (Bachelor of Tourism and Travel Management) → `Bachelor's`
- B.P.Ed (Bachelor of Physical Education) → `Bachelor's`
- B.Ed (Bachelor of Education) → `Bachelor's`
- B.A B.Ed / B.Sc B.Ed (Integrated) → `Bachelor's`
- B.El.Ed (Bachelor of Elementary Education) → `Bachelor's`

#### Bachelor's: Engineering and Technology
- B.Tech (Bachelor of Technology) → `B.E./B.Tech.`
- B.E (Bachelor of Engineering) → `B.E./B.Tech.`
- B.Arch (Bachelor of Architecture) → `Bachelor's`
- B.Plan (Bachelor of Planning) → `Bachelor's`
- AMIE (Associate Member of the Institution of Engineers), Section A and B → `B.E./B.Tech.` (accepted as equivalent by many ads)
- Graduate IETE (AMIETE) → `B.E./B.Tech.`
- B.Sc (Engineering) → `B.E./B.Tech.`
- B.Tech (Lateral Entry) → `B.E./B.Tech.`

#### Bachelor's: Medical and Health
- MBBS (Bachelor of Medicine and Bachelor of Surgery) → `Bachelor's`
- BDS (Bachelor of Dental Surgery) → `Bachelor's`
- BAMS (Bachelor of Ayurvedic Medicine and Surgery) → `Bachelor's`
- BHMS (Bachelor of Homoeopathic Medicine and Surgery) → `Bachelor's`
- BUMS (Bachelor of Unani Medicine and Surgery) → `Bachelor's`
- BSMS (Bachelor of Siddha Medicine and Surgery) → `Bachelor's`
- BNYS (Bachelor of Naturopathy and Yogic Sciences) → `Bachelor's`
- BVSc and AH (Bachelor of Veterinary Science and Animal Husbandry) → `Bachelor's`
- B.Pharm (Bachelor of Pharmacy) → `Bachelor's`
- Pharm.D (Doctor of Pharmacy) → `Bachelor's`
- B.Sc Nursing → `B.Sc.`
- Post Basic B.Sc Nursing → `B.Sc.`
- BPT (Bachelor of Physiotherapy) → `Bachelor's`
- BOT (Bachelor of Occupational Therapy) → `Bachelor's`
- BASLP (Bachelor of Audiology and Speech-Language Pathology) → `Bachelor's`
- B.Optom (Bachelor of Optometry) → `Bachelor's`
- BMLT (Bachelor of Medical Laboratory Technology) → `Bachelor's`
- B.Sc Medical Lab Technology / Radiology / Anaesthesia / OT / Dialysis / Cardiac Technology → `B.Sc.`
- BPH (Bachelor of Public Health) → `Bachelor's`
- B.Sc Clinical Psychology → `B.Sc.`
- B.Sc Nutrition and Dietetics → `B.Sc.`

#### Bachelor's: Law
- LL.B (3-year) → `LL.B.`
- B.A LL.B (5-year integrated) → `LL.B.`
- BBA LL.B → `LL.B.`
- B.Com LL.B → `LL.B.`
- B.Sc LL.B → `LL.B.`

#### Bachelor's: Agriculture and Allied
- B.Sc Agriculture → `B.Sc.`
- B.Sc Horticulture → `B.Sc.`
- B.Sc Forestry → `B.Sc.`
- B.F.Sc (Bachelor of Fisheries Science) → `B.Sc.`
- B.Tech Agricultural Engineering → `B.E./B.Tech.`
- B.Tech Dairy Technology → `B.E./B.Tech.`
- B.Tech Food Technology → `B.E./B.Tech.`
- B.Sc Community Science / Home Science → `B.Sc.`
- B.Sc Sericulture → `B.Sc.`

#### Postgraduate Diploma
- PGDM (Post Graduate Diploma in Management) → `MBA` (the backend treats PGDM as MBA)
- PGDCA (Post Graduate Diploma in Computer Applications)
- PG Diploma in Translation (Hindi-English)
- PG Diploma in Journalism / Mass Communication
- PG Diploma in Human Resource Management / Personnel Management
- PG Diploma in Business Management
- PG Diploma in Guidance and Counselling
- PGDHM (Hospital Management)
- Other PG Diploma (please specify)

#### Master's: General
- M.A (Master of Arts) → `M.A.`
- M.Sc (Master of Science) → `M.Sc.`
- M.S (Master of Science, research) → `M.Sc.`
- M.Com (Master of Commerce) → `M.Com.`
- MBA (Master of Business Administration) → `MBA`
- Executive MBA → `MBA`
- MCA (Master of Computer Applications) → `MCA`
- MSW (Master of Social Work) → `Master's`
- M.Lib.I.Sc (Master of Library and Information Science) → `Master's`
- MJMC (Master of Journalism and Mass Communication) → `Master's`
- MFA (Master of Fine Arts) → `Master's`
- MPA (Master of Performing Arts) → `Master's`
- M.Des (Master of Design) → `Master's`
- M.Ed (Master of Education) → `Master's`
- M.P.Ed (Master of Physical Education) → `Master's`
- M.Voc (Master of Vocation) → `Master's`
- MHM (Master of Hotel Management) → `Master's`
- MTTM (Master of Tourism and Travel Management) → `Master's`
- M.Stat (Master of Statistics) → `M.Sc.`
- M.Phil (Master of Philosophy) → `Master's`

#### Master's: Engineering and Technology
- M.Tech (Master of Technology) → `M.E./M.Tech.`
- M.E (Master of Engineering) → `M.E./M.Tech.`
- M.S (Engineering, by research) → `M.E./M.Tech.`
- M.Arch (Master of Architecture) → `Master's`
- M.Plan (Master of Planning) → `Master's`

#### Master's: Medical and Health
- MD (Doctor of Medicine, postgraduate) → `Master's`
- MS (Master of Surgery) → `Master's`
- DNB (Diplomate of National Board) → `Master's`
- MDS (Master of Dental Surgery) → `Master's`
- MD / MS (Ayurveda, Homoeopathy, Unani or Siddha) → `Master's`
- MVSc (Master of Veterinary Science) → `Master's`
- M.Pharm (Master of Pharmacy) → `Master's`
- M.Sc Nursing → `M.Sc.`
- MPT (Master of Physiotherapy) → `Master's`
- MOT (Master of Occupational Therapy) → `Master's`
- MASLP (Master of Audiology and Speech-Language Pathology) → `Master's`
- MPH (Master of Public Health) → `Master's`
- M.Optom (Master of Optometry) → `Master's`
- M.Sc Medical Lab Technology / Clinical Research → `M.Sc.`
- DM / M.Ch (super-specialty) → `Master's`

#### Master's: Law
- LL.M (Master of Laws) → `Master's`

#### Master's: Agriculture
- M.Sc (Agriculture) → `M.Sc.`
- M.Sc (Horticulture) → `M.Sc.`
- M.F.Sc (Master of Fisheries Science) → `M.Sc.`
- M.Tech Agricultural Engineering / Dairy Technology / Food Technology → `M.E./M.Tech.`

#### Doctorate
- Ph.D → `Ph.D.`
- Ph.D (Integrated: M.Sc + Ph.D, or M.Tech + Ph.D) → `Ph.D.`
- D.Phil → `Ph.D.`
- D.Sc / D.Litt / LL.D (higher doctorate) → `Ph.D.`
- Post-Doctoral Fellowship → `Ph.D.`

#### Professional Qualifications (not university degrees)
- CA (Chartered Accountant, ICAI): Final / Intermediate / Foundation
- CS (Company Secretary, ICSI): Professional / Executive
- CMA (Cost and Management Accountant, ICMAI): Final / Intermediate
- CFA (Chartered Financial Analyst)
- Actuary (IAI)
- Associate of the Institute of Chartered Accountants (ACA)
- Associate of the Institute of Cost Accountants (ACMA)
- Other (please specify)

### 2.1a Board (shown only for 10th and 12th)

**National boards**
- CBSE (Central Board of Secondary Education)
- CISCE (ICSE for 10th / ISC for 12th)
- NIOS (National Institute of Open Schooling)
- IB (International Baccalaureate)
- Cambridge International (IGCSE / A Levels)

**State boards**
- Andhra Pradesh: BSEAP (10th), BIEAP (12th)
- Assam: SEBA (10th), AHSEC (12th)
- Bihar: BSEB
- Chhattisgarh: CGBSE
- Goa: GBSHSE
- Gujarat: GSEB
- Haryana: HBSE (BSEH)
- Himachal Pradesh: HPBOSE
- Jammu and Kashmir: JKBOSE
- Jharkhand: JAC
- Karnataka: KSEAB (KSEEB for 10th, PUE for 12th)
- Kerala: Kerala Pareeksha Bhavan (10th), DHSE (12th)
- Madhya Pradesh: MPBSE
- Maharashtra: MSBSHSE
- Manipur: BOSEM (10th), COHSEM (12th)
- Meghalaya: MBOSE
- Mizoram: MBSE
- Nagaland: NBSE
- Odisha: BSE Odisha (10th), CHSE (12th)
- Punjab: PSEB
- Rajasthan: RBSE (BSER)
- Tamil Nadu: TNBSE / DGE Tamil Nadu
- Telangana: BSETS (10th), TSBIE (12th)
- Tripura: TBSE
- Uttar Pradesh: UPMSP
- Uttarakhand: UBSE
- West Bengal: WBBSE (10th), WBCHSE (12th)
- State Madrasa Board (any state)
- State Sanskrit Board (any state)
- State Open School (any state)
- Other (please specify)

### 2.2 Stream / Subject / Branch (filtered by degree)

The menu shows the group that fits the chosen degree, but search covers every group. Allow **multiple subjects** for B.A and B.Sc (for example Physics + Chemistry + Mathematics), because ads often ask for a subject "at graduation level".

#### 12th streams
- Science (PCM: Physics, Chemistry, Mathematics)
- Science (PCB: Physics, Chemistry, Biology)
- Science (PCMB)
- Commerce (with Mathematics)
- Commerce (without Mathematics)
- Arts / Humanities
- Vocational
- Agriculture
- Home Science
- Fine Arts
- Other (please specify)

#### Engineering and technology branches (Diploma, B.Tech, B.E, M.Tech, M.E)
- Aeronautical Engineering
- Aerospace Engineering
- Agricultural Engineering
- Apparel Technology
- Applied Electronics and Instrumentation
- Architecture
- Artificial Intelligence and Data Science
- Artificial Intelligence and Machine Learning
- Automation and Robotics
- Automobile Engineering
- Biochemical Engineering
- Bioinformatics
- Biomedical Engineering
- Biotechnology
- Ceramic Engineering
- Chemical Engineering
- Civil Engineering
- Computer Engineering
- Computer Science and Engineering (CSE)
- CSE (Artificial Intelligence)
- CSE (AI and ML)
- CSE (Data Science)
- CSE (Cyber Security)
- CSE (Internet of Things)
- CSE (Blockchain)
- Computer Science and Business Systems
- Construction Technology / Construction Management
- Dairy Technology
- Electrical Engineering
- Electrical and Electronics Engineering (EEE)
- Electronics Engineering
- Electronics and Communication Engineering (ECE)
- Electronics and Telecommunication Engineering (ETC / ExTC)
- Electronics and Instrumentation Engineering (EIE)
- Electronics and Computer Engineering
- VLSI Design
- Energy Engineering
- Engineering Physics
- Environmental Engineering
- Fire Technology and Safety Engineering
- Food Technology
- Footwear Technology
- Geoinformatics
- Geotechnical Engineering
- Industrial Engineering
- Industrial and Production Engineering
- Information Technology (IT)
- Instrumentation and Control Engineering
- Leather Technology
- Manufacturing Engineering
- Marine Engineering
- Materials Science and Engineering
- Mathematics and Computing
- Mechanical Engineering
- Mechatronics Engineering
- Metallurgical Engineering / Metallurgy
- Metallurgical and Materials Engineering
- Mining Engineering
- Mining Machinery Engineering
- Naval Architecture and Ocean Engineering
- Nanotechnology
- Nuclear Engineering
- Ocean Engineering
- Petroleum Engineering
- Petrochemical Engineering
- Pharmaceutical Engineering
- Plastic Engineering / Polymer Engineering
- Power Engineering
- Printing Technology
- Production Engineering
- Renewable Energy Engineering
- Robotics Engineering
- Rubber Technology
- Safety and Fire Engineering
- Structural Engineering (M.Tech)
- Surveying
- Telecommunication Engineering
- Textile Engineering / Textile Technology
- Transportation Engineering (M.Tech)
- Water Resources Engineering (M.Tech)
- Thermal Engineering (M.Tech)
- Power Systems (M.Tech)
- Communication Systems (M.Tech)
- Other (please specify)

#### Sciences (B.Sc, M.Sc, Ph.D)
- Agriculture
- Anthropology
- Applied Physics
- Applied Chemistry
- Applied Mathematics
- Astrophysics / Astronomy
- Atmospheric Science
- Biochemistry
- Bioinformatics
- Biology
- Biophysics
- Biostatistics
- Biotechnology
- Botany
- Chemistry
- Clinical Research
- Computer Science
- Data Science
- Earth Sciences
- Ecology
- Electronics
- Environmental Science
- Food Science and Technology
- Forensic Science
- Forestry
- Genetics
- Geography
- Geology
- Geophysics
- Home Science / Community Science
- Horticulture
- Immunology
- Industrial Chemistry
- Information Technology
- Life Sciences
- Marine Biology / Marine Sciences
- Mathematics
- Mathematical Sciences
- Medical Physics
- Meteorology
- Microbiology
- Molecular Biology
- Nanoscience
- Neuroscience
- Nutrition and Dietetics
- Oceanography
- Organic Chemistry / Inorganic Chemistry / Physical Chemistry / Analytical Chemistry
- Pharmacology
- Physical Sciences
- Physics
- Plant Science
- Polymer Science
- Psychology
- Remote Sensing and GIS
- Seed Technology
- Sericulture
- Statistics
- Textile Science
- Toxicology
- Virology
- Wildlife Science
- Zoology
- Other (please specify)

#### Arts, humanities and social sciences (B.A, M.A, Ph.D)
- Adult Education
- Ancient Indian History, Culture and Archaeology
- Anthropology
- Arabic
- Archaeology
- Assamese
- Bengali
- Buddhist Studies
- Comparative Literature
- Criminology
- Defence and Strategic Studies
- Development Studies
- Disaster Management
- Dogri
- Economics
- Education
- English
- English Literature
- Ethics / Philosophy
- Folk Literature
- French
- Gandhian Studies
- Gender / Women's Studies
- Geography
- German
- Gujarati
- Hindi
- History
- Human Rights
- Indian Culture
- Indian Knowledge Systems
- International Relations
- Islamic Studies
- Japanese
- Journalism and Mass Communication
- Kannada
- Kashmiri
- Konkani
- Labour Welfare / Personnel Management
- Library and Information Science
- Linguistics
- Maithili
- Malayalam
- Manipuri
- Marathi
- Music
- Nepali
- Odia
- Pali
- Performing Arts (Dance, Drama, Theatre)
- Persian
- Philosophy
- Physical Education
- Political Science
- Population Studies
- Prakrit
- Psychology
- Public Administration
- Punjabi
- Rajasthani
- Rural Development
- Russian
- Sanskrit
- Santali
- Sindhi
- Social Work
- Sociology
- Spanish
- Tamil
- Telugu
- Tourism Administration and Management
- Tribal and Regional Languages / Literature
- Urdu
- Visual Arts (Drawing, Painting, Sculpture, Applied Art)
- Yoga
- Other (please specify)

#### Commerce and management (B.Com, M.Com, BBA, MBA, PGDM)
- Accounting and Finance
- Accountancy
- Banking and Insurance
- Business Administration
- Business Analytics
- Business Economics
- Commerce (General)
- Corporate Secretaryship
- Cost Accounting
- E-Commerce
- Entrepreneurship
- Finance
- Financial Markets
- Healthcare / Hospital Management
- Human Resource Management (HRM)
- Information Systems Management
- International Business
- Logistics and Supply Chain Management
- Marketing
- Operations Management
- Personnel Management and Industrial Relations
- Public Policy
- Retail Management
- Rural Management
- Taxation
- Tourism and Hospitality Management
- Agri-Business Management
- Other (please specify)

#### Computer applications (BCA, MCA, PGDCA)
- Computer Applications (General)
- Cloud Computing
- Cyber Security
- Data Analytics
- Data Science
- Artificial Intelligence and Machine Learning
- Software Engineering
- Web and Mobile Development
- Other (please specify)

#### Medical and health specialisations (MD, MS, DNB and similar)
- Anaesthesiology
- Anatomy
- Biochemistry
- Community Medicine / Preventive and Social Medicine
- Dermatology, Venereology and Leprosy
- Emergency Medicine
- Family Medicine
- Forensic Medicine
- General Medicine
- General Surgery
- Hospital Administration
- Microbiology
- Obstetrics and Gynaecology
- Ophthalmology
- Orthopaedics
- Otorhinolaryngology (ENT)
- Paediatrics
- Pathology
- Pharmacology
- Physiology
- Physical Medicine and Rehabilitation
- Psychiatry
- Radiodiagnosis / Radiology
- Radiation Oncology
- Respiratory Medicine
- Sports Medicine
- Transfusion Medicine
- Cardiology (DM)
- Neurology (DM)
- Nephrology (DM)
- Gastroenterology (DM)
- Oncology (DM)
- Neurosurgery (M.Ch)
- Plastic Surgery (M.Ch)
- Urology (M.Ch)
- Cardiothoracic Surgery (M.Ch)
- Paediatric Surgery (M.Ch)
- Dental specialisations: Orthodontics, Prosthodontics, Periodontics, Endodontics, Oral Surgery, Oral Pathology, Pedodontics, Public Health Dentistry
- AYUSH specialisations: Kayachikitsa, Panchakarma, Shalya Tantra, Dravyaguna, Materia Medica, Practice of Medicine, Repertory, Case Taking
- Nursing specialisations: Medical-Surgical, Community Health, Obstetric and Gynaecological, Paediatric, Psychiatric / Mental Health
- Pharmacy specialisations: Pharmaceutics, Pharmacology, Pharmaceutical Chemistry, Pharmacognosy, Pharmaceutical Analysis, Quality Assurance, Regulatory Affairs
- Other (please specify)

#### Law specialisations (LL.M)
- Constitutional Law
- Corporate / Business Law
- Criminal Law
- Environmental Law
- Human Rights Law
- Intellectual Property Law
- International Law
- Labour Law
- Taxation Law
- Cyber Law
- Family Law
- Other (please specify)

#### Education (B.Ed, M.Ed): teaching subjects
- English, Hindi, Sanskrit, Urdu, regional language
- Mathematics
- Physical Science
- Biological Science
- Social Science
- Commerce
- Computer Science
- Special Education (Hearing Impairment / Visual Impairment / Intellectual Disability / Learning Disability)
- Other (please specify)

#### ITI trades (NCVT / SCVT)

**Engineering trades**
- Architectural Assistant
- Attendant Operator (Chemical Plant)
- Basic Cosmetology (non-engineering, listed here for search)
- Carpenter
- Civil Engineer Assistant
- COPA (Computer Operator and Programming Assistant)
- Draughtsman (Civil)
- Draughtsman (Mechanical)
- Electrician
- Electronics Mechanic
- Electroplater
- Fitter
- Foundryman
- Information and Communication Technology System Maintenance
- Instrument Mechanic
- Instrument Mechanic (Chemical Plant)
- Laboratory Assistant (Chemical Plant)
- Lift and Escalator Mechanic
- Machinist
- Machinist (Grinder)
- Maintenance Mechanic (Chemical Plant)
- Marine Engine Fitter
- Mason (Building Constructor)
- Mechanic (Agricultural Machinery)
- Mechanic (Auto Electrical and Electronics)
- Mechanic (Diesel)
- Mechanic (Motor Vehicle)
- Mechanic (Refrigeration and Air Conditioning)
- Mechanic (Tractor)
- Mechanic Electric Vehicle
- Mechanic Mechatronics
- Mechanic Medical Electronics
- Painter (General)
- Plumber
- Pump Operator cum Mechanic
- Radiology Technician
- Sheet Metal Worker
- Solar Technician (Electrical)
- Surveyor
- Tool and Die Maker (Dies and Moulds)
- Tool and Die Maker (Press Tools, Jigs and Fixtures)
- Turner
- Welder
- Welder (Gas and Electric)
- Wireman
- Drone Technician
- Technician Mechatronics
- Internet of Things Technician
- Fiber-to-the-Home Technician

**Non-engineering trades**
- Baker and Confectioner
- Craftsman Food Production (General)
- Cutting and Sewing
- Data Entry Operator
- Desktop Publishing Operator
- Dress Making
- Driver cum Mechanic (Light Motor Vehicle)
- Fashion Design and Technology
- Fire Technology and Industrial Safety Management
- Fruits and Vegetables Processing
- Hair and Skin Care
- Health Sanitary Inspector
- Hospital Housekeeping
- Library and Information Science
- Office Assistant cum Computer Operator
- Secretarial Practice (English)
- Sewing Technology
- Stenographer and Secretarial Assistant (English)
- Stenographer and Secretarial Assistant (Hindi)
- Surface Ornamentation Techniques (Embroidery)
- Travel and Tour Assistant
- Front Office Assistant
- Multimedia, Animation and Special Effects
- Other (please specify)

The DGT trade list changes yearly (31 "new age" trades were added recently), so allow free text.

### 2.3 University / Institute Name

There are about 1,290 universities and over 48,000 colleges in India, so do not hard-code this list.

- **Source to import:** the AISHE "All Universities" dataset (Excel, Open Government Licence), published on the AIKOSH portal by the Ministry of Education. Convert it to JSON and serve it through a search endpoint.
- **Pin these to the top of search results** (most common in ads):
  - **IITs (23):** Bombay, Delhi, Madras, Kanpur, Kharagpur, Roorkee, Guwahati, Hyderabad, Indore, BHU Varanasi, ISM Dhanbad, Gandhinagar, Ropar, Patna, Bhubaneswar, Mandi, Jodhpur, Tirupati, Palakkad, Jammu, Dharwad, Bhilai, Goa
  - **NITs (31):** Agartala, Allahabad (MNNIT), Andhra Pradesh, Arunachal Pradesh, Bhopal (MANIT), Calicut, Delhi, Durgapur, Goa, Hamirpur, Jaipur (MNIT), Jalandhar, Jamshedpur, Karnataka (Surathkal), Kurukshetra, Manipur, Meghalaya, Mizoram, Nagaland, Nagpur (VNIT), Patna, Puducherry, Raipur, Rourkela, Sikkim, Silchar, Srinagar, Surat (SVNIT), Tiruchirappalli, Uttarakhand, Warangal
  - **IISERs (7):** Pune, Kolkata, Mohali, Bhopal, Thiruvananthapuram, Tirupati, Berhampur
  - **IISc** Bengaluru
  - **AIIMS:** New Delhi plus the state AIIMS (Bhopal, Bhubaneswar, Jodhpur, Patna, Raipur, Rishikesh, Bathinda, Bibinagar, Bilaspur, Deoghar, Gorakhpur, Guwahati, Kalyani, Madurai, Mangalagiri, Nagpur, Rae Bareli, Rajkot, Vijaypur Jammu, Awantipora, Darbhanga, Rewari)
  - **Central universities:** University of Delhi, JNU, Jamia Millia Islamia, BHU, AMU, University of Hyderabad, Visva-Bharati, Pondicherry University, and the other central universities (about 55 in total)
- **Always end with** "My institute is not listed (please specify)".

### 2.4 Institute Category

- Central University
- State University (Government)
- State Private University
- Deemed-to-be University (Government)
- Deemed-to-be University (Private)
- Institute of National Importance (IIT, NIT, IIM, AIIMS, IISER, IIIT and similar)
- Government College (affiliated to a university)
- Government-Aided College
- Private College (affiliated to a university)
- Autonomous College
- Open University / Distance Education Centre
- Foreign University
- Polytechnic (Government / Private)
- ITI (Government / Private)
- School (for 10th and 12th)
- Other (please specify)

### 2.4a Mode of Study (new)

- Regular / Full-time
- Part-time
- Distance / Correspondence
- Open University (ODL)
- Online (UGC-approved online degree)
- Sandwich / Integrated with work

### 2.5 Year of Passing

- Years from 1960 to the current year + 5 (newest first)
- **Result status** (new, its own menu):
  - Completed (result declared)
  - Final year / final semester appearing
  - Result awaited
  - Currently pursuing (not final year)

### 2.6 Marks / Grade

**Scale menu**
- Percentage (out of 100)
- CGPA out of 10
- CGPA out of 4
- CGPA out of 7 (some agricultural universities)
- CGPA / OGPA out of 5
- Grade / Division only

**Division menu** (shown when "Grade / Division only" is picked)
- First Division with Distinction
- First Division
- Second Division
- Third Division
- Pass

Also add a text box "Conversion formula used by my university" (NTPC and other PSUs ask for this). The backend stores `marks_percent`, so convert CGPA to a percentage when saving and keep the original value as well.

### 2.7 Specialisation (suggestions, filtered by stream; free text allowed)

- **Computer science / IT:** Artificial Intelligence, Machine Learning, Data Science, Cyber Security, Cloud Computing, Internet of Things, Blockchain, Computer Networks, Software Engineering, Computer Vision, Natural Language Processing, Big Data, Embedded Systems, Quantum Computing
- **Electrical / Electronics:** Power Systems, Power Electronics, Control Systems, VLSI, Embedded Systems, Signal Processing, Communication Systems, Microwave Engineering, Renewable Energy, Instrumentation
- **Mechanical:** Thermal Engineering, Design Engineering, Manufacturing, Production, CAD/CAM, Robotics, Automobile, Fluid Mechanics, Industrial Engineering, Energy Systems
- **Civil:** Structural, Geotechnical, Transportation, Environmental, Water Resources, Construction Management, Surveying, Remote Sensing
- **Chemical / process:** Process Engineering, Petroleum Refining, Petrochemicals, Polymer, Carbon Capture (CCUS), Green Hydrogen, Coal Gasification
- **Physics:** Condensed Matter, Nuclear, Particle, Astrophysics, Optics / Photonics, Quantum, Electronics, Plasma
- **Chemistry:** Organic, Inorganic, Physical, Analytical, Medicinal, Polymer, Environmental
- **Life sciences:** Genetics, Microbiology, Molecular Biology, Biotechnology, Immunology, Ecology, Plant Pathology, Entomology
- **Mathematics / Statistics:** Pure Mathematics, Applied Mathematics, Operations Research, Actuarial Science, Biostatistics, Econometrics
- **Commerce / management:** Finance, Marketing, HR, Operations, Business Analytics, International Business, Banking
- **Agriculture:** Agronomy, Soil Science, Plant Breeding and Genetics, Entomology, Plant Pathology, Horticulture, Agricultural Economics, Agricultural Extension, Animal Science, Dairy Science, Fisheries
- **Arts:** by subject (free text)

---

## SECTION 3: Work Experience

### 3.0 Experience Status (asked once, before the entries)

- Fresher (no work experience)
- Experienced
- Currently a student
- Internship experience only

### 3.1 Job Title / Designation (searchable, grouped)

**Government: clerical and support**
Multi-Tasking Staff (MTS), Peon / Office Attendant, Lower Division Clerk (LDC), Upper Division Clerk (UDC), Junior Assistant, Senior Assistant, Assistant, Assistant Section Officer (ASO), Section Officer (SO), Office Superintendent, Data Entry Operator (DEO), Stenographer Grade C, Stenographer Grade D, Personal Assistant (PA), Private Secretary (PS), Junior Hindi Translator, Senior Hindi Translator, Junior Translation Officer, Record Keeper, Store Keeper, Accountant, Junior Accountant, Auditor, Tax Assistant, Inspector (Income Tax / Central Excise / GST), Postal Assistant, Sorting Assistant, Clerk (Bank), Probationary Officer (Bank), Canteen Attendant, Driver / Staff Car Driver

**Government: officers and administration**
Assistant Commissioner, Deputy Commissioner, Under Secretary, Deputy Secretary, Director, Joint Director, Deputy Director, Assistant Director, Administrative Officer, Registrar, Deputy Registrar, Assistant Registrar, Finance Officer, Accounts Officer, Law Officer, Public Relations Officer, Chief Executive Officer, Block Development Officer, Tehsildar, Sub-Divisional Magistrate, District Collector / Magistrate

**Government: technical**
Junior Engineer (JE), Assistant Engineer (AE), Executive Engineer (EE), Superintending Engineer, Chief Engineer, Technical Officer, Technical Assistant, Technician, Senior Technician, Laboratory Assistant, Laboratory Attendant, Scientific Assistant, Scientist B / C / D / E / F / G, Project Scientist, Draughtsman, Surveyor, Fireman, Fire Officer, Station Officer

**PSU / corporate grades**
Graduate Engineer Trainee (GET), Management Trainee (MT), Executive Trainee (ET), Executive, Assistant Manager, Deputy Manager, Manager, Senior Manager, Chief Manager, Assistant General Manager (AGM), Deputy General Manager (DGM), General Manager (GM), Chief General Manager (CGM), Executive Director, Director

**Teaching**
Primary Teacher (PRT), Trained Graduate Teacher (TGT), Post Graduate Teacher (PGT), Lecturer, Assistant Professor, Associate Professor, Professor, Guest Faculty, Visiting Faculty, Teaching Assistant, Principal, Vice-Principal, Headmaster, Librarian, Physical Education Teacher (PET / PTI), Special Educator, Instructor, Craft Instructor (ITI)

**Research**
Junior Research Fellow (JRF), Senior Research Fellow (SRF), Research Associate (RA), Research Assistant, Project Associate I / II, Project Assistant, Young Professional I / II, Post-Doctoral Fellow, Field Investigator, Research Scientist

**Medical and health**
Medical Officer, Resident Doctor (Junior / Senior), Specialist, Consultant, Staff Nurse, Nursing Officer, ANM, Pharmacist, Laboratory Technician, Radiographer, Physiotherapist, Occupational Therapist, Audiologist, Speech-Language Pathologist, Clinical Psychologist, Dietician, Health Inspector, Multi-Purpose Health Worker, ASHA Worker

**Defence and police**
Constable, Head Constable, Sub-Inspector, Inspector, Sepoy, Naik, Havildar, Junior Commissioned Officer, Lieutenant, Captain, Major, Lieutenant Colonel, Colonel, Agniveer, Airman, Sailor

**Private sector: IT**
Software Engineer, Senior Software Engineer, Software Developer, Full Stack Developer, Frontend Developer, Backend Developer, Mobile App Developer, DevOps Engineer, Cloud Engineer, Data Analyst, Data Scientist, Data Engineer, Machine Learning Engineer, AI Engineer, QA / Test Engineer, Business Analyst, System Administrator, Network Engineer, Cyber Security Analyst, Database Administrator, Technical Lead, Engineering Manager, Product Manager, Project Manager, Scrum Master, Solutions Architect, Technical Support Engineer, UI/UX Designer

**Private sector: other**
Sales Executive, Business Development Executive, Marketing Executive, Digital Marketing Executive, HR Executive, Recruiter, Accountant, Finance Analyst, Chartered Accountant, Company Secretary, Legal Advisor / Advocate, Operations Executive, Customer Service Executive, Content Writer, Graphic Designer, Production Engineer, Quality Engineer, Maintenance Engineer, Site Engineer, Design Engineer, Supply Chain Executive, Store Manager, Relationship Manager, Consultant

**Other**
Intern / Trainee, Apprentice, Freelancer, Self-Employed / Business Owner, Advocate (practising), Other (please specify)

### 3.2 Organisation Name

This needs a searchable list with free text allowed. Suggested seeds:

- **Ministries and departments:** let users type freely; offer "Ministry of ___", "Department of ___"
- **Maharatna PSUs:** BHEL, BPCL, Coal India, GAIL, HPCL, IOCL, NTPC, ONGC, Power Grid, SAIL, REC, Oil India, PFC (check the latest DPE list for additions)
- **Navratna and other well-known PSUs:** BEL, HAL, NALCO, NMDC, NBCC, NLC India, Shipping Corporation, Container Corporation, Engineers India, RINL, IRCON, RVNL, RITES, IRCTC, IRFC, Mazagon Dock, Cochin Shipyard, Garden Reach Shipbuilders, BEML, Bharat Dynamics, MECON, NHPC, SJVN, THDC, DVC, NFL, RCF, BECIL, NSIC, Andrew Yule, AWEIL, CPCL
- **Research organisations:** ISRO, DRDO, BARC, CSIR labs (NPL, NCL, IICT, CDRI, NEERI, NIO and others), ICAR institutes, ICMR institutes, DAE units, IITM, NIOT
- **Banks:** SBI, Bank of Baroda, Punjab National Bank, Canara Bank, Union Bank of India, Bank of India, Indian Bank, Central Bank of India, Indian Overseas Bank, UCO Bank, Bank of Maharashtra, Punjab and Sind Bank, RBI, NABARD, SIDBI, EXIM Bank, plus regional rural banks
- **Private companies:** free text, optionally with autocomplete from the MCA company register

### 3.3 Sector

- Central Government (Ministry / Department / Attached Office)
- State Government
- Union Territory Administration
- Local Body (Municipal Corporation / Panchayat)
- Public Sector Undertaking: Central (CPSE)
- Public Sector Undertaking: State
- Public Sector Bank
- Private Bank / NBFC / Financial Services
- Insurance
- Autonomous Body / Statutory Body
- Defence / Armed Forces
- Central Armed Police Forces / State Police
- Railways
- University / College (Government)
- University / College (Private)
- School (Government)
- School (Private)
- Research Institution (Government)
- Research Institution (Private / Industry R&D)
- Hospital / Healthcare (Government)
- Hospital / Healthcare (Private)
- Pharmaceuticals / Life Sciences
- Information Technology / Software
- IT-enabled Services / BPO
- Telecommunications
- Electronics / Semiconductors
- Manufacturing
- Automobile
- Energy / Power / Oil and Gas
- Renewable Energy
- Mining / Metals / Steel
- Construction / Infrastructure / Real Estate
- Chemicals / Fertilisers
- Textiles / Apparel
- FMCG / Retail
- E-commerce
- Logistics / Shipping / Aviation
- Agriculture / Food Processing / Dairy
- Media / Entertainment / Publishing
- Hospitality / Tourism
- Legal Services
- Consulting
- NGO / Non-Profit / Development Sector
- International Organisation (UN, World Bank and similar)
- Startup
- Self-employed / Freelance
- Other (please specify)

### 3.4 Employment Type / Nature of Appointment

These match the wording of government bio-data forms (the BOCCS, NCB and A&N Administration ads in the uploaded Employment News use exactly these terms).

- Regular / Permanent
- Quasi-Permanent
- Temporary
- Ad-hoc
- Contractual
- Deputation
- Short-Term Contract (STC)
- Absorption
- Re-employment
- Probation
- Outsourced (through an agency)
- Project-based
- Guest / Visiting
- Part-time
- Full-time (private sector)
- Internship
- Apprenticeship
- Fellowship (JRF / SRF / RA)
- Freelance / Consultant
- Self-employed
- Other (please specify)

### 3.5 Government Service Details (new; shown only when the sector is government, PSU or autonomous)

**Organisation type** (wording from the deputation proforma, item 11)
- Central Government
- State Government
- Autonomous Organisation
- Government Undertaking (PSU)
- University
- Other

**Pay level (7th CPC pay matrix)**
| Option | Starting basic pay |
|---|---|
| Level 1 | ₹18,000 |
| Level 2 | ₹19,900 |
| Level 3 | ₹21,700 |
| Level 4 | ₹25,500 |
| Level 5 | ₹29,200 |
| Level 6 | ₹35,400 |
| Level 7 | ₹44,900 |
| Level 8 | ₹47,600 |
| Level 9 | ₹53,100 |
| Level 10 | ₹56,100 |
| Level 11 | ₹67,700 |
| Level 12 | ₹78,800 |
| Level 13 | ₹1,23,100 |
| Level 13A | ₹1,31,100 |
| Level 14 | ₹1,44,200 |
| Level 15 | ₹1,82,200 |
| Level 16 | ₹2,05,400 |
| Level 17 | ₹2,25,000 |
| Level 18 | ₹2,50,000 |
| Not on 7th CPC scale (IDA / PSU scale / state scale) | opens a text box |

Check the starting figures against the official pay matrix before launch.

**Group**
- Group A (Gazetted)
- Group B (Gazetted)
- Group B (Non-Gazetted)
- Group C
- Not applicable

**Post held on**
- Regular basis
- Deputation
- Ad-hoc
- Contract

---

## SECTION 4: Eligibility Details

### 4.1 Category

| Option | Store as | Note |
|---|---|---|
| General / Unreserved (UR) | `UR` | |
| EWS (Economically Weaker Section) | `EWS` | Needs an income and asset certificate for the current year |
| OBC (Non-Creamy Layer), central list | `OBC` | |
| OBC (Non-Creamy Layer), state list only | `OBC_STATE` | Counts as OBC only for that state's jobs; elsewhere it is UR (the DSSSB ad says "OBC (Outside) candidates will be treated as Un-reserved") |
| OBC (Creamy Layer) | `UR` | Not eligible for OBC reservation |
| SC (Scheduled Caste) | `SC` | |
| ST (Scheduled Tribe) | `ST` | |

Follow-up question when OBC, SC or ST is chosen: **certificate issued by** (Central list / State list, with the state name).

### 4.2 Person with Benchmark Disability (PwBD)

**Question 1: Do you have a disability certificate?**
- No
- Yes, 40% or more (benchmark disability)
- Yes, below 40%

Only "40% or more" qualifies for PwBD reservation and relaxation.

**Question 2: Type of disability** (multi-select, shown only if Yes). These are the 21 disabilities in the RPwD Act 2016, grouped by the reservation clause that ads use. The abbreviations are the ones printed in advertisements.

**Clause (a): Blindness and low vision**
- Blindness (B)
- Low Vision (LV)

**Clause (b): Deaf and hard of hearing**
- Deaf (D)
- Hard of Hearing (HH)

**Clause (c): Locomotor disability, including cerebral palsy, leprosy cured, dwarfism, acid attack victims and muscular dystrophy**
- One Arm (OA)
- One Leg (OL)
- Both Arms (BA)
- Both Legs (BL)
- One Arm and One Leg (OAL)
- Both Legs and One Arm (BLOA)
- Both Legs and Both Arms (BLA)
- Cerebral Palsy (CP)
- Leprosy Cured (LC)
- Dwarfism (Dw)
- Acid Attack Victim (AAV)
- Muscular Dystrophy (MDy)
- Spinal Deformity (SD)
- Spinal Injury (SI)

**Clause (d): Autism, intellectual disability, specific learning disability and mental illness**
- Autism Spectrum Disorder, mild (ASD-M)
- Autism Spectrum Disorder, moderate (ASD-MoD)
- Intellectual Disability (ID)
- Specific Learning Disability (SLD)
- Mental Illness (MI)

**Clause (e): Multiple disabilities from clauses (a) to (d), including deaf-blindness**
- Multiple Disabilities (MD)
- Deaf-Blindness

**Other specified disabilities** (in the Act's schedule; may not be eligible for job reservation unless the ad says so)
- Speech and Language Disability
- Chronic Neurological Conditions
- Multiple Sclerosis
- Parkinson's Disease
- Thalassemia
- Haemophilia
- Sickle Cell Disease

Source: the official text of the RPwD Act 2016 on India Code. The clause (a) to (e) grouping above should be checked against Section 34(1) of the Act before launch.

**Question 3: Do you need a scribe for written exams?** Yes / No

### 4.3 Ex-Serviceman and Defence Status

- Not applicable
- Ex-Serviceman: Army
- Ex-Serviceman: Navy
- Ex-Serviceman: Air Force
- Ex-Serviceman: Coast Guard / CAPF (where recognised)
- Disabled Defence Service Personnel
- Ex-Agniveer
- Serving defence personnel (within 1 year of release)
- Dependant of a serviceman killed in action

Follow-up fields: date of enrolment, date of release, rank at release.

### 4.4 Marital Status (replaces the Widow yes/no field)

- Single / Never married
- Married
- Widow
- Widower
- Divorced
- Judicially separated
- Divorced or judicially separated, and remarried

Widows and divorced or judicially separated women who have not remarried get age relaxation up to 35 years (40 for SC/ST) for Group C posts.

### 4.5 Government Employee Status

- Not a government employee
- Central Government employee (3 or more years of continuous service)
- Central Government employee (less than 3 years)
- State Government employee
- PSU employee
- Autonomous body employee
- Contractual employee of a government department (the DSSSB ad gives relaxation for this)
- Retired Government servant

### 4.6 Other Special Categories (new, multi-select)

- Meritorious Sportsperson
- Domicile of Jammu and Kashmir (1980 to 1989), where an ad gives relaxation
- Kashmiri Migrant
- Dependant of a freedom fighter
- Riot / terror victim family
- Minority community (informational only; there is no reservation in central jobs)
- None

### 4.7 Domicile State (new)

The same list of 28 states and 8 union territories as 1.6.

### 4.8 Nationality (new)

- Indian
- Subject of Nepal
- Subject of Bhutan
- Tibetan refugee (settled in India before 1 January 1962)
- Person of Indian Origin (migrated to India)
- OCI cardholder
- Other (please specify)

---

## SECTION 5: Preferences

### 5.1 Match Mode (corrected to the backend's values)

| Option shown | Store as | Meaning |
|---|---|---|
| Use my manual details only | `manual_only` | Eligibility uses only what the user typed |
| Use my CV only | `cv_only` | Eligibility uses only data extracted from the CV |
| Use both (recommended) | `hybrid` | Combines both |

### 5.2 Preferred Job Categories (multi-select)

- Teaching (school)
- Teaching (college / university faculty)
- Research / Scientific
- Research fellowship (JRF / SRF / RA / Post-doc)
- Engineering / Technical
- IT / Software
- Medical / Doctor
- Nursing / Paramedical
- Pharmacy
- Administration / Clerical
- Accounts / Finance / Audit
- Banking
- Insurance
- Legal
- Management / Executive
- Human Resources
- Library
- Translation / Language
- Stenography / Typing / Data Entry
- Defence / Armed Forces
- Police / Paramilitary / Security
- Railways
- Postal
- Agriculture / Veterinary / Fisheries
- Forest / Environment
- Media / Public Relations
- Social Work / Welfare
- Sports / Physical Education
- Driver / Transport
- Multi-Tasking / Support Staff
- Skilled Trades (ITI-based)
- Apprenticeship / Trainee
- Young Professional / Consultant
- Other (please specify)

### 5.3 Preferred Sectors (multi-select)

- Central Government
- State Government
- PSU (Central)
- PSU (State)
- Public Sector Banks
- Railways
- Defence
- Universities / Colleges
- Schools (Kendriya Vidyalaya, Navodaya, Sainik and others)
- Research Institutions (CSIR, ICAR, ICMR, DRDO, ISRO, DAE)
- AIIMS / Government Hospitals
- Autonomous Bodies
- Judiciary / Tribunals
- Private Sector
- NGO / Development Sector
- Startups
- No preference

### 5.4 Preferred States (new, multi-select)

- All India (no preference)
- The 28 states and 8 union territories from 1.6

### 5.5 Minimum Pay Level (new)

- No minimum
- Level 1 to Level 18 (same list as 3.5)

### 5.6 Expected Salary (quick choices; the range slider is still available)

- Any
- Up to ₹20,000 per month
- ₹20,000 to ₹35,000
- ₹35,000 to ₹50,000
- ₹50,000 to ₹75,000
- ₹75,000 to ₹1,00,000
- ₹1,00,000 to ₹1,50,000
- ₹1,50,000 to ₹2,50,000
- Above ₹2,50,000

### 5.7 Job Type Preference (multi-select)

- Regular / Permanent
- Direct Recruitment
- Contractual
- Deputation
- Deputation including Short-Term Contract (ISTC)
- Absorption
- Re-employment
- Walk-in Interview
- Project-based
- Fellowship (JRF / SRF / RA)
- Young Professional
- Apprenticeship
- Internship
- Part-time
- Guest / Visiting Faculty
- Consultant (retired government servants)
- No preference

### 5.8 Willing for Deputation

- Yes
- No
- Not applicable (not a government employee)

---

## SECTION 6: Languages and Skills

### 6.1 Languages Known

**Scheduled languages (Eighth Schedule of the Constitution, 22)**
Assamese, Bengali, Bodo, Dogri, Gujarati, Hindi, Kannada, Kashmiri, Konkani, Maithili, Malayalam, Manipuri (Meitei), Marathi, Nepali, Odia, Punjabi, Sanskrit, Santali, Sindhi, Tamil, Telugu, Urdu

**Also common**
English, Bhojpuri, Rajasthani, Tulu, Khasi, Garo, Mizo, Kokborok, Bhili, Gondi, Ho, Kurukh, Lepcha, Ladakhi, Garhwali, Kumaoni, Pali, Prakrit, Persian, Arabic

**Foreign languages**
French, German, Spanish, Russian, Japanese, Chinese (Mandarin), Korean, Italian, Portuguese, Other (please specify)

### 6.2 Language Proficiency

Two parts, because government forms ask both ways:

- **Can:** Read / Write / Speak (three checkboxes per language)
- **Level:** Native / Mother tongue, Fluent, Proficient, Intermediate, Basic
- **Studied as a subject up to:** 10th / 12th / Graduation / Post-graduation / Not studied. Ads often say "Hindi as a subject at Matriculation level".

### 6.3 Typing and Stenography (new)

**Typing speed**
- English typing: Not known / 25 wpm / 30 wpm / 35 wpm / 40 wpm / 45 wpm / 50+ wpm
- Hindi typing: Not known / 25 wpm / 30 wpm / 35 wpm / 40+ wpm
- Other language typing: free text

**Stenography (shorthand)**
- English shorthand: Not known / 80 wpm / 100 wpm / 120 wpm
- Hindi shorthand: Not known / 80 wpm / 100 wpm / 120 wpm
- Urdu / other: free text

**Certificate**
- Typing / steno certificate from a recognised institute (Yes / No)

### 6.4 Certifications

**Government computer certificates (common in clerical ads)**
- CCC (Course on Computer Concepts), NIELIT
- BCC (Basic Computer Course), NIELIT
- O Level, NIELIT (formerly DOEACC)
- A Level, NIELIT
- B Level, NIELIT
- MS-CIT (Maharashtra)
- RS-CIT (Rajasthan)
- Tally ERP / Tally Prime certification
- DCA / ADCA / PGDCA (see Education)

**Cloud and IT**
- AWS Certified Cloud Practitioner
- AWS Solutions Architect (Associate / Professional)
- AWS Developer / SysOps / DevOps
- Microsoft Azure Fundamentals (AZ-900)
- Azure Administrator (AZ-104) / Developer (AZ-204) / Solutions Architect (AZ-305)
- Google Cloud Associate Cloud Engineer / Professional Cloud Architect
- Oracle Certified Professional (Java / Database)
- Red Hat Certified System Administrator (RHCSA) / Engineer (RHCE)
- Certified Kubernetes Administrator (CKA)
- Salesforce Administrator / Developer
- SAP certification (module: free text)

**Networking and security**
- CCNA / CCNP / CCIE
- CompTIA A+ / Network+ / Security+
- CEH (Certified Ethical Hacker)
- CISSP
- CISA / CISM
- OSCP

**Data and AI**
- Google Data Analytics Certificate
- Microsoft Power BI Data Analyst (PL-300)
- Tableau Certified
- TensorFlow Developer Certificate
- NPTEL certificate (course name: free text)
- SWAYAM / MOOC certificate (course name: free text)

**Project and quality management**
- PMP (Project Management Professional)
- PRINCE2
- Certified Scrum Master (CSM)
- Six Sigma: Yellow / Green / Black Belt
- ISO 9001 / ISO 14001 / ISO 45001 Lead Auditor
- ISTQB Certified Tester

**Finance**
- NISM certifications
- NCFM
- IRDAI licence (insurance agent)
- JAIIB / CAIIB (bankers)
- CFP (Certified Financial Planner)
- FRM

**Safety and engineering**
- NEBOSH IGC
- Fire and Safety Diploma / Certificate
- Industrial Safety (ADIS)
- Boiler Operation Engineer (BOE)
- Electrical Supervisor / Wireman licence
- Licensed Surveyor

**Medical and health**
- Medical Council registration (State / National Medical Commission)
- Nursing Council registration
- Pharmacy Council registration
- Dental Council registration
- BLS / ACLS (life support)

**Teaching**
- B.Ed / D.El.Ed (see Education)
- Rehabilitation Council of India (RCI) registration

**Law**
- Bar Council enrolment / AIBE certificate

**Driving**
- Driving licence: LMV / HMV / Transport (Commercial) / Motorcycle

- Other (please specify)

### 6.5 Skills (tag input with suggestions)

- **Programming:** Python, Java, C, C++, C#, JavaScript, TypeScript, Go, Rust, PHP, Ruby, Kotlin, Swift, R, MATLAB, Scala, Dart, Shell scripting
- **Web and mobile:** HTML, CSS, React, Angular, Vue.js, Next.js, Node.js, Express, Django, Flask, FastAPI, Spring Boot, ASP.NET, Laravel, Flutter, React Native, Android, iOS
- **Data and databases:** SQL, MySQL, PostgreSQL, Oracle, MongoDB, Redis, Excel (Advanced), Power BI, Tableau, Pandas, NumPy, Apache Spark, Hadoop, ETL
- **AI and ML:** Machine Learning, Deep Learning, TensorFlow, PyTorch, Scikit-learn, NLP, Computer Vision, Generative AI, LLMs, Prompt Engineering
- **Cloud and DevOps:** AWS, Azure, Google Cloud, Docker, Kubernetes, Jenkins, Git, GitHub Actions, Terraform, Linux
- **Engineering tools:** AutoCAD, SolidWorks, CATIA, Creo, Unigraphics NX, ANSYS, STAAD Pro, Revit, ETABS, Primavera, MS Project, MATLAB / Simulink, PLC / SCADA, LabVIEW, Arduino, Raspberry Pi, GIS (ArcGIS, QGIS)
- **Laboratory and research:** PCR, Cell Culture, Chromatography (HPLC / GC), Spectroscopy, Microscopy, SPSS, Stata, R, Origin, LaTeX, Literature Review, Grant Writing
- **Office and administration:** MS Word, MS Excel, MS PowerPoint, Tally, Noting and Drafting, Government File Work (e-Office), GeM Procurement, PFMS, Right to Information handling, Hindi typing
- **Soft skills:** Communication, Leadership, Team Management, Public Speaking, Report Writing, Negotiation, Problem Solving
- **Design and media:** Photoshop, Illustrator, CorelDRAW, Figma, Canva, Video Editing (Premiere Pro, Final Cut), Content Writing, Social Media Management
- Other (type any skill)

---

## SECTION 7: Additional Qualifications

### 7.1 Research Publications

- **Type:** Journal article, Conference paper, Book (authored), Book (edited), Book chapter, Review article, Monograph, Technical report, Thesis, Preprint, Popular article
- **Indexing:** SCI / SCIE, Scopus, Web of Science, UGC-CARE List, PubMed, ESCI, Not indexed, Don't know
- **Author role:** First author, Corresponding author, Co-author, Sole author

### 7.2 Awards and Scholarships

- **Type:** Scholarship, Fellowship, Award, Medal (gold / silver / bronze), Rank (university / state / national), Prize, Grant, Recognition / Appreciation letter
- **Level:** International, National, State, University, Institute, Organisation
- **Common names (suggestions):** INSPIRE Fellowship / Scholarship, KVPY, NTSE, National Scholarship (NSP), Prime Minister's Research Fellowship (PMRF), CSIR JRF / SRF, UGC JRF, DST, DBT, ICMR fellowships, Post-Matric Scholarship, Merit-cum-Means, University Gold Medal, Best Thesis Award, Best Paper Award

### 7.3 Professional Memberships

- **Organisation (suggestions):** IEEE, ACM, Institution of Engineers India (IEI), Computer Society of India (CSI), IETE, Indian Science Congress Association, Indian Chemical Society, Indian Physics Association, Indian Medical Association, Bar Council, ICAI, ICSI, ICMAI, Indian National Science Academy (Fellow / Associate), Other (please specify)
- **Membership type:** Student member, Associate member, Member, Senior member, Life member, Fellow

### 7.4 Patents

- **Status:** Filed, Published, Under examination, Granted, Lapsed
- **Jurisdiction:** India (IPO), USA (USPTO), Europe (EPO), International (WIPO / PCT), Other
- **Role:** Sole inventor, Co-inventor

### 7.5 NCC, NSS and Sports (new)

- **NCC certificate:** None, A Certificate, B Certificate, C Certificate
- **NSS:** None, Volunteer, Certificate holder
- **Sports level:** None, District, State, National, International, University / Inter-university, Khelo India
- **Sport:** free text with suggestions (Athletics, Football, Cricket, Hockey, Kabaddi, Wrestling, Boxing, Badminton, Chess and others)

---

## SECTION 8 (new): Qualifying Exams

This maps to the backend's existing `exams` list. Each entry has: **Exam** (menu below), **Subject / Paper** (filtered by exam), **Year**, **Result** (Qualified / JRF / Score / Rank), **Valid until**.

### 8.1 Exam

**Teaching and research eligibility**
- UGC NET (NTA): result options are "JRF and Assistant Professor", "Assistant Professor only", or "Ph.D admission only"
- CSIR-UGC NET: JRF or Lectureship (LS)
- ICAR / ASRB NET
- State Eligibility Test (SET / SLET), with state
- GATE
- CTET (Paper I: classes 1 to 5; Paper II: classes 6 to 8)
- State TET (with state)
- JEST (Joint Entrance Screening Test)
- IIT JAM
- ICMR JRF
- DBT-BET (Biotechnology Eligibility Test)
- GPAT (Graduate Pharmacy Aptitude Test)
- NEET-PG
- FMGE (Foreign Medical Graduate Exam)
- AIBE (All India Bar Examination)
- CAT / XAT / MAT / CMAT (management)
- Other (please specify)

### 8.2 Subject / Paper (filtered by exam)

**GATE papers (30)**
Aerospace Engineering (AE), Agricultural Engineering (AG), Architecture and Planning (AR), Biomedical Engineering (BM), Biotechnology (BT), Civil Engineering (CE), Chemical Engineering (CH), Computer Science and IT (CS), Chemistry (CY), Data Science and AI (DA), Electronics and Communication (EC), Electrical Engineering (EE), Environmental Science and Engineering (ES), Ecology and Evolution (EY), Geomatics Engineering (GE), Geology and Geophysics (GG), Instrumentation Engineering (IN), Mathematics (MA), Mechanical Engineering (ME), Mining Engineering (MN), Metallurgical Engineering (MT), Naval Architecture and Marine Engineering (NM), Petroleum Engineering (PE), Physics (PH), Production and Industrial Engineering (PI), Statistics (ST), Textile Engineering and Fibre Science (TF), Engineering Sciences (XE), Humanities and Social Sciences (XH), Life Sciences (XL)

Check this list against the latest GATE brochure each year.

**CSIR-UGC NET subjects (5)**
Chemical Sciences, Earth, Atmospheric, Ocean and Planetary Sciences, Life Sciences, Mathematical Sciences, Physical Sciences

**UGC NET subjects (about 85; the NTA booklet's Appendix II has the official list)**
Economics, Political Science, Philosophy, Psychology, Sociology, History, Anthropology, Commerce, Education, Social Work, Defence and Strategic Studies, Home Science, Public Administration, Population Studies, Music, Management, Maithili, Bengali, Hindi, Kannada, Malayalam, Odia, Punjabi, Sanskrit, Tamil, Telugu, Urdu, Arabic, English, Linguistics, Chinese, Dogri, Nepali, Manipuri, Assamese, Gujarati, Marathi, French, Spanish, Russian, Persian, Rajasthani, German, Japanese, Adult Education / Continuing Education, Physical Education, Arab Culture and Islamic Studies, Indian Culture, Labour Welfare / Personnel Management / Industrial Relations / HRM, Law, Library and Information Science, Buddhist / Jaina / Gandhian / Peace Studies, Comparative Study of Religions, Mass Communication and Journalism, Dance, Museology and Conservation, Archaeology, Criminology, Tribal and Regional Language / Literature, Folk Literature, Comparative Literature, Sanskrit Traditional Subjects, Women Studies, Visual Arts, Geography, Social Medicine and Community Health, Forensic Science, Pali, Kashmiri, Konkani, Computer Science and Applications, Electronic Science, Environmental Sciences, Politics (International Relations), Prakrit, Human Rights and Duties, Tourism Administration and Management, Bodo, Santali, Yoga, Hindu Studies, Indian Knowledge System, Ayurveda Biology, Other

Check this against the current NTA booklet each session; subjects are added often.

**ICAR / ASRB NET:** free text with suggestions (Agronomy, Soil Science, Plant Breeding, Entomology, Plant Pathology, Horticulture, Agricultural Economics, Agricultural Extension, Animal Science, Dairy Science, Fisheries, Agricultural Engineering)

**State TET / CTET:** Paper I, Paper II, both; subject for Paper II (Mathematics and Science / Social Studies / Language)

---

## SECTION 9: Computed Fields

These have no menus; they are calculated and shown read-only:

- Age (from date of birth, as on the ad's cut-off date)
- Age relaxation applicable (using the corrected rules below)
- Total experience (years)
- Highest qualification (from the education list, using `DEGREE_RANK`)

### Corrected age-relaxation rules (DoPT, central government direct recruitment)

| Category | Relaxation |
|---|---|
| SC / ST | 5 years |
| OBC (Non-Creamy Layer) | 3 years |
| EWS | None |
| PwBD (General / EWS) | 10 years |
| PwBD (OBC) | 13 years |
| PwBD (SC / ST) | 15 years |
| Ex-Servicemen | Military service deducted from actual age, then 3 more years |
| Central government employees (3+ years' continuous service), Group C | Up to 40 years (45 for SC / ST) |
| Widows / divorced / judicially separated women, not remarried, Group C | Up to 35 years (40 for SC / ST) |

The ad's own text always wins. Some ads (such as DSSSB, which gives relaxation to contractual staff of the same department) add their own rules, so show the computed value as a guide, not a verdict.

---

## Sources

- University Grants Commission, specified degrees under Section 22 of the UGC Act: https://www.ugc.gov.in/pdfnews/9499660_Specification-of-new-degree.pdf
- RPwD Act 2016, official text: https://indiacode.nic.in/bitstream/123456789/19406/1/rpwd_act_2016.pdf
- Eighth Schedule languages: https://en.wikipedia.org/wiki/Eighth_Schedule_to_the_Constitution_of_India and https://www.constitutionofindia.net/schedules/languages
- AICTE core branches (FAQ for the 2023-24 handbook): https://aicte.gov.in/sites/default/files/FAQ%20APH%202023%20-%2024.pdf
- DGT list of CTS (ITI) trades: https://dgt.gov.in/sites/default/files/2024-02/list_of_cts_trades.pdf
- AISHE all-universities dataset (AIKOSH): https://aikosh.indiaai.gov.in/home/datasets/details/all_universities_as_per_aishe_dashboard.html
- DoPT age-relaxation compilation: https://hwb.gov.in/sites/default/files/2025-06/age_relaxation_goi_orders_20180327.pdf
- SSC category codes and upper age limits: https://SSC.nic.in/Downloads/portal/english/Category-Codes%20upper%20age%20limit.pdf
- GATE 2026 papers and syllabus: https://gate2026.iitg.ac.in/exam-papers-and-syllabus.html
- UGC NET subject list (NTA booklet appendix and secondary summaries): https://ugcnetonline.in/subjects.php
- 7th CPC pay matrix: https://www.gconnect.in/pay-matrix-table-civilian
- Employment News, 21 to 27 November 2026 (uploaded): bio-data proforma wording, PwBD abbreviations, OBC (Delhi) rule, typing speeds, DSSSB contractual relaxation
