"""Map a parsed resume onto the profile form (docs/PROFILE_FIELDS_SPEC.md).

The parser reads a resume into a neutral ``ResumeProfile``. This module turns that into the
form's shape: dropdown values (degree, stream, institute category, sector, employment type),
10-digit phone, per-job duration, computed fields, and for every filled field a confidence
level so the form can mark what the user should verify. Fields the spec reserves for the user
(category, PwD, ex-serviceman, preferences, ...) are never filled; a value stated in the resume
is offered only as a suggestion.
"""

from __future__ import annotations

from datetime import date
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.resume.experience import _EXCLUDED_FROM_TOTAL, _to_month_index
from app.resume.models import EducationEntry, ExperienceEntry, ResumeProfile

_I = re.IGNORECASE

Confidence = Literal["high", "medium", "low"]

# --- dropdown options (from the spec) ----------------------------------------

DEGREE_OPTIONS: tuple[str, ...] = (
    "10th", "12th", "Diploma", "B.A", "B.Sc", "B.Tech", "B.Com", "B.Ed", "BCA", "B.Pharm", "M.A", "M.Sc",
    "M.Tech", "M.Com", "M.Ed", "MBA", "MCA", "M.Pharm", "PhD", "Post Doc", "Other",
)
STREAM_OPTIONS: tuple[str, ...] = (
    "Computer Science", "Information Technology", "Mechanical Engineering", "Civil Engineering",
    "Electrical Engineering", "Electronics Engineering", "Chemical Engineering", "Aerospace Engineering",
    "Biotechnology", "Physics", "Chemistry", "Biology", "Botany", "Zoology", "Mathematics", "Statistics",
    "Economics", "Commerce", "Accountancy", "English", "Hindi", "History", "Geography", "Sociology",
    "Psychology", "Environmental Science", "Agriculture", "Nursing", "Pharmacy", "Architecture", "Other",
)
INSTITUTE_CATEGORY_OPTIONS: tuple[str, ...] = (
    "Central Government University", "State Government University", "Central University", "State University",
    "Private University", "Autonomous Institute", "NIT", "IIT", "AIIMS", "IISER", "IMSC", "IISC",
    "Deemed University", "Other",
)
SECTOR_OPTIONS: tuple[str, ...] = (
    "IT", "Software", "Healthcare", "Banking & Finance", "PSU", "Government", "Academia", "Manufacturing",
    "Consulting", "Retail", "E-commerce", "Education", "Telecommunications", "Energy", "Automotive",
    "Pharmaceuticals", "NGO", "Startup", "Other",
)
EMPLOYMENT_TYPE_OPTIONS: tuple[str, ...] = (
    "Full-time", "Part-time", "Contractual", "Deputation", "Temporary", "Internship", "Freelance",
    "Project-based", "Other",
)
PROFICIENCY_OPTIONS: tuple[str, ...] = ("Native", "Fluent", "Proficient", "Intermediate", "Basic")

_MAX_SKILLS = 20

# --- degree ------------------------------------------------------------------

# Checked in order against the degree as written (within the entry's level).
_DEGREE_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    ("Bachelor's", "B.Tech", re.compile(r"\bb\.?\s?tech\b|\bb\.?\s?e\b\.?|bachelor\s+of\s+(?:technology|engineering)", _I)),
    ("Bachelor's", "B.Pharm", re.compile(r"\bb\.?\s?pharm|bachelor\s+of\s+pharmacy", _I)),
    ("Bachelor's", "B.Ed", re.compile(r"\bb\.?\s?ed\b|bachelor\s+of\s+education", _I)),
    ("Bachelor's", "BCA", re.compile(r"\bbca\b|bachelor\s+of\s+computer\s+applications?", _I)),
    ("Bachelor's", "B.Com", re.compile(r"\bb\.?\s?com\b|bachelor\s+of\s+commerce", _I)),
    ("Bachelor's", "B.Sc", re.compile(r"\bb\.?\s?sc\b|bachelor\s+of\s+science|\bb\.?\s?s\b\.?(?!\w)", _I)),
    ("Bachelor's", "B.A", re.compile(r"\bb\.?\s?a\b\.?(?!\w)|bachelor\s+of\s+arts", _I)),
    ("Master's", "M.Tech", re.compile(r"\bm\.?\s?tech\b|\bm\.?\s?e\b\.?(?!\w)|master\s+of\s+(?:technology|engineering)", _I)),
    ("Master's", "M.Pharm", re.compile(r"\bm\.?\s?pharm|master\s+of\s+pharmacy", _I)),
    ("Master's", "M.Ed", re.compile(r"\bm\.?\s?ed\b|master\s+of\s+education", _I)),
    ("Master's", "MBA", re.compile(r"\bmba\b|\bpgdm\b|\bpgdbm\b|master\s+of\s+business", _I)),
    ("Master's", "MCA", re.compile(r"\bmca\b|master\s+of\s+computer\s+applications?", _I)),
    ("Master's", "M.Com", re.compile(r"\bm\.?\s?com\b|master\s+of\s+commerce", _I)),
    ("Master's", "M.Sc", re.compile(r"\bm\.?\s?sc\b|master\s+of\s+science", _I)),
    ("Master's", "M.A", re.compile(r"\bm\.?\s?a\b\.?(?!\w)|master\s+of\s+arts", _I)),
]


