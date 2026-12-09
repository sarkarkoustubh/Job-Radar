/**
 * Every pop-up menu of the manual profile form, taken from JOB_RADAR_FIELD_OPTIONS.md (k_dev, version 1.0).
 *
 * A menu is an OptionSource: groups of options. "Other (please specify)" rows from the document are left
 * out on purpose: the menus add that choice themselves (allowOther), so a typed value is kept as free text.
 * `key` is the value the backend understands (degree keys mirror DEGREE_RANK, categories are UR/EWS/OBC/SC/ST);
 * `tag` is the word used for job matching.
 */
import type { MatchMode } from '../types/manualProfile'

export interface Option {
  label: string
  aliases?: string[]
  key?: string
  tag?: string
  /** A short line shown under the option. */
  hint?: string
}

export interface OptionGroup {
  group: string
  options: Option[]
}

export type OptionSource = OptionGroup[]

/** Options from a '|'-separated list (labels may contain commas). */
const opts = (labels: string, extra: Partial<Option> = {}): Option[] =>
  labels
    .split('|')
    .map((l) => l.trim())
    .filter(Boolean)
    .map((label) => ({ label, ...extra }))

const one = (labels: string): OptionSource => [{ group: '', options: opts(labels) }]
const grouped = (groups: Record<string, string>): OptionSource =>
  Object.entries(groups).map(([group, labels]) => ({ group, options: opts(labels) }))

/** The option with this label, searching every group. */
export function findOption(source: OptionSource, label: string | undefined | null): Option | undefined {
  if (!label) return undefined
  for (const g of source) {
    const hit = g.options.find((o) => o.label === label)
    if (hit) return hit
  }
  return undefined
}

export const YES_NO = one('Yes|No')

// ── Section 1: Personal ─────────────────────────────────────────────────────────

export const GENDERS = one('Male|Female|Transgender|Prefer not to say')

const STATES =
  'Andhra Pradesh|Arunachal Pradesh|Assam|Bihar|Chhattisgarh|Goa|Gujarat|Haryana|Himachal Pradesh|Jharkhand|Karnataka|Kerala|Madhya Pradesh|Maharashtra|Manipur|Meghalaya|Mizoram|Nagaland|Odisha|Punjab|Rajasthan|Sikkim|Tamil Nadu|Telangana|Tripura|Uttar Pradesh|Uttarakhand|West Bengal'
const UNION_TERRITORIES =
  'Andaman and Nicobar Islands|Chandigarh|Dadra and Nagar Haveli and Daman and Diu|Delhi (NCT)|Jammu and Kashmir|Ladakh|Lakshadweep|Puducherry'

/** The 28 states and 8 union territories. */
export const STATES_AND_UTS: OptionSource = [
  { group: 'States', options: opts(STATES) },
  { group: 'Union Territories', options: opts(UNION_TERRITORIES) },
]

export const OUTSIDE_INDIA = 'Outside India'
export const CURRENT_LOCATION_STATES: OptionSource = [...STATES_AND_UTS, { group: 'Abroad', options: opts(OUTSIDE_INDIA) }]

const CITIES: Record<string, string> = {
  'Andhra Pradesh': 'Visakhapatnam|Vijayawada|Guntur|Nellore|Kurnool|Tirupati|Rajahmundry|Kakinada|Kadapa|Anantapur|Amaravati|Eluru|Ongole|Srikakulam|Vizianagaram',
  'Arunachal Pradesh': 'Itanagar|Naharlagun|Pasighat|Tawang|Ziro|Bomdila',
  Assam: 'Guwahati|Silchar|Dibrugarh|Jorhat|Nagaon|Tezpur|Tinsukia|Bongaigaon|Dhubri|Diphu',
  Bihar: 'Patna|Gaya|Bhagalpur|Muzaffarpur|Darbhanga|Purnia|Arrah|Begusarai|Katihar|Munger|Chhapra|Hajipur|Sasaram|Bodh Gaya',
  Chhattisgarh: 'Raipur|Bhilai|Bilaspur|Korba|Durg|Rajnandgaon|Jagdalpur|Raigarh|Ambikapur',
  Goa: 'Panaji|Margao|Vasco da Gama|Mapusa|Ponda',
  Gujarat: 'Ahmedabad|Surat|Vadodara|Rajkot|Gandhinagar|Bhavnagar|Jamnagar|Junagadh|Anand|Bharuch|Navsari|Morbi|Mehsana|Vapi|Bhuj',
  Haryana: 'Gurugram|Faridabad|Panipat|Ambala|Hisar|Rohtak|Karnal|Sonipat|Panchkula|Yamunanagar|Kurukshetra|Sirsa|Bhiwani|Rewari',
  'Himachal Pradesh': 'Shimla|Mandi|Solan|Dharamshala|Kullu|Manali|Hamirpur|Una|Bilaspur|Palampur|Chamba',
  Jharkhand: 'Ranchi|Jamshedpur|Dhanbad|Bokaro Steel City|Hazaribagh|Deoghar|Giridih|Ramgarh|Dumka',
  Karnataka: 'Bengaluru|Mysuru|Mangaluru|Hubballi|Dharwad|Belagavi|Kalaburagi|Ballari|Shivamogga|Tumakuru|Davanagere|Udupi|Vijayapura|Hassan|Manipal',
  Kerala: 'Thiruvananthapuram|Kochi|Kozhikode|Thrissur|Kollam|Kannur|Alappuzha|Palakkad|Kottayam|Malappuram|Kasaragod|Pathanamthitta',
  'Madhya Pradesh': 'Bhopal|Indore|Jabalpur|Gwalior|Ujjain|Sagar|Rewa|Satna|Ratlam|Dewas|Katni|Chhindwara|Khandwa|Burhanpur|Mandsaur',
  Maharashtra: 'Mumbai|Pune|Nagpur|Nashik|Thane|Aurangabad (Chhatrapati Sambhajinagar)|Solapur|Kolhapur|Navi Mumbai|Amravati|Nanded|Sangli|Jalgaon|Akola|Latur|Ahmednagar (Ahilyanagar)|Satara|Ratnagiri',
  Manipur: 'Imphal|Thoubal|Bishnupur|Churachandpur|Ukhrul',
  Meghalaya: 'Shillong|Tura|Jowai|Nongpoh',
  Mizoram: 'Aizawl|Lunglei|Champhai|Kolasib',
  Nagaland: 'Kohima|Dimapur|Mokokchung|Tuensang|Wokha|Chumukedima',
  Odisha: 'Bhubaneswar|Cuttack|Rourkela|Berhampur|Sambalpur|Puri|Balasore|Bhadrak|Baripada|Jharsuguda|Angul',
  Punjab: 'Ludhiana|Amritsar|Jalandhar|Patiala|Bathinda|Mohali (SAS Nagar)|Pathankot|Hoshiarpur|Moga|Firozpur|Kapurthala|Sangrur',
  Rajasthan: 'Jaipur|Jodhpur|Udaipur|Kota|Ajmer|Bikaner|Alwar|Bhilwara|Sikar|Bharatpur|Sri Ganganagar|Pali|Tonk|Chittorgarh|Jhunjhunu',
  Sikkim: 'Gangtok|Namchi|Gyalshing|Mangan',
  'Tamil Nadu': 'Chennai|Coimbatore|Madurai|Tiruchirappalli|Salem|Tirunelveli|Tiruppur|Vellore|Erode|Thoothukudi|Thanjavur|Dindigul|Kanchipuram|Hosur|Nagercoil|Karur',
  Telangana: 'Hyderabad|Warangal|Nizamabad|Karimnagar|Khammam|Secunderabad|Mahbubnagar|Nalgonda|Adilabad|Siddipet',
  Tripura: 'Agartala|Udaipur|Dharmanagar|Kailashahar',
  'Uttar Pradesh': 'Lucknow|Kanpur|Ghaziabad|Agra|Varanasi|Meerut|Prayagraj|Noida|Greater Noida|Bareilly|Aligarh|Moradabad|Gorakhpur|Saharanpur|Jhansi|Mathura|Ayodhya|Firozabad|Muzaffarnagar|Rampur|Shahjahanpur',
  Uttarakhand: 'Dehradun|Haridwar|Roorkee|Haldwani|Rudrapur|Rishikesh|Nainital|Kashipur|Almora|Pithoragarh',
  'West Bengal': 'Kolkata|Howrah|Durgapur|Asansol|Siliguri|Kharagpur|Bardhaman|Malda|Haldia|Krishnanagar|Barasat|Darjeeling|Jalpaiguri|Bolpur',
  'Andaman and Nicobar Islands': 'Sri Vijaya Puram (Port Blair)|Car Nicobar|Diglipur',
  Chandigarh: 'Chandigarh',
  'Dadra and Nagar Haveli and Daman and Diu': 'Silvassa|Daman|Diu',
  'Delhi (NCT)': 'New Delhi|Delhi (North / South / East / West / Central)|Dwarka|Rohini',
  'Jammu and Kashmir': 'Srinagar|Jammu|Anantnag|Baramulla|Udhampur|Kathua|Sopore',
  Ladakh: 'Leh|Kargil',
  Lakshadweep: 'Kavaratti|Agatti|Minicoy',
  Puducherry: 'Puducherry|Karaikal|Mahe|Yanam',
}

/** Main cities of the chosen state; with no state (or outside India), no list: the user types the city. */
export function citiesFor(state: string): OptionSource {
  const list = CITIES[state]
  return list ? [{ group: state, options: opts(list) }] : []
}

export const RELOCATE = one(
  'Yes, anywhere in India|Yes, only within my state|Yes, only to the states I choose|No',
)

// ── Section 2: Education ────────────────────────────────────────────────────────

export const LEVEL_10TH = '10th / Matriculation / SSC'
export const LEVEL_12TH = '12th / Intermediate / HSC / 10+2'
const LEVEL_ITI = 'ITI (Industrial Training Institute)'
const LEVEL_DIPLOMA = 'Diploma / Polytechnic'
const LEVEL_BACHELOR = "Bachelor's Degree (Graduation)"
const LEVEL_PG_DIPLOMA = 'Postgraduate Diploma (PG Diploma)'
const LEVEL_MASTER = "Master's Degree (Post-Graduation)"
const LEVEL_MPHIL = 'M.Phil'
const LEVEL_PHD = 'Ph.D / Doctorate'
const LEVEL_POSTDOC = 'Post-Doctoral Fellowship'
const LEVEL_PROFESSIONAL = 'Professional Qualification (CA / CS / CMA and similar)'

export const QUALIFICATION_LEVELS: OptionSource = [
  {
    group: '',
    options: [
      { label: LEVEL_10TH, key: '10th', aliases: ['matric', 'matriculation', 'ssc', 'sslc', 'secondary'] },
      { label: LEVEL_12TH, key: '12th', aliases: ['intermediate', 'hsc', 'puc', 'senior secondary', 'plus two'] },
      { label: LEVEL_ITI, key: 'ITI', aliases: ['ncvt', 'scvt', 'trade'] },
      { label: LEVEL_DIPLOMA, key: 'Diploma', aliases: ['polytechnic'] },
      { label: LEVEL_BACHELOR, key: "Bachelor's", aliases: ['graduation', 'ug', 'undergraduate', 'degree'] },
      { label: LEVEL_PG_DIPLOMA, key: "Bachelor's", hint: 'Counts as graduation level unless the advertisement says otherwise', aliases: ['pgd', 'pgdm', 'pgdca'] },
      { label: LEVEL_MASTER, key: "Master's", aliases: ['pg', 'postgraduate', 'masters'] },
      { label: LEVEL_MPHIL, key: "Master's" },
      { label: LEVEL_PHD, key: 'Ph.D.', aliases: ['phd', 'doctorate'] },
      { label: LEVEL_POSTDOC, key: 'Ph.D.', aliases: ['postdoc', 'pdf'] },
      { label: LEVEL_PROFESSIONAL, aliases: ['ca', 'cs', 'cma', 'icai', 'icsi'] },
    ],
  },
]

/** "Label → key" lines; a line without a key gets `fallback`. Aliases follow " ~ ", comma-separated. */
function degrees(lines: string, fallback?: string): Option[] {
  return lines
    .split('\n')
    .map((l) => l.trim())
    .filter(Boolean)
    .map((line) => {
      const [main, aliasPart] = line.split(' ~ ')
      const [label, key] = main.split(' → ').map((s) => s.trim())
      const option: Option = { label }
      const k = key ?? fallback
      if (k) option.key = k
      if (aliasPart) option.aliases = aliasPart.split(',').map((a) => a.trim())
      return option
    })
}

export const DEGREES_BY_LEVEL: Record<string, OptionSource> = {
  [LEVEL_10TH]: [
    {
      group: '',
      options: degrees(`
        Secondary School Certificate (10th) → 10th ~ Matric, Matriculation, SSC, SSLC, HSLC
        8th Pass (for posts that only need 8th)
      `),
    },
  ],
  [LEVEL_12TH]: [
    { group: '', options: degrees('Higher Secondary (12th) → 12th ~ Intermediate, HSC, PUC, 10+2, Senior Secondary') },
  ],
  [LEVEL_ITI]: [
    {
      group: '',
      options: degrees(`
        ITI Certificate, NCVT (National Trade Certificate)
        ITI Certificate, SCVT (State Trade Certificate)
        National Apprenticeship Certificate (NAC)
      `, 'ITI'),
    },
  ],
  [LEVEL_DIPLOMA]: [
    {
      group: '',
      options: degrees(`
        Diploma in Engineering / Polytechnic Diploma
        Diploma in Pharmacy (D.Pharm)
        Diploma in Elementary Education (D.El.Ed) / JBT / D.Ed
        General Nursing and Midwifery (GNM)
        Auxiliary Nurse Midwife (ANM)
        Diploma in Medical Laboratory Technology (DMLT)
        Diploma in Computer Applications (DCA)
        Advanced Diploma in Computer Applications (ADCA)
        Diploma in Hotel Management
        Diploma in Architecture
        Diploma in Fashion / Interior Design
        Diploma in Agriculture
        Diploma in Library Science
        Diploma in Physiotherapy / Radiology / X-Ray / OT Technician
      `, 'Diploma'),
    },
  ],
  [LEVEL_BACHELOR]: [
    {
      group: 'General',
      options: degrees(`
        B.A (Bachelor of Arts) → B.A.
        B.A (Honours) → B.A.
        B.Sc (Bachelor of Science) → B.Sc.
        B.Sc (Honours) → B.Sc.
        B.S / BS (4-year Bachelor of Science) → B.Sc.
        B.Com (Bachelor of Commerce) → B.Com.
        B.Com (Honours) → B.Com.
        BBA (Bachelor of Business Administration) → BBA
        BBM (Bachelor of Business Management) → BBA
        BMS (Bachelor of Management Studies) → BBA
        BCA (Bachelor of Computer Applications) → BCA
        B.Voc (Bachelor of Vocation)
        BSW (Bachelor of Social Work)
        B.Lib.I.Sc (Bachelor of Library and Information Science)
        BJMC (Bachelor of Journalism and Mass Communication)
        BFA (Bachelor of Fine Arts)
        BPA (Bachelor of Performing Arts)
        B.Des (Bachelor of Design)
        BHM / BHMCT (Bachelor of Hotel Management and Catering Technology)
        B.Sc Hospitality and Hotel Administration → B.Sc.
        BTTM (Bachelor of Tourism and Travel Management)
        B.P.Ed (Bachelor of Physical Education)
        B.Ed (Bachelor of Education)
        B.A B.Ed / B.Sc B.Ed (Integrated)
        B.El.Ed (Bachelor of Elementary Education)
      `, "Bachelor's"),
    },
    {
      group: 'Engineering and Technology',
      options: degrees(`
        B.Tech (Bachelor of Technology) → B.E./B.Tech.
        B.E (Bachelor of Engineering) → B.E./B.Tech.
        B.Arch (Bachelor of Architecture)
        B.Plan (Bachelor of Planning)
        AMIE (Associate Member of the Institution of Engineers), Section A and B → B.E./B.Tech.
        Graduate IETE (AMIETE) → B.E./B.Tech.
        B.Sc (Engineering) → B.E./B.Tech.
        B.Tech (Lateral Entry) → B.E./B.Tech.
      `, "Bachelor's"),
    },
    {
      group: 'Medical and Health',
      options: degrees(`
        MBBS (Bachelor of Medicine and Bachelor of Surgery)
        BDS (Bachelor of Dental Surgery)
        BAMS (Bachelor of Ayurvedic Medicine and Surgery)
        BHMS (Bachelor of Homoeopathic Medicine and Surgery)
        BUMS (Bachelor of Unani Medicine and Surgery)
        BSMS (Bachelor of Siddha Medicine and Surgery)
        BNYS (Bachelor of Naturopathy and Yogic Sciences)
        BVSc and AH (Bachelor of Veterinary Science and Animal Husbandry)
        B.Pharm (Bachelor of Pharmacy)
        Pharm.D (Doctor of Pharmacy)
        B.Sc Nursing → B.Sc.
        Post Basic B.Sc Nursing → B.Sc.
        BPT (Bachelor of Physiotherapy)
        BOT (Bachelor of Occupational Therapy)
        BASLP (Bachelor of Audiology and Speech-Language Pathology)
        B.Optom (Bachelor of Optometry)
        BMLT (Bachelor of Medical Laboratory Technology)
        B.Sc Medical Lab Technology / Radiology / Anaesthesia / OT / Dialysis / Cardiac Technology → B.Sc.
        BPH (Bachelor of Public Health)
        B.Sc Clinical Psychology → B.Sc.
        B.Sc Nutrition and Dietetics → B.Sc.
      `, "Bachelor's"),
    },
    {
      group: 'Law',
      options: degrees(`
        LL.B (3-year)
        B.A LL.B (5-year integrated)
        BBA LL.B
        B.Com LL.B
        B.Sc LL.B
      `, 'LL.B.'),
    },
    {
      group: 'Agriculture and Allied',
      options: degrees(`
        B.Sc Agriculture → B.Sc.
        B.Sc Horticulture → B.Sc.
        B.Sc Forestry → B.Sc.
        B.F.Sc (Bachelor of Fisheries Science) → B.Sc.
        B.Tech Agricultural Engineering → B.E./B.Tech.
        B.Tech Dairy Technology → B.E./B.Tech.
        B.Tech Food Technology → B.E./B.Tech.
        B.Sc Community Science / Home Science → B.Sc.
        B.Sc Sericulture → B.Sc.
      `),
    },
  ],
  [LEVEL_PG_DIPLOMA]: [
    {
      group: '',
      options: degrees(`
        PGDM (Post Graduate Diploma in Management) → MBA
        PGDCA (Post Graduate Diploma in Computer Applications)
        PG Diploma in Translation (Hindi-English)
        PG Diploma in Journalism / Mass Communication
        PG Diploma in Human Resource Management / Personnel Management
        PG Diploma in Business Management
        PG Diploma in Guidance and Counselling
        PGDHM (Hospital Management)
      `, "Bachelor's"),
    },
  ],
  [LEVEL_MASTER]: [
    {
      group: 'General',
      options: degrees(`
        M.A (Master of Arts) → M.A.
        M.Sc (Master of Science) → M.Sc.
        M.S (Master of Science, research) → M.Sc.
        M.Com (Master of Commerce) → M.Com.
        MBA (Master of Business Administration) → MBA
        Executive MBA → MBA
        MCA (Master of Computer Applications) → MCA
        MSW (Master of Social Work)
        M.Lib.I.Sc (Master of Library and Information Science)
        MJMC (Master of Journalism and Mass Communication)
        MFA (Master of Fine Arts)
        MPA (Master of Performing Arts)
        M.Des (Master of Design)
        M.Ed (Master of Education)
        M.P.Ed (Master of Physical Education)
        M.Voc (Master of Vocation)
        MHM (Master of Hotel Management)
        MTTM (Master of Tourism and Travel Management)
        M.Stat (Master of Statistics) → M.Sc.
      `, "Master's"),
    },
    {
      group: 'Engineering and Technology',
      options: degrees(`
        M.Tech (Master of Technology) → M.E./M.Tech.
        M.E (Master of Engineering) → M.E./M.Tech.
        M.S (Engineering, by research) → M.E./M.Tech.
        M.Arch (Master of Architecture)
        M.Plan (Master of Planning)
      `, "Master's"),
    },
    {
      group: 'Medical and Health',
      options: degrees(`
        MD (Doctor of Medicine, postgraduate)
        MS (Master of Surgery)
        DNB (Diplomate of National Board)
        MDS (Master of Dental Surgery)
        MD / MS (Ayurveda, Homoeopathy, Unani or Siddha)
        MVSc (Master of Veterinary Science)
        M.Pharm (Master of Pharmacy)
        M.Sc Nursing → M.Sc.
        MPT (Master of Physiotherapy)
        MOT (Master of Occupational Therapy)
        MASLP (Master of Audiology and Speech-Language Pathology)
        MPH (Master of Public Health)
        M.Optom (Master of Optometry)
        M.Sc Medical Lab Technology / Clinical Research → M.Sc.
        DM / M.Ch (super-specialty)
      `, "Master's"),
    },
    { group: 'Law', options: degrees("LL.M (Master of Laws) → Master's") },
    {
      group: 'Agriculture',
      options: degrees(`
        M.Sc (Agriculture) → M.Sc.
        M.Sc (Horticulture) → M.Sc.
        M.F.Sc (Master of Fisheries Science) → M.Sc.
        M.Tech Agricultural Engineering / Dairy Technology / Food Technology → M.E./M.Tech.
      `),
    },
  ],
  [LEVEL_MPHIL]: [{ group: '', options: degrees("M.Phil (Master of Philosophy) → Master's") }],
  [LEVEL_PHD]: [
    {
      group: '',
      options: degrees(`
        Ph.D ~ PhD, Doctorate
        Ph.D (Integrated: M.Sc + Ph.D, or M.Tech + Ph.D)
        D.Phil
        D.Sc / D.Litt / LL.D (higher doctorate)
      `, 'Ph.D.'),
    },
  ],
  [LEVEL_POSTDOC]: [{ group: '', options: degrees('Post-Doctoral Fellowship → Ph.D. ~ Postdoc, PDF') }],
  [LEVEL_PROFESSIONAL]: [
    {
      group: '',
      options: degrees(`
        CA (Chartered Accountant, ICAI): Final
        CA (Chartered Accountant, ICAI): Intermediate
        CA (Chartered Accountant, ICAI): Foundation
        CS (Company Secretary, ICSI): Professional
        CS (Company Secretary, ICSI): Executive
        CMA (Cost and Management Accountant, ICMAI): Final
        CMA (Cost and Management Accountant, ICMAI): Intermediate
        CFA (Chartered Financial Analyst)
        Actuary (IAI)
        Associate of the Institute of Chartered Accountants (ACA)
        Associate of the Institute of Cost Accountants (ACMA)
      `),
    },
  ],
}