def degree_option(entry: EducationEntry) -> str:
    """The degree dropdown value; "Other" when the degree is not in the list (MBBS, LL.B., ...)."""
    if entry.level in ("10th", "12th", "Diploma", "PhD"):
        return entry.level
    text = entry.degree or ""
    for level, option, pat in _DEGREE_PATTERNS:
        if level == entry.level and pat.search(text):
            return option
    return "Other"


# --- stream ------------------------------------------------------------------

_STREAM_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Information Technology", re.compile(r"\binformation\s+technology\b|^it$", _I)),
    ("Computer Science", re.compile(
        r"\bcomputer\s+(?:science|engineering|applications?)\b|^cse?$|\bcse\b|\bcomputing\b|"
        r"\bartificial\s+intelligence\b|\bdata\s+science\b|\bsoftware\s+engineering\b", _I)),
    ("Electronics Engineering", re.compile(
        r"\belectronics\b|\bece\b|\betc\b|\beie\b|\binstrumentation\b|\bcommunication\s+engineering\b", _I)),
    ("Electrical Engineering", re.compile(r"\belectrical\b|\beee\b|^ee$", _I)),
    ("Mechanical Engineering", re.compile(r"\bmechanical\b|\bmechatronics\b|\bproduction\s+engineering\b|^me$", _I)),
    ("Civil Engineering", re.compile(r"\bcivil\b|\bstructural\s+engineering\b|^ce$", _I)),
    ("Chemical Engineering", re.compile(r"\bchemical\s+engineering\b", _I)),
    ("Aerospace Engineering", re.compile(r"\baero(?:space|nautical)\b", _I)),
    ("Biotechnology", re.compile(r"\bbio\s?-?tech", _I)),
    ("Environmental Science", re.compile(r"\benvironment(?:al)?\s+(?:science|studies)\b", _I)),
    ("Statistics", re.compile(r"\bstatistics\b", _I)),
    ("Mathematics", re.compile(r"\bmath(?:ematics|ematical|s)?\b", _I)),
    ("Physics", re.compile(r"\bphysics\b", _I)),
    ("Chemistry", re.compile(r"\bchemistry\b", _I)),
    ("Botany", re.compile(r"\bbotany\b", _I)),
    ("Zoology", re.compile(r"\bzoology\b", _I)),
    ("Biology", re.compile(r"\bbiology\b|\blife\s+sciences?\b|\bbiological\s+sciences?\b", _I)),
    ("Economics", re.compile(r"\beconomics\b", _I)),
    ("Accountancy", re.compile(r"\baccount(?:ancy|ing|s)\b", _I)),
    ("Commerce", re.compile(r"\bcommerce\b", _I)),
    ("English", re.compile(r"\benglish\b", _I)),
    ("Hindi", re.compile(r"\bhindi\b", _I)),
    ("History", re.compile(r"\bhistory\b", _I)),
    ("Geography", re.compile(r"\bgeography\b", _I)),
    ("Sociology", re.compile(r"\bsociology\b", _I)),
    ("Psychology", re.compile(r"\bpsychology\b", _I)),
    ("Agriculture", re.compile(r"\bagricultur|\bagronomy\b|\bhorticulture\b", _I)),
    ("Nursing", re.compile(r"\bnursing\b", _I)),
    ("Pharmacy", re.compile(r"\bpharma(?:cy|ceutic)", _I)),
    ("Architecture", re.compile(r"\barchitecture\b", _I)),
]


def split_specialization(field: str | None) -> tuple[str | None, str | None]:
    """"Computer Science (Artificial Intelligence)" -> ("Computer Science", "Artificial Intelligence")."""
    if not field:
        return None, None
    m = re.match(r"^(.+?)\s*\((.+)\)\s*$", field) or re.match(
        r"^(.+?)\s+(?:with\s+)?speciali[sz](?:ation|ed)\s+(?:in\s+)?(.+)$", field, _I)
    if m:
        return m.group(1).strip(" ,-"), m.group(2).strip(" ,-")
    return field, None


def stream_option(field: str | None) -> tuple[str | None, str | None]:
    """(dropdown value, free text for "Other")."""
    if not field:
        return None, None
    for option, pat in _STREAM_PATTERNS:
        if pat.search(field.strip()):
            return option, None
    return "Other", field


# --- institute category ------------------------------------------------------