export const BOARDS = grouped({
  'National boards':
    'CBSE (Central Board of Secondary Education)|CISCE (ICSE for 10th / ISC for 12th)|NIOS (National Institute of Open Schooling)|IB (International Baccalaureate)|Cambridge International (IGCSE / A Levels)',
  'State boards':
    'Andhra Pradesh: BSEAP (10th), BIEAP (12th)|Assam: SEBA (10th), AHSEC (12th)|Bihar: BSEB|Chhattisgarh: CGBSE|Goa: GBSHSE|Gujarat: GSEB|Haryana: HBSE (BSEH)|Himachal Pradesh: HPBOSE|Jammu and Kashmir: JKBOSE|Jharkhand: JAC|Karnataka: KSEAB (KSEEB for 10th, PUE for 12th)|Kerala: Kerala Pareeksha Bhavan (10th), DHSE (12th)|Madhya Pradesh: MPBSE|Maharashtra: MSBSHSE|Manipur: BOSEM (10th), COHSEM (12th)|Meghalaya: MBOSE|Mizoram: MBSE|Nagaland: NBSE|Odisha: BSE Odisha (10th), CHSE (12th)|Punjab: PSEB|Rajasthan: RBSE (BSER)|Tamil Nadu: TNBSE / DGE Tamil Nadu|Telangana: BSETS (10th), TSBIE (12th)|Tripura: TBSE|Uttar Pradesh: UPMSP|Uttarakhand: UBSE|West Bengal: WBBSE (10th), WBCHSE (12th)|State Madrasa Board (any state)|State Sanskrit Board (any state)|State Open School (any state)',
})

const STREAMS = {
  school: 'Science (PCM: Physics, Chemistry, Mathematics)|Science (PCB: Physics, Chemistry, Biology)|Science (PCMB)|Commerce (with Mathematics)|Commerce (without Mathematics)|Arts / Humanities|Vocational|Agriculture|Home Science|Fine Arts',
  engineering:
    'Aeronautical Engineering|Aerospace Engineering|Agricultural Engineering|Apparel Technology|Applied Electronics and Instrumentation|Architecture|Artificial Intelligence and Data Science|Artificial Intelligence and Machine Learning|Automation and Robotics|Automobile Engineering|Biochemical Engineering|Bioinformatics|Biomedical Engineering|Biotechnology|Ceramic Engineering|Chemical Engineering|Civil Engineering|Computer Engineering|Computer Science and Engineering (CSE)|CSE (Artificial Intelligence)|CSE (AI and ML)|CSE (Data Science)|CSE (Cyber Security)|CSE (Internet of Things)|CSE (Blockchain)|Computer Science and Business Systems|Construction Technology / Construction Management|Dairy Technology|Electrical Engineering|Electrical and Electronics Engineering (EEE)|Electronics Engineering|Electronics and Communication Engineering (ECE)|Electronics and Telecommunication Engineering (ETC / ExTC)|Electronics and Instrumentation Engineering (EIE)|Electronics and Computer Engineering|VLSI Design|Energy Engineering|Engineering Physics|Environmental Engineering|Fire Technology and Safety Engineering|Food Technology|Footwear Technology|Geoinformatics|Geotechnical Engineering|Industrial Engineering|Industrial and Production Engineering|Information Technology (IT)|Instrumentation and Control Engineering|Leather Technology|Manufacturing Engineering|Marine Engineering|Materials Science and Engineering|Mathematics and Computing|Mechanical Engineering|Mechatronics Engineering|Metallurgical Engineering / Metallurgy|Metallurgical and Materials Engineering|Mining Engineering|Mining Machinery Engineering|Naval Architecture and Ocean Engineering|Nanotechnology|Nuclear Engineering|Ocean Engineering|Petroleum Engineering|Petrochemical Engineering|Pharmaceutical Engineering|Plastic Engineering / Polymer Engineering|Power Engineering|Printing Technology|Production Engineering|Renewable Energy Engineering|Robotics Engineering|Rubber Technology|Safety and Fire Engineering|Structural Engineering (M.Tech)|Surveying|Telecommunication Engineering|Textile Engineering / Textile Technology|Transportation Engineering (M.Tech)|Water Resources Engineering (M.Tech)|Thermal Engineering (M.Tech)|Power Systems (M.Tech)|Communication Systems (M.Tech)',
  sciences:
    'Agriculture|Anthropology|Applied Physics|Applied Chemistry|Applied Mathematics|Astrophysics / Astronomy|Atmospheric Science|Biochemistry|Bioinformatics|Biology|Biophysics|Biostatistics|Biotechnology|Botany|Chemistry|Clinical Research|Computer Science|Data Science|Earth Sciences|Ecology|Electronics|Environmental Science|Food Science and Technology|Forensic Science|Forestry|Genetics|Geography|Geology|Geophysics|Home Science / Community Science|Horticulture|Immunology|Industrial Chemistry|Information Technology|Life Sciences|Marine Biology / Marine Sciences|Mathematics|Mathematical Sciences|Medical Physics|Meteorology|Microbiology|Molecular Biology|Nanoscience|Neuroscience|Nutrition and Dietetics|Oceanography|Organic Chemistry / Inorganic Chemistry / Physical Chemistry / Analytical Chemistry|Pharmacology|Physical Sciences|Physics|Plant Science|Polymer Science|Psychology|Remote Sensing and GIS|Seed Technology|Sericulture|Statistics|Textile Science|Toxicology|Virology|Wildlife Science|Zoology',
  arts:
    "Adult Education|Ancient Indian History, Culture and Archaeology|Anthropology|Arabic|Archaeology|Assamese|Bengali|Buddhist Studies|Comparative Literature|Criminology|Defence and Strategic Studies|Development Studies|Disaster Management|Dogri|Economics|Education|English|English Literature|Ethics / Philosophy|Folk Literature|French|Gandhian Studies|Gender / Women's Studies|Geography|German|Gujarati|Hindi|History|Human Rights|Indian Culture|Indian Knowledge Systems|International Relations|Islamic Studies|Japanese|Journalism and Mass Communication|Kannada|Kashmiri|Konkani|Labour Welfare / Personnel Management|Library and Information Science|Linguistics|Maithili|Malayalam|Manipuri|Marathi|Music|Nepali|Odia|Pali|Performing Arts (Dance, Drama, Theatre)|Persian|Philosophy|Physical Education|Political Science|Population Studies|Prakrit|Psychology|Public Administration|Punjabi|Rajasthani|Rural Development|Russian|Sanskrit|Santali|Sindhi|Social Work|Sociology|Spanish|Tamil|Telugu|Tourism Administration and Management|Tribal and Regional Languages / Literature|Urdu|Visual Arts (Drawing, Painting, Sculpture, Applied Art)|Yoga",
  commerce:
    'Accounting and Finance|Accountancy|Banking and Insurance|Business Administration|Business Analytics|Business Economics|Commerce (General)|Corporate Secretaryship|Cost Accounting|E-Commerce|Entrepreneurship|Finance|Financial Markets|Healthcare / Hospital Management|Human Resource Management (HRM)|Information Systems Management|International Business|Logistics and Supply Chain Management|Marketing|Operations Management|Personnel Management and Industrial Relations|Public Policy|Retail Management|Rural Management|Taxation|Tourism and Hospitality Management|Agri-Business Management',
  computer:
    'Computer Applications (General)|Cloud Computing|Cyber Security|Data Analytics|Data Science|Artificial Intelligence and Machine Learning|Software Engineering|Web and Mobile Development',
  medical:
    'Anaesthesiology|Anatomy|Biochemistry|Community Medicine / Preventive and Social Medicine|Dermatology, Venereology and Leprosy|Emergency Medicine|Family Medicine|Forensic Medicine|General Medicine|General Surgery|Hospital Administration|Microbiology|Obstetrics and Gynaecology|Ophthalmology|Orthopaedics|Otorhinolaryngology (ENT)|Paediatrics|Pathology|Pharmacology|Physiology|Physical Medicine and Rehabilitation|Psychiatry|Radiodiagnosis / Radiology|Radiation Oncology|Respiratory Medicine|Sports Medicine|Transfusion Medicine|Cardiology (DM)|Neurology (DM)|Nephrology (DM)|Gastroenterology (DM)|Oncology (DM)|Neurosurgery (M.Ch)|Plastic Surgery (M.Ch)|Urology (M.Ch)|Cardiothoracic Surgery (M.Ch)|Paediatric Surgery (M.Ch)|Orthodontics|Prosthodontics|Periodontics|Endodontics|Oral Surgery|Oral Pathology|Pedodontics|Public Health Dentistry|Kayachikitsa|Panchakarma|Shalya Tantra|Dravyaguna|Materia Medica|Practice of Medicine|Repertory|Case Taking|Medical-Surgical Nursing|Community Health Nursing|Obstetric and Gynaecological Nursing|Paediatric Nursing|Psychiatric / Mental Health Nursing|Pharmaceutics|Pharmaceutical Chemistry|Pharmacognosy|Pharmaceutical Analysis|Quality Assurance|Regulatory Affairs',
  law: 'Constitutional Law|Corporate / Business Law|Criminal Law|Environmental Law|Human Rights Law|Intellectual Property Law|International Law|Labour Law|Taxation Law|Cyber Law|Family Law',
  education:
    'English|Hindi|Sanskrit|Urdu|Regional language|Mathematics|Physical Science|Biological Science|Social Science|Commerce|Computer Science|Special Education (Hearing Impairment)|Special Education (Visual Impairment)|Special Education (Intellectual Disability)|Special Education (Learning Disability)',
  itiEngineering:
    'Architectural Assistant|Attendant Operator (Chemical Plant)|Basic Cosmetology|Carpenter|Civil Engineer Assistant|COPA (Computer Operator and Programming Assistant)|Draughtsman (Civil)|Draughtsman (Mechanical)|Electrician|Electronics Mechanic|Electroplater|Fitter|Foundryman|Information and Communication Technology System Maintenance|Instrument Mechanic|Instrument Mechanic (Chemical Plant)|Laboratory Assistant (Chemical Plant)|Lift and Escalator Mechanic|Machinist|Machinist (Grinder)|Maintenance Mechanic (Chemical Plant)|Marine Engine Fitter|Mason (Building Constructor)|Mechanic (Agricultural Machinery)|Mechanic (Auto Electrical and Electronics)|Mechanic (Diesel)|Mechanic (Motor Vehicle)|Mechanic (Refrigeration and Air Conditioning)|Mechanic (Tractor)|Mechanic Electric Vehicle|Mechanic Mechatronics|Mechanic Medical Electronics|Painter (General)|Plumber|Pump Operator cum Mechanic|Radiology Technician|Sheet Metal Worker|Solar Technician (Electrical)|Surveyor|Tool and Die Maker (Dies and Moulds)|Tool and Die Maker (Press Tools, Jigs and Fixtures)|Turner|Welder|Welder (Gas and Electric)|Wireman|Drone Technician|Technician Mechatronics|Internet of Things Technician|Fiber-to-the-Home Technician',
  itiOther:
    'Baker and Confectioner|Craftsman Food Production (General)|Cutting and Sewing|Data Entry Operator|Desktop Publishing Operator|Dress Making|Driver cum Mechanic (Light Motor Vehicle)|Fashion Design and Technology|Fire Technology and Industrial Safety Management|Fruits and Vegetables Processing|Hair and Skin Care|Health Sanitary Inspector|Hospital Housekeeping|Library and Information Science|Office Assistant cum Computer Operator|Secretarial Practice (English)|Sewing Technology|Stenographer and Secretarial Assistant (English)|Stenographer and Secretarial Assistant (Hindi)|Surface Ornamentation Techniques (Embroidery)|Travel and Tour Assistant|Front Office Assistant|Multimedia, Animation and Special Effects',
}

const STREAM_GROUPS: Record<keyof typeof STREAMS, OptionGroup> = {
  school: { group: '12th streams', options: opts(STREAMS.school) },
  engineering: { group: 'Engineering and technology', options: opts(STREAMS.engineering) },
  sciences: { group: 'Sciences', options: opts(STREAMS.sciences) },
  arts: { group: 'Arts, humanities and social sciences', options: opts(STREAMS.arts) },
  commerce: { group: 'Commerce and management', options: opts(STREAMS.commerce) },
  computer: { group: 'Computer applications', options: opts(STREAMS.computer) },
  medical: { group: 'Medical and health', options: opts(STREAMS.medical) },
  law: { group: 'Law (LL.M)', options: opts(STREAMS.law) },
  education: { group: 'Education (B.Ed, M.Ed): teaching subjects', options: opts(STREAMS.education) },
  itiEngineering: { group: 'ITI trades: engineering', options: opts(STREAMS.itiEngineering) },
  itiOther: { group: 'ITI trades: non-engineering', options: opts(STREAMS.itiOther) },
}

/** Which stream groups fit a degree, best first. */
function streamKindsFor(level: string, degree: string): (keyof typeof STREAMS)[] {
  const d = degree.toLowerCase()
  const has = (...words: string[]) => words.some((w) => d.includes(w))
  if (level === LEVEL_12TH) return ['school']
  if (level === LEVEL_ITI) return ['itiEngineering', 'itiOther']
  if (has('b.ed', 'm.ed', 'd.el.ed', 'b.el.ed', 'jbt')) return ['education', 'arts', 'sciences']
  if (has('ll.', 'law')) return ['law', 'arts']
  if (has('tech', 'b.e ', 'm.e ', 'engineer', 'amie', 'iete', 'polytechnic', 'arch', 'plan')) return ['engineering', 'sciences']
  if (has('bca', 'mca', 'pgdca', 'computer appl', 'dca')) return ['computer', 'engineering']
  if (has('com', 'bba', 'bbm', 'bms', 'mba', 'pgdm', 'business', 'management')) return ['commerce', 'arts']
  if (has('mbbs', 'md ', 'ms ', 'md (', 'ms (', 'dnb', 'mds', 'bds', 'nursing', 'pharm', 'bams', 'bhms', 'dm /', 'physio', 'medical', 'gnm', 'anm')) return ['medical', 'sciences']
  if (has('b.sc', 'm.sc', 'b.s ', 'm.s ', 'bs ', 'science', 'agri', 'horti', 'forestry', 'fisheries', 'stat')) return ['sciences', 'engineering']
  if (has('b.a', 'm.a', 'arts', 'bsw', 'msw', 'journalism', 'lib', 'fine', 'performing')) return ['arts', 'sciences']
  if (level === LEVEL_DIPLOMA) return ['engineering', 'medical', 'computer']
  if (level === LEVEL_PHD || level === LEVEL_POSTDOC || level === LEVEL_MPHIL) return ['sciences', 'arts', 'engineering']
  return []
}

/** The subject groups for this level and degree, with the best-fitting groups first; search still covers all. */
export function streamGroupsFor(level: string, degree: string): OptionSource {
  const first = streamKindsFor(level, degree)
  const rest = (Object.keys(STREAM_GROUPS) as (keyof typeof STREAMS)[]).filter(
    (k) => !first.includes(k) && (level === LEVEL_12TH ? false : k !== 'school'),
  )
  return [...first, ...rest].map((k) => STREAM_GROUPS[k])
}