_INSTITUTE_CATEGORIES: list[tuple[str, re.Pattern[str]]] = [
    ("IISER", re.compile(r"\biiser\b|indian\s+institute\s+of\s+science\s+education", _I)),
    ("IISC", re.compile(r"\biisc\b|indian\s+institute\s+of\s+science\b(?!\s+education)", _I)),
    ("IIT", re.compile(r"\biit\b(?!\s*-?\s*jee)|indian\s+institute\s+of\s+technology\b", _I)),
    ("NIT", re.compile(r"\bnit\b|national\s+institute\s+of\s+technology\b", _I)),
    ("AIIMS", re.compile(r"\baiims\b|all\s+india\s+institute\s+of\s+medical\s+sciences", _I)),
    ("IMSC", re.compile(r"\bimsc\b|institute\s+of\s+mathematical\s+sciences", _I)),
    ("Central University", re.compile(
        r"\bcentral\s+university\b|jawaharlal\s+nehru\s+university|\bjnu\b|university\s+of\s+delhi|"
        r"delhi\s+university|banaras\s+hindu|\bbhu\b|aligarh\s+muslim|\bamu\b|jamia\s+millia|"
        r"university\s+of\s+hyderabad|visva[\s\-]?bharati|pondicherry\s+university|tezpur\s+university|"
        r"north[\s\-]eastern\s+hill|assam\s+university|university\s+of\s+allahabad|guru\s+ghasidas|"
        r"harisingh\s+gour|english\s+and\s+foreign\s+languages|maulana\s+azad\s+national\s+urdu|"
        r"mizoram\s+university|nagaland\s+university|manipur\s+university|tripura\s+university|"
        r"sikkim\s+university|rajiv\s+gandhi\s+university|babasaheb\s+bhimrao\s+ambedkar|"
        r"hemvati\s+nandan\s+bahuguna", _I)),
    ("Deemed University", re.compile(
        r"\bdeemed\b|\bbits\b|birla\s+institute\s+of\s+technology\s+(?:and|&)\s+science|\bvit\b|"
        r"vellore\s+institute|\bmanipal\b|amrita\s+vishwa|\bsrm\b|symbiosis|\bnmims\b|narsee\s+monjee|"
        r"\btiss\b|tata\s+institute\s+of\s+social|jamia\s+hamdard|\bkiit\b|kalinga\s+institute\s+of\s+ind|"
        r"sathyabama|thapar|dayalbagh|christ\s+university|sri\s+ramachandra|\bdy\s+patil\b|d\.\s?y\.\s?patil", _I)),
    ("Autonomous Institute", re.compile(
        r"\biim\b|indian\s+institute\s+of\s+management|\biiit\b|indian\s+institute\s+of\s+information|"
        r"indian\s+statistical\s+institute|\bisi\b|\btifr\b|tata\s+institute\s+of\s+fundamental|\bniser\b|"
        r"\bpgimer\b|post\s*graduate\s+institute\s+of\s+medical|\bjipmer\b|\bniper\b|"
        r"institute\s+of\s+chemical\s+technology|\bautonomous\b|\bnift\b|\bnid\b|\bspa\b|"
        r"school\s+of\s+planning\s+and\s+architecture|national\s+law\s+(?:school|university)|\bnlu\b", _I)),
    ("Private University", re.compile(
        r"\bamity\b|lovely\s+professional|\blpu\b|chandigarh\s+university|\bsharda\b|galgotias|shiv\s+nadar|"
        r"ashoka\s+university|bennett\s+university|\bupes\b|o\.?\s?p\.?\s+jindal|private\s+university|"
        r"\bkl\s+university\b|koneru|\bgitam\b|nirma\s+university|parul\s+university|chitkara", _I)),
    ("State University", re.compile(
        r"university\s+of\s+(?:calcutta|mumbai|bombay|madras|mysore|kerala|lucknow|rajasthan|kashmir|jammu|"
        r"burdwan|kalyani|north\s+bengal|gour\s+banga)|calcutta\s+university|mumbai\s+university|"
        r"\banna\s+university|osmania|jadavpur|savitribai\s+phule|pune\s+university|gujarat\s+university|"
        r"patna\s+university|utkal|bangalore\s+university|andhra\s+university|panjab\s+university|"
        r"\bmakaut\b|maulana\s+abul\s+kalam\s+azad\s+university|\baktu\b|abdul\s+kalam\s+technical|"
        r"\bvtu\b|visvesvaraya\s+technological|\bjntu|jawaharlal\s+nehru\s+technological|\brgpv\b|"
        r"rajiv\s+gandhi\s+proudyogiki|\bgtu\b|gujarat\s+technological|state\s+university|"
        r"\bwbut\b|west\s+bengal\s+university|kurukshetra\s+university|madurai\s+kamaraj|bharathiar|"
        r"bharathidasan|annamalai|mahatma\s+gandhi\s+university|calicut\s+university|university\s+of\s+calicut|"
        r"magadh\s+university|ranchi\s+university|dibrugarh\s+university|gauhati\s+university|"
        r"rashtrasant\s+tukadoji|nagpur\s+university|shivaji\s+university|barkatullah|devi\s+ahilya|"
        r"chhatrapati\s+shahu\s+ji|\bccs\s+university|chaudhary\s+charan\s+singh|dr\.?\s+b\.?\s?r\.?\s+ambedkar\s+university|"
        r"kakatiya|sri\s+venkateswara|tamil\s+nadu\s+dr\.?\s+m\.?g\.?r|rguhs|rajiv\s+gandhi\s+university\s+of\s+health", _I)),
]


def institute_category(*names: str | None) -> str | None:
    for name in names:
        if not name:
            continue
        for option, pat in _INSTITUTE_CATEGORIES:
            if pat.search(name):
                return option
    return None


# --- sector & employment type --------------------------------------------------

_ACADEMIC_ROLE = re.compile(
    r"\b(professor|lecturer|faculty|teacher|tutor|demonstrator|fellow|jrf|srf|researcher|scientist|postdoc|"
    r"post-doctoral|postdoctoral|research\s+(?:associate|assistant|scholar)|principal|dean|hod)\b", _I)