/** Pinned to the top of the institute search; anything else is typed in. */
export const INSTITUTES: OptionSource = [
  {
    group: 'Indian Institutes of Technology',
    options: opts(
      'Bombay|Delhi|Madras|Kanpur|Kharagpur|Roorkee|Guwahati|Hyderabad|Indore|BHU Varanasi|ISM Dhanbad|Gandhinagar|Ropar|Patna|Bhubaneswar|Mandi|Jodhpur|Tirupati|Palakkad|Jammu|Dharwad|Bhilai|Goa',
    ).map((o) => ({ label: `IIT ${o.label}`, aliases: ['indian institute of technology'] })),
  },
  {
    group: 'National Institutes of Technology',
    options: opts(
      'Agartala|Allahabad (MNNIT)|Andhra Pradesh|Arunachal Pradesh|Bhopal (MANIT)|Calicut|Delhi|Durgapur|Goa|Hamirpur|Jaipur (MNIT)|Jalandhar|Jamshedpur|Karnataka (Surathkal)|Kurukshetra|Manipur|Meghalaya|Mizoram|Nagaland|Nagpur (VNIT)|Patna|Puducherry|Raipur|Rourkela|Sikkim|Silchar|Srinagar|Surat (SVNIT)|Tiruchirappalli|Uttarakhand|Warangal',
    ).map((o) => ({ label: `NIT ${o.label}`, aliases: ['national institute of technology'] })),
  },
  {
    group: 'IISER and IISc',
    options: [
      ...opts('Pune|Kolkata|Mohali|Bhopal|Thiruvananthapuram|Tirupati|Berhampur').map((o) => ({
        label: `IISER ${o.label}`,
        aliases: ['indian institute of science education and research'],
      })),
      { label: 'IISc Bengaluru', aliases: ['indian institute of science', 'bangalore'] },
    ],
  },
  {
    group: 'AIIMS',
    options: opts(
      'New Delhi|Bhopal|Bhubaneswar|Jodhpur|Patna|Raipur|Rishikesh|Bathinda|Bibinagar|Bilaspur|Deoghar|Gorakhpur|Guwahati|Kalyani|Madurai|Mangalagiri|Nagpur|Rae Bareli|Rajkot|Vijaypur Jammu|Awantipora|Darbhanga|Rewari',
    ).map((o) => ({ label: `AIIMS ${o.label}`, aliases: ['all india institute of medical sciences'] })),
  },
  {
    group: 'Central universities',
    options: [
      { label: 'University of Delhi', aliases: ['du', 'delhi university'] },
      { label: 'Jawaharlal Nehru University (JNU)', aliases: ['jnu'] },
      { label: 'Jamia Millia Islamia', aliases: ['jmi'] },
      { label: 'Banaras Hindu University (BHU)', aliases: ['bhu'] },
      { label: 'Aligarh Muslim University (AMU)', aliases: ['amu'] },
      { label: 'University of Hyderabad', aliases: ['uoh', 'hcu'] },
      { label: 'Visva-Bharati', aliases: ['santiniketan'] },
      { label: 'Pondicherry University' },
    ],
  },
]

export const INSTITUTE_CATEGORIES = one(
  'Central University|State University (Government)|State Private University|Deemed-to-be University (Government)|Deemed-to-be University (Private)|Institute of National Importance (IIT, NIT, IIM, AIIMS, IISER, IIIT and similar)|Government College (affiliated to a university)|Government-Aided College|Private College (affiliated to a university)|Autonomous College|Open University / Distance Education Centre|Foreign University|Polytechnic (Government / Private)|ITI (Government / Private)|School (for 10th and 12th)',
)

export const STUDY_MODES = one(
  'Regular / Full-time|Part-time|Distance / Correspondence|Open University (ODL)|Online (UGC-approved online degree)|Sandwich / Integrated with work',
)

export const RESULT_COMPLETED = 'Completed (result declared)'
export const RESULT_STATUSES = one(
  `${RESULT_COMPLETED}|Final year / final semester appearing|Result awaited|Currently pursuing (not final year)`,
)

export const SCALE_PERCENT = 'Percentage (out of 100)'
export const SCALE_DIVISION = 'Grade / Division only'
/** `key` is the maximum of the scale. */
export const MARKS_SCALES: OptionSource = [
  {
    group: '',
    options: [
      { label: SCALE_PERCENT, key: '100', aliases: ['percent', '%'] },
      { label: 'CGPA out of 10', key: '10', aliases: ['cgpa', 'sgpa', 'gpa'] },
      { label: 'CGPA out of 4', key: '4', aliases: ['gpa'] },
      { label: 'CGPA out of 7 (some agricultural universities)', key: '7', aliases: ['ogpa'] },
      { label: 'CGPA / OGPA out of 5', key: '5' },
      { label: SCALE_DIVISION, aliases: ['division', 'grade'] },
    ],
  },
]

export const DIVISIONS = one('First Division with Distinction|First Division|Second Division|Third Division|Pass')

export const SPECIALISATIONS = grouped({
  'Computer science / IT':
    'Artificial Intelligence|Machine Learning|Data Science|Cyber Security|Cloud Computing|Internet of Things|Blockchain|Computer Networks|Software Engineering|Computer Vision|Natural Language Processing|Big Data|Embedded Systems|Quantum Computing',
  'Electrical / Electronics':
    'Power Systems|Power Electronics|Control Systems|VLSI|Embedded Systems|Signal Processing|Communication Systems|Microwave Engineering|Renewable Energy|Instrumentation',
  Mechanical:
    'Thermal Engineering|Design Engineering|Manufacturing|Production|CAD/CAM|Robotics|Automobile|Fluid Mechanics|Industrial Engineering|Energy Systems',
  Civil: 'Structural|Geotechnical|Transportation|Environmental|Water Resources|Construction Management|Surveying|Remote Sensing',
  'Chemical / process':
    'Process Engineering|Petroleum Refining|Petrochemicals|Polymer|Carbon Capture (CCUS)|Green Hydrogen|Coal Gasification',
  Physics: 'Condensed Matter|Nuclear|Particle|Astrophysics|Optics / Photonics|Quantum|Electronics|Plasma',
  Chemistry: 'Organic|Inorganic|Physical|Analytical|Medicinal|Polymer|Environmental',
  'Life sciences': 'Genetics|Microbiology|Molecular Biology|Biotechnology|Immunology|Ecology|Plant Pathology|Entomology',
  'Mathematics / Statistics':
    'Pure Mathematics|Applied Mathematics|Operations Research|Actuarial Science|Biostatistics|Econometrics',
  'Commerce / management': 'Finance|Marketing|HR|Operations|Business Analytics|International Business|Banking',
  Agriculture:
    'Agronomy|Soil Science|Plant Breeding and Genetics|Entomology|Plant Pathology|Horticulture|Agricultural Economics|Agricultural Extension|Animal Science|Dairy Science|Fisheries',
})

// ── Section 3: Work experience ──────────────────────────────────────────────────

export const EXPERIENCE_STATUS_EXPERIENCED = 'Experienced'
export const EXPERIENCE_STATUSES = one(
  `Fresher (no work experience)|${EXPERIENCE_STATUS_EXPERIENCED}|Currently a student|Internship experience only`,
)

/** Comma-separated groups (titles here contain no commas). */
const commaGroups = (groups: Record<string, string>): OptionSource =>
  Object.entries(groups).map(([group, list]) => ({ group, options: opts(list.split(',').join('|')) }))

export const JOB_TITLES = commaGroups({
  'Government: clerical and support':
    'Multi-Tasking Staff (MTS), Peon / Office Attendant, Lower Division Clerk (LDC), Upper Division Clerk (UDC), Junior Assistant, Senior Assistant, Assistant, Assistant Section Officer (ASO), Section Officer (SO), Office Superintendent, Data Entry Operator (DEO), Stenographer Grade C, Stenographer Grade D, Personal Assistant (PA), Private Secretary (PS), Junior Hindi Translator, Senior Hindi Translator, Junior Translation Officer, Record Keeper, Store Keeper, Accountant, Junior Accountant, Auditor, Tax Assistant, Inspector (Income Tax / Central Excise / GST), Postal Assistant, Sorting Assistant, Clerk (Bank), Probationary Officer (Bank), Canteen Attendant, Driver / Staff Car Driver',
  'Government: officers and administration':
    'Assistant Commissioner, Deputy Commissioner, Under Secretary, Deputy Secretary, Director, Joint Director, Deputy Director, Assistant Director, Administrative Officer, Registrar, Deputy Registrar, Assistant Registrar, Finance Officer, Accounts Officer, Law Officer, Public Relations Officer, Chief Executive Officer, Block Development Officer, Tehsildar, Sub-Divisional Magistrate, District Collector / Magistrate',
  'Government: technical':
    'Junior Engineer (JE), Assistant Engineer (AE), Executive Engineer (EE), Superintending Engineer, Chief Engineer, Technical Officer, Technical Assistant, Technician, Senior Technician, Laboratory Assistant, Laboratory Attendant, Scientific Assistant, Scientist B / C / D / E / F / G, Project Scientist, Draughtsman, Surveyor, Fireman, Fire Officer, Station Officer',
  'PSU / corporate grades':
    'Graduate Engineer Trainee (GET), Management Trainee (MT), Executive Trainee (ET), Executive, Assistant Manager, Deputy Manager, Manager, Senior Manager, Chief Manager, Assistant General Manager (AGM), Deputy General Manager (DGM), General Manager (GM), Chief General Manager (CGM), Executive Director, Director (Board level)',
  Teaching:
    'Primary Teacher (PRT), Trained Graduate Teacher (TGT), Post Graduate Teacher (PGT), Lecturer, Assistant Professor, Associate Professor, Professor, Guest Faculty, Visiting Faculty, Teaching Assistant, Principal, Vice-Principal, Headmaster, Librarian, Physical Education Teacher (PET / PTI), Special Educator, Instructor, Craft Instructor (ITI)',
  Research:
    'Junior Research Fellow (JRF), Senior Research Fellow (SRF), Research Associate (RA), Research Assistant, Project Associate I / II, Project Assistant, Young Professional I / II, Post-Doctoral Fellow, Field Investigator, Research Scientist',
  'Medical and health':
    'Medical Officer, Resident Doctor (Junior / Senior), Specialist, Consultant (Medical), Staff Nurse, Nursing Officer, ANM, Pharmacist, Laboratory Technician, Radiographer, Physiotherapist, Occupational Therapist, Audiologist, Speech-Language Pathologist, Clinical Psychologist, Dietician, Health Inspector, Multi-Purpose Health Worker, ASHA Worker',
  'Defence and police':
    'Constable, Head Constable, Sub-Inspector, Inspector (Police), Sepoy, Naik, Havildar, Junior Commissioned Officer, Lieutenant, Captain, Major, Lieutenant Colonel, Colonel, Agniveer, Airman, Sailor',
  'Private sector: IT':
    'Software Engineer, Senior Software Engineer, Software Developer, Full Stack Developer, Frontend Developer, Backend Developer, Mobile App Developer, DevOps Engineer, Cloud Engineer, Data Analyst, Data Scientist, Data Engineer, Machine Learning Engineer, AI Engineer, QA / Test Engineer, Business Analyst, System Administrator, Network Engineer, Cyber Security Analyst, Database Administrator, Technical Lead, Engineering Manager, Product Manager, Project Manager, Scrum Master, Solutions Architect, Technical Support Engineer, UI/UX Designer',
  'Private sector: other':
    'Sales Executive, Business Development Executive, Marketing Executive, Digital Marketing Executive, HR Executive, Recruiter, Accountant (Private), Finance Analyst, Chartered Accountant, Company Secretary, Legal Advisor / Advocate, Operations Executive, Customer Service Executive, Content Writer, Graphic Designer, Production Engineer, Quality Engineer, Maintenance Engineer, Site Engineer, Design Engineer, Supply Chain Executive, Store Manager, Relationship Manager, Consultant',
  Other: 'Intern / Trainee, Apprentice, Freelancer, Self-Employed / Business Owner, Advocate (practising)',
})

export const ORGANISATIONS = commaGroups({
  'Maharatna PSUs': 'BHEL, BPCL, Coal India, GAIL, HPCL, IOCL, NTPC, ONGC, Power Grid, SAIL, REC, Oil India, PFC',
  'Navratna and other PSUs':
    'BEL, HAL, NALCO, NMDC, NBCC, NLC India, Shipping Corporation, Container Corporation, Engineers India, RINL, IRCON, RVNL, RITES, IRCTC, IRFC, Mazagon Dock, Cochin Shipyard, Garden Reach Shipbuilders, BEML, Bharat Dynamics, MECON, NHPC, SJVN, THDC, DVC, NFL, RCF, BECIL, NSIC, Andrew Yule, AWEIL, CPCL',
  'Research organisations':
    'ISRO, DRDO, BARC, CSIR (NPL), CSIR (NCL), CSIR (IICT), CSIR (CDRI), CSIR (NEERI), CSIR (NIO), ICAR institute, ICMR institute, DAE unit, IITM Pune, NIOT',
  Banks:
    'SBI, Bank of Baroda, Punjab National Bank, Canara Bank, Union Bank of India, Bank of India, Indian Bank, Central Bank of India, Indian Overseas Bank, UCO Bank, Bank of Maharashtra, Punjab and Sind Bank, RBI, NABARD, SIDBI, EXIM Bank, Regional Rural Bank',
})

export const SECTORS = one(
  'Central Government (Ministry / Department / Attached Office)|State Government|Union Territory Administration|Local Body (Municipal Corporation / Panchayat)|Public Sector Undertaking: Central (CPSE)|Public Sector Undertaking: State|Public Sector Bank|Private Bank / NBFC / Financial Services|Insurance|Autonomous Body / Statutory Body|Defence / Armed Forces|Central Armed Police Forces / State Police|Railways|University / College (Government)|University / College (Private)|School (Government)|School (Private)|Research Institution (Government)|Research Institution (Private / Industry R&D)|Hospital / Healthcare (Government)|Hospital / Healthcare (Private)|Pharmaceuticals / Life Sciences|Information Technology / Software|IT-enabled Services / BPO|Telecommunications|Electronics / Semiconductors|Manufacturing|Automobile|Energy / Power / Oil and Gas|Renewable Energy|Mining / Metals / Steel|Construction / Infrastructure / Real Estate|Chemicals / Fertilisers|Textiles / Apparel|FMCG / Retail|E-commerce|Logistics / Shipping / Aviation|Agriculture / Food Processing / Dairy|Media / Entertainment / Publishing|Hospitality / Tourism|Legal Services|Consulting|NGO / Non-Profit / Development Sector|International Organisation (UN, World Bank and similar)|Startup|Self-employed / Freelance',
)

/** Sectors that show the government-service details (pay level, group, how the post was held). */
export const GOVERNMENT_SECTORS = new Set<string>([
  'Central Government (Ministry / Department / Attached Office)',
  'State Government',
  'Union Territory Administration',
  'Local Body (Municipal Corporation / Panchayat)',
  'Public Sector Undertaking: Central (CPSE)',
  'Public Sector Undertaking: State',
  'Public Sector Bank',
  'Autonomous Body / Statutory Body',
  'Defence / Armed Forces',
  'Central Armed Police Forces / State Police',
  'Railways',
  'University / College (Government)',
  'School (Government)',
  'Research Institution (Government)',
  'Hospital / Healthcare (Government)',
])

export const EMPLOYMENT_TYPES = one(
  'Regular / Permanent|Quasi-Permanent|Temporary|Ad-hoc|Contractual|Deputation|Short-Term Contract (STC)|Absorption|Re-employment|Probation|Outsourced (through an agency)|Project-based|Guest / Visiting|Part-time|Full-time (private sector)|Internship|Apprenticeship|Fellowship (JRF / SRF / RA)|Freelance / Consultant|Self-employed',
)

export const GOVT_ORG_TYPES = one(
  'Central Government|State Government|Autonomous Organisation|Government Undertaking (PSU)|University',
)

const PAY_MATRIX: [string, string][] = [
  ['1', '18,000'], ['2', '19,900'], ['3', '21,700'], ['4', '25,500'], ['5', '29,200'], ['6', '35,400'],
  ['7', '44,900'], ['8', '47,600'], ['9', '53,100'], ['10', '56,100'], ['11', '67,700'], ['12', '78,800'],
  ['13', '1,23,100'], ['13A', '1,31,100'], ['14', '1,44,200'], ['15', '1,82,200'], ['16', '2,05,400'],
  ['17', '2,25,000'], ['18', '2,50,000'],
]
// 13A is stored as 13: the backend keeps whole pay levels
const payLevel = ([level, pay]: [string, string]): Option => ({
  label: `Level ${level} (from ₹${pay})`,
  key: level.replace('A', ''),
  aliases: [`level ${level}`, `l${level}`],
})

export const PAY_LEVELS: OptionSource = [
  { group: '7th CPC pay matrix', options: PAY_MATRIX.map(payLevel) },
  { group: 'Other scales', options: opts('Not on 7th CPC scale (IDA / PSU scale / state scale)') },
]

export const GOVT_GROUPS = one('Group A (Gazetted)|Group B (Gazetted)|Group B (Non-Gazetted)|Group C|Not applicable')
export const POST_HELD_ON = one('Regular basis|Deputation|Ad-hoc|Contract')

// ── Section 4: Eligibility ──────────────────────────────────────────────────────

export const CATEGORY_OBC_CENTRAL = 'OBC (Non-Creamy Layer), central list'
export const CATEGORY_OBC_STATE = 'OBC (Non-Creamy Layer), state list only'
/** `key` is what the eligibility engine uses. State-list OBC counts as UR for central jobs. */
export const CATEGORIES: OptionSource = [
  {
    group: '',
    options: [
      { label: 'General / Unreserved (UR)', key: 'UR', aliases: ['general', 'gen', 'ur', 'unreserved'] },
      { label: 'EWS (Economically Weaker Section)', key: 'EWS' },
      { label: CATEGORY_OBC_CENTRAL, key: 'OBC', aliases: ['ncl'] },
      { label: CATEGORY_OBC_STATE, key: 'UR', aliases: ['ncl'], hint: 'Counts as OBC only for that state\'s jobs; General (UR) elsewhere' },
      { label: 'OBC (Creamy Layer)', key: 'UR', hint: 'Not eligible for OBC reservation' },
      { label: 'SC (Scheduled Caste)', key: 'SC' },
      { label: 'ST (Scheduled Tribe)', key: 'ST' },
    ],
  },
]

export const CERTIFICATE_LISTS = one('Central list|State list')

export const PWD_BENCHMARK = 'Yes, 40% or more (benchmark disability)'
export const PWD_CERTIFICATE = one(`No|${PWD_BENCHMARK}|Yes, below 40%`)

export const PWD_TYPES = grouped({
  'Clause (a): Blindness and low vision': 'Blindness (B)|Low Vision (LV)',
  'Clause (b): Deaf and hard of hearing': 'Deaf (D)|Hard of Hearing (HH)',
  'Clause (c): Locomotor disability':
    'One Arm (OA)|One Leg (OL)|Both Arms (BA)|Both Legs (BL)|One Arm and One Leg (OAL)|Both Legs and One Arm (BLOA)|Both Legs and Both Arms (BLA)|Cerebral Palsy (CP)|Leprosy Cured (LC)|Dwarfism (Dw)|Acid Attack Victim (AAV)|Muscular Dystrophy (MDy)|Spinal Deformity (SD)|Spinal Injury (SI)',
  'Clause (d): Autism, intellectual disability, learning disability, mental illness':
    'Autism Spectrum Disorder, mild (ASD-M)|Autism Spectrum Disorder, moderate (ASD-MoD)|Intellectual Disability (ID)|Specific Learning Disability (SLD)|Mental Illness (MI)',
  'Clause (e): Multiple disabilities': 'Multiple Disabilities (MD)|Deaf-Blindness',
  'Other specified disabilities':
    "Speech and Language Disability|Chronic Neurological Conditions|Multiple Sclerosis|Parkinson's Disease|Thalassemia|Haemophilia|Sickle Cell Disease",
})

export const EX_SERVICE_NONE = 'Not applicable'
export const EX_SERVICE = one(
  `${EX_SERVICE_NONE}|Ex-Serviceman: Army|Ex-Serviceman: Navy|Ex-Serviceman: Air Force|Ex-Serviceman: Coast Guard / CAPF (where recognised)|Disabled Defence Service Personnel|Ex-Agniveer|Serving defence personnel (within 1 year of release)|Dependant of a serviceman killed in action`,
)