_SECTORS: list[tuple[str, re.Pattern[str]]] = [
    ("Pharmaceuticals", re.compile(
        r"\bpharma\w*|\bcipla\b|sun\s+pharma|\blupin\b|\bnovartis\b|\bpfizer\b|\bgsk\b|glaxo|\babbott\b|"
        r"\bsanofi\b|\bzydus\b|\bbiocon\b|glenmark|\btorrent\b|\bmankind\b|\balkem\b|aurobindo|dr\.?\s?reddy", _I)),
    ("PSU", re.compile(
        r"\bongc\b|\bbhel\b|\bntpc\b|\bsail\b|\bgail\b|\biocl\b|indian\s+oil|\bhpcl\b|\bbpcl\b|\bhal\b|"
        r"hindustan\s+aeronautics|bharat\s+electronics|\bbel\b|coal\s+india|\bnhpc\b|power\s+grid|\bbsnl\b|"
        r"\bmtnl\b|\bnlc\b|\bnmdc\b|\brinl\b|\bbeml\b|\birctc\b|\bircon\b|\brites\b|engineers\s+india|"
        r"oil\s+india|\bpsu\b|public\s+sector\s+(?:undertaking|enterprise)|govt\.?\s+of\s+india\s+enterprise", _I)),
    ("Banking & Finance", re.compile(
        r"\bbank\b|\bfinanc\w*|\bcapital\b|\binsurance\b|\bsecurities\b|\binvestment\w*|\bnbfc\b|"
        r"mutual\s+fund|\bsbi\b|\bhdfc\b|\bicici\b|\baxis\b|\bkotak\b|\blic\b|\bnabard\b|\bsidbi\b|\brbi\b|"
        r"reserve\s+bank|\bfinserv\b|\bfintech\b|razorpay|paytm|phonepe", _I)),
    ("Government", re.compile(
        r"\bministry\b|\bdepartment\s+of\b|\bgovt\b|\bgovernment\b|\bdirectorate\b|\bmunicipal\b|\bpolice\b|"
        r"\brailways?\b|\bsecretariat\b|\bcollectorate\b|\bpanchayat\b|\bisro\b|\bdrdo\b|\bbarc\b|\bcsir\b|"
        r"\bicmr\b|\bicar\b|\barmy\b|\bnavy\b|air\s+force|\bcommission\b|\bhigh\s+court\b|supreme\s+court|"
        r"district\s+court|\bnic\b|\bnabard\b", _I)),
    ("Healthcare", re.compile(
        r"\bhospitals?\b|\bclinic\b|\bhealth\s?care\b|\bnursing\s+home\b|\bdiagnostic|\baiims\b|\bpgimer\b|"
        r"\bjipmer\b|\bapollo\b|\bfortis\b|\bmedanta\b|\bnarayana\s+health\b|\bmax\s+health", _I)),
    ("Academia", re.compile(
        r"\buniversity\b|\bcollege\b|\biit\b|\bnit\b|\biiit\b|\biiser\b|\biisc\b|\biim\b|\bniser\b|\btifr\b|"
        r"indian\s+institute|national\s+institute|research\s+(?:institute|centre|center)|"
        r"\binstitute\s+of\b|\bvidyapeeth\b|\bmahavidyalaya\b", _I)),
    ("Education", re.compile(
        r"\bschool\b|\bvidyalaya\b|\bacademy\b|\bcoaching\b|\btuitions?\b|\bclasses\b|\bedtech\b|\bbyju|"
        r"\bunacademy\b|\bvedantu\b|\bphysics\s?wallah\b|\bupgrad\b|\bkendriya\b|\bnavodaya\b", _I)),
    ("E-commerce", re.compile(
        r"\bamazon\b(?!\s+web)|\bflipkart\b|\bmyntra\b|\bmeesho\b|\bsnapdeal\b|\bnykaa\b|\bswiggy\b|\bzomato\b|"
        r"\be-?commerce\b|\bbigbasket\b|\bblinkit\b|\bzepto\b", _I)),
    ("Telecommunications", re.compile(
        r"\btelecom\w*|\bairtel\b|\bjio\b|\bvodafone\b|\bvi\b|\bnokia\b|\bericsson\b|\bindus\s+towers\b", _I)),
    ("Automotive", re.compile(
        r"\bmotors?\b|\bautomo\w+|\bmaruti\b|\bmahindra\s+(?:&|and)\s+mahindra\b|\bhero\s+moto|\bbajaj\s+auto\b|"
        r"\bhonda\b|\bhyundai\b|\btoyota\b|\bashok\s+leyland\b|\btvs\b|\beicher\b|\bbosch\b", _I)),
    ("Energy", re.compile(
        r"\bpower\b|\benergy\b|\bsolar\b|\bpetroleum\b|\brenewable|\belectricity\b|\bwind\b|\boil\s+(?:and|&)\s+gas\b",
        _I)),
    ("Consulting", re.compile(
        r"\bconsult\w*|\bdeloitte\b|\bkpmg\b|\bernst\b|\bey\b|\bpwc\b|pricewaterhouse|\bmckinsey\b|\bbcg\b|"
        r"\bbain\b|chartered\s+accountants|\badvisory\b|\b&\s*co\.?\b|\band\s+co\.?\b", _I)),
    ("IT", re.compile(
        r"\binfosys\b|\btcs\b|tata\s+consultancy|\bwipro\b|\bhcl\b|tech\s+mahindra|\bcognizant\b|"
        r"\bcapgemini\b|\baccenture\b|\bibm\b|\bmindtree\b|\bltimindtree\b|\bmphasis\b|\bhexaware\b|"
        r"\bpersistent\b|\binfotech\b|\binfosystems?\b|\bit\s+services\b|\btechnologies\b|\bsolutions\b|"
        r"\bsystems\b|\bdigital\b|\bcloud\b|\bdata\b", _I)),
    ("Software", re.compile(
        r"\bgoogle\b|\bmicrosoft\b|\bmeta\b|\bfacebook\b|\badobe\b|\boracle\b|\bsap\b|\bsalesforce\b|"
        r"\batlassian\b|\bintuit\b|\bzoho\b|\bfreshworks\b|\bfreshdesk\b|\bnvidia\b|\bintel\b|\bqualcomm\b|"
        r"\bcisco\b|\bvmware\b|amazon\s+web\s+services|\baws\b|\bsoftware\b|\blabs?\b|\bapple\b|\buber\b|"
        r"\bnetflix\b", _I)),
    ("Retail", re.compile(r"\bretail\b|\bstores?\b|\bmart\b|\bsupermarket\b|\bshowroom\b|\bbig\s+bazaar\b", _I)),
    ("Manufacturing", re.compile(
        r"\bindustries\b|\bmanufactur\w+|\bsteel\b|\bcement\b|\bfactory\b|\bplant\b|\btextiles?\b|"
        r"\bchemicals\b|\bfmcg\b|\blarsen\b|\bl\s?&\s?t\b|\bgodrej\b|\bjsw\b|\bultratech\b|\bengineering\s+works\b",
        _I)),
    ("NGO", re.compile(
        r"\bngo\b|\bfoundation\b|\btrust\b|\bcharitable\b|\bwelfare\b|\bnon-?profit\b|\bsociety\b|\bmission\b", _I)),
    ("Startup", re.compile(r"\bstart-?up\b|\bfounder\b|\bco-founder\b", _I)),
]