export const MARITAL_STATUSES = one(
  'Single / Never married|Married|Widow|Widower|Divorced|Judicially separated|Divorced or judicially separated, and remarried',
)

export const GOVT_EMPLOYEE_STATUSES = one(
  'Not a government employee|Central Government employee (3 or more years of continuous service)|Central Government employee (less than 3 years)|State Government employee|PSU employee|Autonomous body employee|Contractual employee of a government department|Retired Government servant',
)

export const SPECIAL_CATEGORIES = one(
  'Meritorious Sportsperson|Domicile of Jammu and Kashmir (1980 to 1989)|Kashmiri Migrant|Dependant of a freedom fighter|Riot / terror victim family|Minority community (informational only)|None',
)

export const NATIONALITIES = one(
  'Indian|Subject of Nepal|Subject of Bhutan|Tibetan refugee (settled in India before 1 January 1962)|Person of Indian Origin (migrated to India)|OCI cardholder',
)

// ── Section 5: Preferences ──────────────────────────────────────────────────────

export const MATCH_MODES: { value: MatchMode; label: string; hint: string }[] = [
  { value: 'hybrid', label: 'Use both (recommended)', hint: 'Combines your resume with what you typed here.' },
  { value: 'manual_only', label: 'Use my manual details only', hint: 'Eligibility uses only what you typed in this form.' },
  { value: 'cv_only', label: 'Use my CV only', hint: 'Eligibility uses only what was read from your resume.' },
]

/** `tag` is the job-type word used for matching. */
const tagged = (pairs: [string, string][]): OptionSource => [
  { group: '', options: pairs.map(([label, tag]) => ({ label, tag })) },
]

export const JOB_CATEGORIES = tagged([
  ['Teaching (school)', 'teaching'],
  ['Teaching (college / university faculty)', 'faculty'],
  ['Research / Scientific', 'research'],
  ['Research fellowship (JRF / SRF / RA / Post-doc)', 'fellowship'],
  ['Engineering / Technical', 'engineering'],
  ['IT / Software', 'it'],
  ['Medical / Doctor', 'medical'],
  ['Nursing / Paramedical', 'nursing'],
  ['Pharmacy', 'pharmacy'],
  ['Administration / Clerical', 'administration'],
  ['Accounts / Finance / Audit', 'finance'],
  ['Banking', 'banking'],
  ['Insurance', 'insurance'],
  ['Legal', 'legal'],
  ['Management / Executive', 'management'],
  ['Human Resources', 'hr'],
  ['Library', 'library'],
  ['Translation / Language', 'translation'],
  ['Stenography / Typing / Data Entry', 'stenography'],
  ['Defence / Armed Forces', 'defence'],
  ['Police / Paramilitary / Security', 'police'],
  ['Railways', 'railways'],
  ['Postal', 'postal'],
  ['Agriculture / Veterinary / Fisheries', 'agriculture'],
  ['Forest / Environment', 'environment'],
  ['Media / Public Relations', 'media'],
  ['Social Work / Welfare', 'social work'],
  ['Sports / Physical Education', 'sports'],
  ['Driver / Transport', 'driver'],
  ['Multi-Tasking / Support Staff', 'mts'],
  ['Skilled Trades (ITI-based)', 'trade'],
  ['Apprenticeship / Trainee', 'apprentice'],
  ['Young Professional / Consultant', 'consultant'],
])

export const PREFERRED_SECTORS = tagged([
  ['Central Government', 'central government'],
  ['State Government', 'state government'],
  ['PSU (Central)', 'psu'],
  ['PSU (State)', 'psu'],
  ['Public Sector Banks', 'bank'],
  ['Railways', 'railways'],
  ['Defence', 'defence'],
  ['Universities / Colleges', 'university'],
  ['Schools (Kendriya Vidyalaya, Navodaya, Sainik and others)', 'school'],
  ['Research Institutions (CSIR, ICAR, ICMR, DRDO, ISRO, DAE)', 'research'],
  ['AIIMS / Government Hospitals', 'hospital'],
  ['Autonomous Bodies', 'autonomous'],
  ['Judiciary / Tribunals', 'judiciary'],
  ['Private Sector', 'private'],
  ['NGO / Development Sector', 'ngo'],
  ['Startups', 'startup'],
])
PREFERRED_SECTORS[0].options.push({ label: 'No preference' })

export const ALL_INDIA = 'All India (no preference)'
export const PREFERRED_STATES: OptionSource = [{ group: '', options: opts(ALL_INDIA) }, ...STATES_AND_UTS]

export const MIN_PAY_LEVELS: OptionSource = [
  { group: '', options: opts('No minimum') },
  { group: '7th CPC pay matrix', options: PAY_MATRIX.map(payLevel) },
]

export const SALARY_BANDS = one(
  'Any|Up to ₹20,000 per month|₹20,000 to ₹35,000|₹35,000 to ₹50,000|₹50,000 to ₹75,000|₹75,000 to ₹1,00,000|₹1,00,000 to ₹1,50,000|₹1,50,000 to ₹2,50,000|Above ₹2,50,000',
)

export const JOB_TYPE_PREFERENCES = one(
  'Regular / Permanent|Direct Recruitment|Contractual|Deputation|Deputation including Short-Term Contract (ISTC)|Absorption|Re-employment|Walk-in Interview|Project-based|Fellowship (JRF / SRF / RA)|Young Professional|Apprenticeship|Internship|Part-time|Guest / Visiting Faculty|Consultant (retired government servants)|No preference',
)

export const DEPUTATION = one('Yes|No|Not applicable (not a government employee)')

// ── Section 6: Languages and skills ─────────────────────────────────────────────

export const LANGUAGES = grouped({
  'Scheduled languages':
    'Assamese|Bengali|Bodo|Dogri|Gujarati|Hindi|Kannada|Kashmiri|Konkani|Maithili|Malayalam|Manipuri (Meitei)|Marathi|Nepali|Odia|Punjabi|Sanskrit|Santali|Sindhi|Tamil|Telugu|Urdu',
  'Also common':
    'English|Bhojpuri|Rajasthani|Tulu|Khasi|Garo|Mizo|Kokborok|Bhili|Gondi|Ho|Kurukh|Lepcha|Ladakhi|Garhwali|Kumaoni|Pali|Prakrit|Persian|Arabic',
  'Foreign languages': 'French|German|Spanish|Russian|Japanese|Chinese (Mandarin)|Korean|Italian|Portuguese',
})

export const LANGUAGE_LEVELS = one('Native / Mother tongue|Fluent|Proficient|Intermediate|Basic')
export const STUDIED_UP_TO = one('10th|12th|Graduation|Post-graduation|Not studied')

export const TYPING_ENGLISH = one('Not known|25 wpm|30 wpm|35 wpm|40 wpm|45 wpm|50+ wpm')
export const TYPING_HINDI = one('Not known|25 wpm|30 wpm|35 wpm|40+ wpm')
export const SHORTHAND = one('Not known|80 wpm|100 wpm|120 wpm')

export const CERTIFICATIONS = grouped({
  'Government computer certificates':
    'CCC (Course on Computer Concepts), NIELIT|BCC (Basic Computer Course), NIELIT|O Level, NIELIT (formerly DOEACC)|A Level, NIELIT|B Level, NIELIT|MS-CIT (Maharashtra)|RS-CIT (Rajasthan)|Tally ERP / Tally Prime certification',
  'Cloud and IT':
    'AWS Certified Cloud Practitioner|AWS Solutions Architect (Associate / Professional)|AWS Developer / SysOps / DevOps|Microsoft Azure Fundamentals (AZ-900)|Azure Administrator (AZ-104) / Developer (AZ-204) / Solutions Architect (AZ-305)|Google Cloud Associate Cloud Engineer / Professional Cloud Architect|Oracle Certified Professional (Java / Database)|Red Hat Certified System Administrator (RHCSA) / Engineer (RHCE)|Certified Kubernetes Administrator (CKA)|Salesforce Administrator / Developer|SAP certification',
  'Networking and security': 'CCNA / CCNP / CCIE|CompTIA A+ / Network+ / Security+|CEH (Certified Ethical Hacker)|CISSP|CISA / CISM|OSCP',
  'Data and AI':
    'Google Data Analytics Certificate|Microsoft Power BI Data Analyst (PL-300)|Tableau Certified|TensorFlow Developer Certificate|NPTEL certificate|SWAYAM / MOOC certificate',
  'Project and quality management':
    'PMP (Project Management Professional)|PRINCE2|Certified Scrum Master (CSM)|Six Sigma: Yellow / Green / Black Belt|ISO 9001 / ISO 14001 / ISO 45001 Lead Auditor|ISTQB Certified Tester',
  Finance: 'NISM certifications|NCFM|IRDAI licence (insurance agent)|JAIIB / CAIIB (bankers)|CFP (Certified Financial Planner)|FRM',
  'Safety and engineering':
    'NEBOSH IGC|Fire and Safety Diploma / Certificate|Industrial Safety (ADIS)|Boiler Operation Engineer (BOE)|Electrical Supervisor / Wireman licence|Licensed Surveyor',
  'Medical and health':
    'Medical Council registration (State / National Medical Commission)|Nursing Council registration|Pharmacy Council registration|Dental Council registration|BLS / ACLS (life support)',
  Teaching: 'Rehabilitation Council of India (RCI) registration',
  Law: 'Bar Council enrolment / AIBE certificate',
  Driving: 'Driving licence: LMV|Driving licence: HMV|Driving licence: Transport (Commercial)|Driving licence: Motorcycle',
})

export const SKILLS = grouped({
  Programming: 'Python|Java|C|C++|C#|JavaScript|TypeScript|Go|Rust|PHP|Ruby|Kotlin|Swift|R|MATLAB|Scala|Dart|Shell scripting',
  'Web and mobile':
    'HTML|CSS|React|Angular|Vue.js|Next.js|Node.js|Express|Django|Flask|FastAPI|Spring Boot|ASP.NET|Laravel|Flutter|React Native|Android|iOS',
  'Data and databases':
    'SQL|MySQL|PostgreSQL|Oracle|MongoDB|Redis|Excel (Advanced)|Power BI|Tableau|Pandas|NumPy|Apache Spark|Hadoop|ETL',
  'AI and ML':
    'Machine Learning|Deep Learning|TensorFlow|PyTorch|Scikit-learn|NLP|Computer Vision|Generative AI|LLMs|Prompt Engineering',
  'Cloud and DevOps': 'AWS|Azure|Google Cloud|Docker|Kubernetes|Jenkins|Git|GitHub Actions|Terraform|Linux',
  'Engineering tools':
    'AutoCAD|SolidWorks|CATIA|Creo|Unigraphics NX|ANSYS|STAAD Pro|Revit|ETABS|Primavera|MS Project|MATLAB / Simulink|PLC / SCADA|LabVIEW|Arduino|Raspberry Pi|GIS (ArcGIS, QGIS)',
  'Laboratory and research':
    'PCR|Cell Culture|Chromatography (HPLC / GC)|Spectroscopy|Microscopy|SPSS|Stata|Origin|LaTeX|Literature Review|Grant Writing',
  'Office and administration':
    'MS Word|MS Excel|MS PowerPoint|Tally|Noting and Drafting|Government File Work (e-Office)|GeM Procurement|PFMS|Right to Information handling|Hindi typing',
  'Soft skills': 'Communication|Leadership|Team Management|Public Speaking|Report Writing|Negotiation|Problem Solving',
  'Design and media':
    'Photoshop|Illustrator|CorelDRAW|Figma|Canva|Video Editing (Premiere Pro, Final Cut)|Content Writing|Social Media Management',
})

// ── Section 7: Additional qualifications ────────────────────────────────────────

export const PUBLICATION_TYPES = one(
  'Journal article|Conference paper|Book (authored)|Book (edited)|Book chapter|Review article|Monograph|Technical report|Thesis|Preprint|Popular article',
)
export const PUBLICATION_INDEXING = one('SCI / SCIE|Scopus|Web of Science|UGC-CARE List|PubMed|ESCI|Not indexed|Don\'t know')
export const AUTHOR_ROLES = one('First author|Corresponding author|Co-author|Sole author')

export const AWARD_TYPES = one(
  'Scholarship|Fellowship|Award|Medal (gold / silver / bronze)|Rank (university / state / national)|Prize|Grant|Recognition / Appreciation letter',
)
export const AWARD_LEVELS = one('International|National|State|University|Institute|Organisation')
export const AWARD_NAMES = one(
  "INSPIRE Fellowship / Scholarship|KVPY|NTSE|National Scholarship (NSP)|Prime Minister's Research Fellowship (PMRF)|CSIR JRF / SRF|UGC JRF|DST fellowship|DBT fellowship|ICMR fellowship|Post-Matric Scholarship|Merit-cum-Means Scholarship|University Gold Medal|Best Thesis Award|Best Paper Award",
)

export const MEMBERSHIP_ORGS = one(
  'IEEE|ACM|Institution of Engineers India (IEI)|Computer Society of India (CSI)|IETE|Indian Science Congress Association|Indian Chemical Society|Indian Physics Association|Indian Medical Association|Bar Council|ICAI|ICSI|ICMAI|Indian National Science Academy (Fellow / Associate)',
)
export const MEMBERSHIP_TYPES = one('Student member|Associate member|Member|Senior member|Life member|Fellow')

export const PATENT_STATUSES = one('Filed|Published|Under examination|Granted|Lapsed')
export const PATENT_JURISDICTIONS = one('India (IPO)|USA (USPTO)|Europe (EPO)|International (WIPO / PCT)')
export const PATENT_ROLES = one('Sole inventor|Co-inventor')

export const NCC_CERTIFICATES = one('None|A Certificate|B Certificate|C Certificate')
export const NSS_STATUSES = one('None|Volunteer|Certificate holder')
export const SPORTS_LEVELS = one('None|District|State|National|International|University / Inter-university|Khelo India')
export const SPORTS = one(
  'Athletics|Football|Cricket|Hockey|Kabaddi|Kho-Kho|Wrestling|Boxing|Badminton|Table Tennis|Tennis|Volleyball|Basketball|Handball|Swimming|Shooting|Archery|Weightlifting|Judo|Chess|Yoga|Cycling',
)

// ── Section 8: Qualifying exams ─────────────────────────────────────────────────

export const EXAM_SET = 'State Eligibility Test (SET / SLET)'
export const EXAM_STATE_TET = 'State TET'

export const EXAMS = grouped({
  'Teaching and research eligibility': `UGC NET|CSIR-UGC NET|ICAR / ASRB NET|${EXAM_SET}|GATE|CTET|${EXAM_STATE_TET}|JEST|IIT JAM|ICMR JRF|DBT-BET|GPAT|NEET-PG|FMGE|AIBE|CAT / XAT / MAT / CMAT`,
})

/** Results for exams with no list of their own; "Qualified" makes the exam name the key. */
export const DEFAULT_EXAM_RESULTS = one('Qualified|Score / rank only|Not qualified')

const results = (pairs: [string, string?][]): OptionSource => [
  { group: '', options: pairs.map(([label, key]) => (key ? { label, key } : { label })) },
]

/** Exams whose result says which eligibility it gives; `key` is the exam word the backend uses (NET, JRF, GATE, SET). */
export const EXAM_RESULTS: Record<string, OptionSource> = {
  'UGC NET': results([
    ['JRF and Assistant Professor', 'JRF'],
    ['Assistant Professor only', 'NET'],
    ['Ph.D admission only'],
    ['Not qualified'],
  ]),
  'CSIR-UGC NET': results([['JRF', 'JRF'], ['Lectureship (LS)', 'NET'], ['Not qualified']]),
  'ICAR / ASRB NET': results([['Qualified', 'NET'], ['Not qualified']]),
  [EXAM_SET]: results([['Qualified', 'SET'], ['Not qualified']]),
  GATE: results([['Qualified', 'GATE'], ['Score only (below cut-off)'], ['Not qualified']]),
  CTET: results([
    ['Paper I (classes 1 to 5)', 'CTET'],
    ['Paper II (classes 6 to 8)', 'CTET'],
    ['Both papers', 'CTET'],
    ['Not qualified'],
  ]),
  [EXAM_STATE_TET]: results([
    ['Paper I (classes 1 to 5)', 'TET'],
    ['Paper II (classes 6 to 8)', 'TET'],
    ['Both papers', 'TET'],
    ['Not qualified'],
  ]),
}

const EXAM_SUBJECTS: Record<string, string> = {
  GATE: 'Aerospace Engineering (AE)|Agricultural Engineering (AG)|Architecture and Planning (AR)|Biomedical Engineering (BM)|Biotechnology (BT)|Civil Engineering (CE)|Chemical Engineering (CH)|Computer Science and IT (CS)|Chemistry (CY)|Data Science and AI (DA)|Electronics and Communication (EC)|Electrical Engineering (EE)|Environmental Science and Engineering (ES)|Ecology and Evolution (EY)|Geomatics Engineering (GE)|Geology and Geophysics (GG)|Instrumentation Engineering (IN)|Mathematics (MA)|Mechanical Engineering (ME)|Mining Engineering (MN)|Metallurgical Engineering (MT)|Naval Architecture and Marine Engineering (NM)|Petroleum Engineering (PE)|Physics (PH)|Production and Industrial Engineering (PI)|Statistics (ST)|Textile Engineering and Fibre Science (TF)|Engineering Sciences (XE)|Humanities and Social Sciences (XH)|Life Sciences (XL)',
  'CSIR-UGC NET': 'Chemical Sciences|Earth, Atmospheric, Ocean and Planetary Sciences|Life Sciences|Mathematical Sciences|Physical Sciences',
  'UGC NET':
    'Economics|Political Science|Philosophy|Psychology|Sociology|History|Anthropology|Commerce|Education|Social Work|Defence and Strategic Studies|Home Science|Public Administration|Population Studies|Music|Management|Maithili|Bengali|Hindi|Kannada|Malayalam|Odia|Punjabi|Sanskrit|Tamil|Telugu|Urdu|Arabic|English|Linguistics|Chinese|Dogri|Nepali|Manipuri|Assamese|Gujarati|Marathi|French|Spanish|Russian|Persian|Rajasthani|German|Japanese|Adult Education / Continuing Education|Physical Education|Arab Culture and Islamic Studies|Indian Culture|Labour Welfare / Personnel Management / Industrial Relations / HRM|Law|Library and Information Science|Buddhist / Jaina / Gandhian / Peace Studies|Comparative Study of Religions|Mass Communication and Journalism|Dance|Museology and Conservation|Archaeology|Criminology|Tribal and Regional Language / Literature|Folk Literature|Comparative Literature|Sanskrit Traditional Subjects|Women Studies|Visual Arts|Geography|Social Medicine and Community Health|Forensic Science|Pali|Kashmiri|Konkani|Computer Science and Applications|Electronic Science|Environmental Sciences|Politics (International Relations)|Prakrit|Human Rights and Duties|Tourism Administration and Management|Bodo|Santali|Yoga|Hindu Studies|Indian Knowledge System|Ayurveda Biology',
  'ICAR / ASRB NET':
    'Agronomy|Soil Science|Plant Breeding|Entomology|Plant Pathology|Horticulture|Agricultural Economics|Agricultural Extension|Animal Science|Dairy Science|Fisheries|Agricultural Engineering',
  CTET: 'Mathematics and Science|Social Studies|Language',
  [EXAM_STATE_TET]: 'Mathematics and Science|Social Studies|Language',
}

/** The subject or paper menu for an exam; null means the user types it. */
export function examSubjectsFor(exam: string): OptionSource | null {
  const list = EXAM_SUBJECTS[exam]
  return list ? one(list) : null
}