def sector_for(entry: ExperienceEntry) -> str | None:
    org = entry.organization or ""
    title = entry.title or ""
    # Teaching/research roles at a university, college or institute are academia, even at a medical college.
    if _ACADEMIC_ROLE.search(title) and re.search(
            r"\b(university|college|institute|iit|nit|iiser|iisc|iim|niser|tifr|aiims|pgimer)\b", org, _I):
        return "Academia"
    for option, pat in _SECTORS:
        if pat.search(org):
            return option
    if re.search(r"\b(founder|co-founder)\b", title, _I):
        return "Startup"
    return None


_EMPLOYMENT_TYPES: list[tuple[str, re.Pattern[str]]] = [
    ("Internship", re.compile(r"\bintern(?:ship)?\b|\bapprentice\w*|\bsummer\s+(?:trainee|training|project)\b", _I)),
    ("Deputation", re.compile(r"\bdeputation\b|\bon\s+deputation\b", _I)),
    ("Freelance", re.compile(r"\bfreelanc\w*|\bself[\s\-]employed\b|\bindependent\s+consultant\b", _I)),
    ("Part-time", re.compile(r"\bpart[\s\-]?time\b|\bvisiting\s+(?:faculty|professor|lecturer)\b|\bguest\s+(?:faculty|lecturer)\b", _I)),
    ("Project-based", re.compile(
        r"\bproject\s+(?:assistant|associate|fellow|scientist|staff|engineer|officer|manager)\b|"
        r"\bjunior\s+research\s+fellow\b|\bsenior\s+research\s+fellow\b|\bjrf\b|\bsrf\b|\bresearch\s+associate\b",
        _I)),
    ("Contractual", re.compile(r"\bcontract(?:ual)?\b|\bon\s+contract\b|\bconsolidated\s+pay\b", _I)),
    ("Temporary", re.compile(r"\btemporary\b|\bad[\s\-]?hoc\b|\bstop[\s\-]?gap\b|\bsubstitute\b", _I)),
    ("Full-time", re.compile(r"\bfull[\s\-]?time\b|\bpermanent\b|\bregular\b", _I)),
]


def employment_type_for(entry: ExperienceEntry) -> tuple[str | None, Confidence]:
    """The stated type when the resume gives one, else inferred from the title; Full-time as a flagged default."""
    stated = entry.employment_type or ""
    for option, pat in _EMPLOYMENT_TYPES:
        if stated and (pat.search(stated) or stated.lower() == option.lower()):
            return option, "high"
    blob = f"{entry.title or ''} | {entry.description or ''}"
    for option, pat in _EMPLOYMENT_TYPES:
        if pat.search(entry.title or ""):
            return option, "medium"
    for option, pat in _EMPLOYMENT_TYPES:
        if option != "Full-time" and pat.search(blob):
            return option, "medium"
    if entry.title or entry.organization:
        return "Full-time", "low"
    return None, "low"


def duration_years(entry: ExperienceEntry, today: date | None = None) -> float | None:
    ref = today or date.today()
    start = _to_month_index(entry.start_date, is_end=False)
    end = (ref.year * 12 + ref.month - 1) if entry.is_current or not entry.end_date else _to_month_index(entry.end_date, True)
    if start is None or end is None or end < start:
        return None
    return round(max(end - start, 0) / 12.0, 1)


# --- phone / age ---------------------------------------------------------------

def phone_10(phone: str | None) -> str | None:
    """Indian 10-digit mobile number (drops +91 / 0); other numbers are returned as digits."""
    if not phone:
        return None
    digits = re.sub(r"\D", "", phone)
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits or None


def age_on(dob: str | None, today: date | None = None) -> int | None:
    if not dob:
        return None
    try:
        d = date.fromisoformat(dob)
    except ValueError:
        return None
    ref = today or date.today()
    return ref.year - d.year - ((ref.month, ref.day) < (d.month, d.day))


# --- form models (camelCase JSON, matching the spec's UserProfile) -----------------

class _Camel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, serialize_by_alias=True)


class PersonalInfoForm(_Camel):
    full_name: str | None = None
    email: str | None = None
    phone_number: str | None = Field(default=None, description="10 digits, without +91")
    date_of_birth: str | None = Field(default=None, description="YYYY-MM-DD")
    gender: str | None = Field(default=None, description="Male, Female, Other or PreferNotToSay")
    current_city: str | None = None
    state: str | None = None
    willing_to_relocate: bool | None = None


class MarksForm(_Camel):
    value: float
    scale: Literal["10", "100", "4", "5"]


class EducationForm(_Camel):
    id: str
    level: str
    degree: str = Field(description="Dropdown value; Other when the degree is not listed")
    degree_text: str | None = Field(default=None, description="The degree as written in the resume")
    stream: str | None = None
    stream_other: str | None = Field(default=None, description='Free text when stream is "Other"')
    university: str | None = Field(default=None, description="Institute / college / school name")
    affiliated_to: str | None = Field(default=None, description="Affiliating university or school board")
    university_category: str | None = None
    start_year: int | None = None
    graduation_year: int | None = None
    currently_pursuing: bool = False
    marks_or_cgpa: MarksForm | None = None
    specialization: str | None = None


class ExperienceForm(_Camel):
    id: str
    job_title: str | None = None
    organization: str | None = None
    sector: str | None = None
    employment_type: str | None = None
    start_date: str | None = Field(default=None, description="YYYY-MM (or YYYY)")
    end_date: str | None = None
    is_current_job: bool = False
    duration_in_years: float | None = None
    responsibilities: str | None = None


class EligibilityForm(_Camel):
    """Manual-only (Tier 4): never auto-filled. See ``FormFill.suggestions``."""

    category: str | None = None
    pwd_status: dict[str, object] | None = None
    is_ex_serviceman: bool | None = None
    service_start_date: str | None = None
    service_end_date: str | None = None
    is_widow: bool | None = None
    is_government_servant: bool | None = None
    government_department: str | None = None


class LanguageForm(_Camel):
    language: str
    proficiency: str | None = None


class CertificationForm(_Camel):
    name: str
    issuing_organization: str | None = None
    issue_year: int | None = None
    expiry_year: int | None = None


class LanguagesAndSkillsForm(_Camel):
    languages: list[LanguageForm] = Field(default_factory=list)
    certifications: list[CertificationForm] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)


class ExamForm(_Camel):
    name: str
    year: int | None = None
    score_or_rank: str | None = None


class AdditionalQualificationsForm(_Camel):
    publications: list[str] = Field(default_factory=list)
    awards: list[str] = Field(default_factory=list)
    affiliations: list[str] = Field(default_factory=list)
    patents: list[str] = Field(default_factory=list)
    competitive_exams: list[ExamForm] = Field(
        default_factory=list, description="NET, GATE, SET, NEET PG, ... (used by the eligibility checks)")
    additional_info: str | None = None


class ComputedForm(_Camel):
    age: int | None = None
    total_experience: float | None = None
    highest_qualification: str | None = None


class ProfileForm(_Camel):
    personal_info: PersonalInfoForm = Field(default_factory=PersonalInfoForm)
    education: list[EducationForm] = Field(default_factory=list)
    experience: list[ExperienceForm] = Field(default_factory=list)
    eligibility: EligibilityForm = Field(default_factory=EligibilityForm)
    languages_and_skills: LanguagesAndSkillsForm = Field(default_factory=LanguagesAndSkillsForm)
    additional_qualifications: AdditionalQualificationsForm = Field(default_factory=AdditionalQualificationsForm)
    computed: ComputedForm = Field(default_factory=ComputedForm)


class FormFill(_Camel):
    """The pre-filled form plus what the user should check."""

    form: ProfileForm
    confidence: dict[str, Confidence] = Field(
        default_factory=dict, description='Field path ("education.0.degree") -> high / medium / low')
    needs_verification: list[str] = Field(default_factory=list, description="Paths with medium or low confidence")
    missing_required: list[str] = Field(default_factory=list, description="Required paths the resume did not fill")
    suggestions: dict[str, str] = Field(
        default_factory=dict, description="Values stated in the resume for manual-only fields (e.g. category)")
    warnings: list[str] = Field(default_factory=list)


# --- build -----------------------------------------------------------------------

_DEGREE_RANK = {
    "10th": 1, "12th": 2, "Diploma": 3, "B.A": 4, "B.Sc": 4, "B.Tech": 4, "B.Com": 4, "B.Ed": 4, "BCA": 4,
    "B.Pharm": 4, "M.A": 5, "M.Sc": 5, "M.Tech": 5, "M.Com": 5, "M.Ed": 5, "MBA": 5, "MCA": 5, "M.Pharm": 5,
    "PhD": 6, "Post Doc": 7,
}
_LEVEL_RANK = {"10th": 1, "12th": 2, "Other": 2, "Diploma": 3, "Bachelor's": 4, "Master's": 5, "PhD": 6}


def _marks(e: EducationEntry) -> MarksForm | None:
    if e.score is None:
        return None
    if e.score_type == "cgpa":
        scale = e.score_scale or 10.0
        key = {10.0: "10", 4.0: "4", 5.0: "5"}.get(float(scale))
        if key is None:  # unusual scale: convert to percent
            return MarksForm(value=round(e.score / scale * 100.0, 2), scale="100")
        return MarksForm(value=e.score, scale=key)  # type: ignore[arg-type]
    return MarksForm(value=e.score, scale="100")


def _cert_line(name: str, issuer: str | None, year: int | None) -> str:
    return " | ".join(x for x in (name, issuer or "", str(year) if year else "") if x)


def build_form(profile: ResumeProfile, today: date | None = None) -> FormFill:
    ref = today or date.today()
    conf: dict[str, Confidence] = {}
    warnings: list[str] = []
    pi = profile.personal

    # Section 1: personal
    phone = phone_10(pi.phone)
    personal = PersonalInfoForm(
        full_name=pi.full_name, email=pi.email, phone_number=phone, date_of_birth=pi.dob, gender=pi.gender,
        current_city=pi.city, state=pi.state,
    )
    for path, value, level in (
        ("personalInfo.fullName", personal.full_name, "high"),
        ("personalInfo.email", personal.email, "high"),
        ("personalInfo.phoneNumber", phone, "high" if phone and len(phone) == 10 else "medium"),
        ("personalInfo.dateOfBirth", personal.date_of_birth, "medium"),
        ("personalInfo.gender", personal.gender, "medium"),
        ("personalInfo.currentCity", personal.current_city, "medium"),
        ("personalInfo.state", personal.state, "medium"),
    ):
        if value:
            conf[path] = level  # type: ignore[assignment]
    if phone and len(phone) != 10:
        warnings.append(f"Phone number format looks unusual ({pi.phone}). Expected: 10 digits.")
    if pi.email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", pi.email):
        warnings.append(f"The email address looks invalid ({pi.email}). Please check it.")
    age = age_on(pi.dob, ref)
    if pi.dob and age is not None:
        if age < 0:
            warnings.append("Date of birth appears to be a future date. Please verify.")
        elif not 18 <= age <= 70:
            warnings.append(f"Date of birth gives an age of {age}; the form accepts 18 to 70. Please verify.")

    # Section 2: education (lowest to highest, as the form lists them)
    edu_entries = sorted(profile.education, key=lambda e: (_LEVEL_RANK.get(e.level, 0), e.end_year or 0))
    education: list[EducationForm] = []
    for i, e in enumerate(edu_entries):
        option = degree_option(e)
        field, spec_from_field = split_specialization(e.field)
        stream, stream_other = stream_option(field)
        specialization = e.specialization or spec_from_field
        pursuing = e.status == "pursuing"
        item = EducationForm(
            id=f"edu-{i + 1}", level=e.level, degree=option, degree_text=e.degree, stream=stream,
            stream_other=stream_other, university=e.institution or e.university_or_board,
            affiliated_to=e.university_or_board if e.institution and e.university_or_board != e.institution else None,
            university_category=institute_category(e.institution, e.university_or_board) if e.level not in ("10th", "12th") else None,
            start_year=e.start_year, graduation_year=e.end_year, currently_pursuing=pursuing,
            marks_or_cgpa=_marks(e), specialization=specialization,
        )
        education.append(item)
        p = f"education.{i}"
        conf[f"{p}.degree"] = "high" if option != "Other" or e.level == "Other" and e.degree else "medium"
        for name, value, level in (
            ("stream", stream, "high" if stream and stream != "Other" else "medium"),
            ("university", item.university, "high" if e.institution else "medium"),
            ("affiliatedTo", item.affiliated_to, "medium"),
            ("universityCategory", item.university_category, "medium"),
            ("startYear", item.start_year, "high"),
            ("graduationYear", item.graduation_year, "high"),
            ("marksOrCgpa", item.marks_or_cgpa, "medium"),
            ("specialization", specialization, "medium"),
        ):
            if value not in (None, ""):
                conf[f"{p}.{name}"] = level  # type: ignore[assignment]
        if e.end_year and e.end_year > ref.year and not pursuing:
            warnings.append(f"{e.degree or e.level}: graduation year {e.end_year} is in the future. Please verify.")
        if e.score is not None and e.score_type == "percent" and not 0 <= e.score <= 100:
            warnings.append(f"{e.degree or e.level}: marks {e.score} are outside 0-100. Please verify.")
    years = [(e.level, e.end_year) for e in edu_entries if e.end_year and e.level != "Other"]
    for (lv_a, y_a), (lv_b, y_b) in zip(years, years[1:]):
        if _LEVEL_RANK[lv_b] > _LEVEL_RANK[lv_a] and y_b < y_a:
            warnings.append("Education years are not in chronological order. Please verify.")
            break
    if len(education) > 5:
        warnings.append(f"We found {len(education)} education entries; the form keeps up to 5. Please review.")

    # Section 3: experience
    experience: list[ExperienceForm] = []
    for i, x in enumerate(profile.experience):
        etype, etype_conf = employment_type_for(x)
        sector = sector_for(x)
        item = ExperienceForm(
            id=f"exp-{i + 1}", job_title=x.title, organization=x.organization, sector=sector,
            employment_type=etype, start_date=x.start_date, end_date=None if x.is_current else x.end_date,
            is_current_job=x.is_current, duration_in_years=duration_years(x, ref),
            responsibilities=(x.description or None) and x.description[:500],  # type: ignore[index]
        )
        experience.append(item)
        p = f"experience.{i}"
        for name, value, level in (
            ("jobTitle", item.job_title, "high"),
            ("organization", item.organization, "high"),
            ("sector", sector, "medium"),
            ("employmentType", etype, etype_conf),
            ("startDate", item.start_date, "high"),
            ("endDate", item.end_date, "high"),
            ("responsibilities", item.responsibilities, "medium"),
        ):
            if value not in (None, ""):
                conf[f"{p}.{name}"] = level  # type: ignore[assignment]
        if x.start_date and x.end_date and not x.is_current and x.end_date < x.start_date:
            warnings.append(f"{x.title or 'A job'}: end date is before start date. Please verify.")
        for label, d in (("start", x.start_date), ("end", x.end_date)):
            if d and d[:4].isdigit() and int(d[:4]) > ref.year:
                warnings.append(f"{x.title or 'A job'}: {label} date {d} is in the future. Please verify.")
    total = profile.total_experience_years
    if total is not None and total > 50:
        warnings.append(f"Total experience is {total} years. Is this correct?")
    finished = [e.end_year for e in profile.education if e.end_year and e.status != "pursuing"
                and e.level in ("Bachelor's", "Master's", "PhD", "Diploma")]
    jobs = [x for x in profile.experience if x.start_date and not _EXCLUDED_FROM_TOTAL.search(f"{x.title} {x.description}")
            and not re.search(r"\b(fellow|jrf|srf|research\s+scholar|resident)\b", x.title or "", _I)]
    if finished and jobs and min(int(x.start_date[:4]) for x in jobs) < min(finished):  # type: ignore[index]
        warnings.append("Work experience starts before your first degree was completed. Please verify the dates.")

    # Section 6: languages & skills
    proficiency = {ls.name: ls.proficiency for ls in profile.language_skills}
    languages = [LanguageForm(language=name, proficiency=proficiency.get(name)) for name in profile.languages]
    for ls in profile.language_skills:
        if ls.name not in profile.languages:
            languages.append(LanguageForm(language=ls.name, proficiency=ls.proficiency))
    certs = [CertificationForm(name=c.name, issuing_organization=c.issuer, issue_year=c.year, expiry_year=c.expiry_year)
             for c in profile.certifications]
    skills = profile.skills[:_MAX_SKILLS]
    if len(profile.skills) > _MAX_SKILLS:
        warnings.append(f"We found {len(profile.skills)} skills; the first {_MAX_SKILLS} were filled. Please review.")
    for i, lang in enumerate(languages):
        conf[f"languagesAndSkills.languages.{i}"] = "medium"
    if certs:
        conf["languagesAndSkills.certifications"] = "medium"
    if skills:
        conf["languagesAndSkills.skills"] = "medium"

    # Section 7: additional
    additional = AdditionalQualificationsForm(
        publications=profile.publications, awards=profile.awards, affiliations=profile.affiliations,
        patents=profile.patents,
        competitive_exams=[ExamForm(name=x.name, year=x.year, score_or_rank=x.score_or_rank) for x in profile.exams],
    )
    for name in ("publications", "awards", "affiliations", "patents", "competitiveExams"):
        if getattr(additional, re.sub(r"([A-Z])", lambda m: "_" + m.group(1).lower(), name)):
            conf[f"additionalQualifications.{name}"] = "medium"

    # Section 8: computed
    highest = max((ed.degree for ed in education if not ed.currently_pursuing and ed.degree != "Other"),
                  key=lambda d: _DEGREE_RANK.get(d, 0), default=None)
    if highest is None:
        top = max((ed for ed in education if not ed.currently_pursuing), key=lambda ed: _LEVEL_RANK.get(ed.level, 0), default=None)
        highest = (top.degree_text or top.level) if top else None
    computed = ComputedForm(age=age if age is not None and age >= 0 else None, total_experience=total,
                            highest_qualification=highest)

    # Tier 4 (manual only): offer what the resume states as suggestions.
    suggestions: dict[str, str] = {}
    if pi.category:
        suggestions["eligibility.category"] = pi.category
    if pi.is_pwbd is not None:
        suggestions["eligibility.pwdStatus.isPwd"] = "Yes" if pi.is_pwbd else "No"

    form = ProfileForm(
        personal_info=personal, education=education, experience=experience,
        languages_and_skills=LanguagesAndSkillsForm(languages=languages, certifications=certs, skills=skills),
        additional_qualifications=additional, computed=computed,
    )

    missing: list[str] = [
        f"personalInfo.{name}" for name, value in (
            ("fullName", personal.full_name), ("email", personal.email), ("phoneNumber", personal.phone_number),
            ("dateOfBirth", personal.date_of_birth), ("gender", personal.gender))
        if not value
    ]
    if not education:
        missing.append("education")
    for i, ed in enumerate(education):
        for name, value in (("degree", ed.degree), ("stream", ed.stream if ed.level not in ("10th",) else "n/a"),
                            ("university", ed.university), ("graduationYear", ed.graduation_year)):
            if not value:
                missing.append(f"education.{i}.{name}")
    missing.append("eligibility.category")

    return FormFill(
        form=form,
        confidence=conf,
        needs_verification=[p for p, c in conf.items() if c != "high"],
        missing_required=missing,
        suggestions=suggestions,
        warnings=warnings,
    )
