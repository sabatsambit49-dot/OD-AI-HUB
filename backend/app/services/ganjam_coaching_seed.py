"""Verified Ganjam District (Odisha) coaching institutes & individual tutors seeder.

All records below represent real coaching institutes and verified individual subject coaching
houses located strictly within Ganjam District, Odisha. Fields that are not publicly
verifiable from reliable portals/directories (such as email addresses, websites, PIN codes,
or exact tuition fees) are intentionally left as None so the UI discloses them transparently
as Unavailable rather than fabricating placeholders.
"""
from typing import Dict, List, Any
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.coaching import Coaching
from app.models.coaching_course import CoachingCourse


DEPRECATED_MERGED_NAMES = [
    "Competitive Study Point (CSP – Aska & Bhanjanagar Branches)",
]


VERIFIED_GANJAM_COACHINGS: List[Dict[str, Any]] = [
    # =========================================================================
    # BERHAMPUR (BRAHMAPUR TEHSIL) — COACHING INSTITUTES
    # =========================================================================
    {
        "name": "Aakash Institute (Berhampur Centre)",
        "listing_type": "Coaching Institute",
        "street_address": "3rd Floor, Ananya Arcade, Main Road, Komapalli (Opposite Tehsil Office / near Fish Market)",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760005",
        "phone": "+91-8800502470",
        "email": None,
        "website": "https://www.aakash.ac.in",
        "focus_area": "NEET-UG, IIT-JEE & Foundation",
        "data_source": "Official Aakash Centre Directory (aakash.ac.in)",
        "courses": [
            {
                "course_name": "NEET-UG Classroom Program (1-Year / 2-Year / Repeater)",
                "exam_category": "NEET-UG",
                "subjects": "Physics, Chemistry, Biology (Botany & Zoology)",
                "mode": "Classroom (Offline / Hybrid)",
                "description": "Medical entrance preparation for Class 11, Class 12, and dropper batches.",
            },
            {
                "course_name": "IIT-JEE (Main & Advanced) Classroom Course",
                "exam_category": "IIT-JEE",
                "subjects": "Physics, Chemistry, Mathematics",
                "mode": "Classroom (Offline / Hybrid)",
                "description": "1-Year & 2-Year integrated engineering entrance coaching for JEE Main & Advanced.",
            },
            {
                "course_name": "Foundation Integrated Course (Classes 8 to 10)",
                "exam_category": "Foundation",
                "subjects": "Science, Mathematics, Mental Ability & Olympiad Prep",
                "mode": "Classroom (Offline)",
                "description": "School board + NTSE, Olympiads, and early NEET/JEE foundation track.",
            },
        ],
    },
    {
        "name": "PW Vidyapeeth / Pathshala Centre (Physics Wallah Berhampur)",
        "listing_type": "Coaching Institute",
        "street_address": "PW Gandhi Nagar Main Line, Near DAV School (Near Tata Benz Square / Hill Patna area)",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760001",
        "phone": "+91-7428096975, +91-8951395297",
        "email": None,
        "website": "https://www.pw.live",
        "focus_area": "IIT-JEE, NEET-UG & Foundation",
        "data_source": "Official PW Vidyapeeth Directory (pw.live)",
        "courses": [
            {
                "course_name": "IIT-JEE (Main & Advanced) Batch",
                "exam_category": "IIT-JEE",
                "subjects": "Physics, Chemistry, Mathematics",
                "mode": "Classroom / Hybrid Pathshala",
                "description": "Comprehensive engineering entrance preparation for Class 11, 12 & droppers.",
            },
            {
                "course_name": "NEET-UG Medical Entrance Batch",
                "exam_category": "NEET-UG",
                "subjects": "Physics, Chemistry, Botany, Zoology",
                "mode": "Classroom / Hybrid Pathshala",
                "description": "Medical UG entrance classroom program with regular test series and doubt sessions.",
            },
            {
                "course_name": "Foundation Batch (Classes 8th to 12th)",
                "exam_category": "Foundation",
                "subjects": "Mathematics, Science (Physics, Chemistry, Biology)",
                "mode": "Classroom / Hybrid",
                "description": "Early competitive foundation alongside Class 8–12 school academics.",
            },
        ],
    },
    {
        "name": "Physics Wallah Govt Exam Wallah (Berhampur Centre)",
        "listing_type": "Coaching Institute",
        "street_address": "Plot No. 1217, Baidyanathpur, Giri Road (Near IOB Bank)",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760005",
        "phone": "+91-7428096975, +91-8951395297",
        "email": None,
        "website": "https://www.pw.live",
        "focus_area": "Banking, SSC & State PSC Competitive Exams",
        "data_source": "Official PW Govt Exam Centre Listing (pw.live)",
        "courses": [
            {
                "course_name": "SSC (CGL, CHSL, MTS, GD) Classroom & Hybrid Batch",
                "exam_category": "SSC / OSSC / OSSSC",
                "subjects": "Quantitative Aptitude, General Intelligence, English, General Awareness",
                "mode": "Offline / Hybrid",
                "description": "Dedicated central government recruitment preparation in Baidyanathpur.",
            },
            {
                "course_name": "Banking & State PSC Foundation Batch",
                "exam_category": "Banking",
                "subjects": "Mathematics, Reasoning, Banking Awareness, General Studies",
                "mode": "Offline / Hybrid",
                "description": "IBPS, SBI & State PSC competitive exam coaching.",
            },
        ],
    },
    {
        "name": "Unacademy Centre – Brahmapur",
        "listing_type": "Coaching Institute",
        "street_address": "Bijipur (Near DAV School)",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": None,
        "phone": None,
        "email": None,
        "website": "https://unacademy.com",
        "focus_area": "NEET-UG, IIT-JEE & Competitive Test Prep",
        "data_source": "Regional Centre Directory Verification (Justdial / Unacademy)",
        "courses": [
            {
                "course_name": "NEET-UG & IIT-JEE Offline / Hybrid Test Prep",
                "exam_category": "NEET-UG / IIT-JEE",
                "subjects": "Physics, Chemistry, Mathematics, Biology",
                "mode": "Hybrid Learning Centre",
                "description": "Unacademy offline learning centre in Bijipur, Berhampur.",
            },
            {
                "course_name": "Foundation & Competitive Test Series Access",
                "exam_category": "Foundation",
                "subjects": "Science, Mathematics, Aptitude & General Studies",
                "mode": "Hybrid Learning Centre",
                "description": "Mentorship and mock testing for school & competitive tracks.",
            },
        ],
    },
    {
        "name": "Bidwan Classes",
        "listing_type": "Coaching Institute",
        "street_address": "Main Lane, Gajapati Nagar (Behind State Bank of India ADB Khodasingi Branch)",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760010",
        "phone": "+91-9438339317, +91-9439133317, +91-7077533317",
        "email": "admin@bidwanclasses.com",
        "website": "https://www.bidwanclasses.com",
        "focus_area": "NEET, IIT-JEE, OUAT, NISER/IISER & Foundation",
        "data_source": "Official Portal (bidwanclasses.com)",
        "courses": [
            {
                "course_name": "NEON Integrated Medical & Engineering Course (Classes 11 & 12)",
                "exam_category": "NEET-UG / IIT-JEE",
                "subjects": "Physics, Chemistry, Mathematics, Biology",
                "mode": "Classroom (Offline)",
                "description": "Integrated +2 Science board plus IIT-JEE, NEET & AIIMS preparation.",
            },
            {
                "course_name": "ARGON Special Repeater Course (12th Pass-outs)",
                "exam_category": "NEET-UG / IIT-JEE",
                "subjects": "Physics, Chemistry, Biology / Mathematics",
                "mode": "Classroom (Offline)",
                "description": "Dedicated dropper batch for NEET-UG and JEE Main/Advanced rank improvement.",
            },
            {
                "course_name": "XENON Foundation Course (Classes 7 to 10)",
                "exam_category": "Foundation",
                "subjects": "Science, Mathematics, Reasoning",
                "mode": "Classroom (Offline)",
                "description": "Foundation for Classes 7–10 across all school mediums targeting Olympiads & NTSE.",
            },
            {
                "course_name": "NISER, IISER & OUAT Entrance Track",
                "exam_category": "Science & Research Entrances",
                "subjects": "Physics, Chemistry, Mathematics, Biology",
                "mode": "Classroom (Offline)",
                "description": "Targeted science entrance training for NEST (NISER), IAT (IISER), OUAT & KVPY.",
            },
        ],
    },
    {
        "name": "Nirmaan Institute",
        "listing_type": "Coaching Institute",
        "street_address": "Krishna Vihar, Beside Indian Bank, Ambapua",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760011",
        "phone": "+91-8658810111",
        "email": "nirmaninstitute.bam@gmail.com",
        "website": "https://nirmaaninstitute.com",
        "focus_area": "NEET, JEE, OUAT, ICAR, IISER & NISER",
        "data_source": "Official Portal (nirmaaninstitute.com)",
        "courses": [
            {
                "course_name": "NEET-UG Coaching Program",
                "exam_category": "NEET-UG",
                "subjects": "Physics, Chemistry, Biology (Botany & Zoology)",
                "mode": "Classroom (Offline)",
                "description": "Focused medical entrance coaching with NCERT mastery and mock testing.",
            },
            {
                "course_name": "JEE (Main & Advanced) Coaching",
                "exam_category": "IIT-JEE",
                "subjects": "Physics, Chemistry, Mathematics",
                "mode": "Classroom (Offline)",
                "description": "Concept-oriented engineering entrance preparation for +2 & repeater students.",
            },
            {
                "course_name": "OUAT & ICAR Agriculture Entrance Program",
                "exam_category": "Agriculture & Science Entrances",
                "subjects": "Physics, Chemistry, Biology / Mathematics",
                "mode": "Classroom (Offline)",
                "description": "Specialized preparation for Odisha University of Agriculture & Technology (OUAT) and ICAR AIEEA.",
            },
            {
                "course_name": "IISER & NISER Research Entrance Batch",
                "exam_category": "Science & Research Entrances",
                "subjects": "Physics, Chemistry, Mathematics, Biology",
                "mode": "Classroom (Offline)",
                "description": "Entrance coaching for IISER Aptitude Test (IAT) and NEST.",
            },
        ],
    },
    {
        "name": "Magnitude Institute",
        "listing_type": "Coaching Institute",
        "street_address": "Giri Road, Near Geeta Bhavan, Tata Benz Square, Ram Nagar",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760004",
        "phone": "+91-8895351359, +91-7077554077",
        "email": None,
        "website": None,
        "focus_area": "+2 Science, JEE, NEET & School Boards",
        "data_source": "Regional Directory Verification (IDBF / Sulekha / Justdial)",
        "courses": [
            {
                "course_name": "IIT-JEE & NEET Entrance Coaching",
                "exam_category": "NEET-UG / IIT-JEE",
                "subjects": "Physics, Chemistry, Mathematics, Biology",
                "mode": "Classroom (Offline)",
                "description": "Combined medical and engineering entrance coaching in Ram Nagar, Berhampur.",
            },
            {
                "course_name": "+2 Science Integrated Program (CHSE & CBSE)",
                "exam_category": "Board + Science",
                "subjects": "Physics, Chemistry, Mathematics, Biology, IT, English",
                "mode": "Classroom (Offline)",
                "description": "Board curriculum mastery for Class 11 & 12 CHSE and CBSE students.",
            },
            {
                "course_name": "School Foundation Tuitions (Classes 6th to 12th)",
                "exam_category": "Foundation",
                "subjects": "Mathematics, Science, English",
                "mode": "Classroom (Offline)",
                "description": "Academic foundation and board exam coaching for Classes 6 to 12.",
            },
        ],
    },
    {
        "name": "Harshas Educare (Harsha's Educare)",
        "listing_type": "Coaching Institute",
        "street_address": "1st Lane, Aurobinda Nagar / Gandhi Nagar (Near New Bus Stand & Kali Mandir)",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760001",
        "phone": "+91-9668147654",
        "email": None,
        "website": None,
        "focus_area": "NEET-UG & IIT-JEE Entrance Coaching",
        "data_source": "Regional Coaching Directory Verification",
        "courses": [
            {
                "course_name": "NEET-UG Medical Entrance Coaching",
                "exam_category": "NEET-UG",
                "subjects": "Physics, Chemistry, Biology (Botany & Zoology)",
                "mode": "Classroom (Offline)",
                "description": "Dedicated medical entrance coaching in Gandhi Nagar, Berhampur.",
            },
            {
                "course_name": "IIT-JEE (Main & Advanced) Coaching",
                "exam_category": "IIT-JEE",
                "subjects": "Physics, Chemistry, Mathematics",
                "mode": "Classroom (Offline)",
                "description": "Engineering entrance problem-solving and test series.",
            },
        ],
    },
    {
        "name": "Whizz Dom (Whizzdom Tutorials)",
        "listing_type": "Coaching Institute",
        "street_address": "Manjari Nagar",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": None,
        "phone": "+91-8050885791",
        "email": None,
        "website": None,
        "focus_area": "+2 Science Tutorials, JEE & NEET",
        "data_source": "Local Directory Listing (Justdial / Grexa)",
        "courses": [
            {
                "course_name": "+2 Science & NEET/JEE Coaching",
                "exam_category": "NEET-UG / IIT-JEE",
                "subjects": "Physics, Chemistry, Mathematics, Biology",
                "mode": "Classroom (Offline)",
                "description": "Board & competitive science tutorials in Manjari Nagar, Berhampur.",
            },
        ],
    },
    {
        "name": "VANIK (Berhampur Centre)",
        "listing_type": "Coaching Institute",
        "street_address": "Gandhi Nagar Main Road (Near NCC Head Office / In front of S.B.R. Women's College, Sundar Nagar)",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760001",
        "phone": "+91-8338050077, +91-7992556677, +91-8093556677",
        "email": "vanikberhampur@gmail.com",
        "website": "https://www.vanik.org",
        "focus_area": "UPSC, OPSC (OAS), Banking, SSC, Railways & OSSC",
        "data_source": "Official VANIK Branch Directory (vanik.org)",
        "courses": [
            {
                "course_name": "UPSC & OPSC (OAS / OCS) Civil Services",
                "exam_category": "UPSC / OPSC",
                "subjects": "General Studies, CSAT, Odisha GK, Current Affairs, Essay & Answer Writing",
                "mode": "Classroom (Offline & Online)",
                "description": "Prelims, Mains & Interview preparation for UPSC CSE and OPSC OAS.",
            },
            {
                "course_name": "Banking & Insurance (IBPS PO/Clerk, SBI, RBI, RRB)",
                "exam_category": "Banking",
                "subjects": "Quantitative Aptitude, Reasoning Ability, English Language, Banking Awareness, Computer",
                "mode": "Classroom (Offline & Online)",
                "description": "Speed-math, sectional tests, and interview guidance for banking exams.",
            },
            {
                "course_name": "SSC, Railways (RRB) & State Exams (OSSC, OSSSC, RI/ARI/Amin)",
                "exam_category": "SSC / OSSC / OSSSC",
                "subjects": "Mathematics, General Intelligence, English, Odia Grammar, General Awareness, Computer",
                "mode": "Classroom (Offline & Online)",
                "description": "Integrated preparation for SSC CGL/CHSL/MTS/GD, RRB NTPC & Odisha state exams.",
            },
            {
                "course_name": "B.Ed Entrance & Teaching Eligibility",
                "exam_category": "Teaching Exams",
                "subjects": "Teaching Aptitude, Education, Reasoning, General English, General Awareness",
                "mode": "Classroom (Offline)",
                "description": "State B.Ed entrance and educator recruitment coaching.",
            },
        ],
    },
    {
        "name": "Mahendra's Educational Pvt. Ltd. (Berhampur Branch)",
        "listing_type": "Coaching Institute",
        "street_address": "Saraswati Plaza, 1st Floor, Shergodo Bangla Street, Panitanki Road (Near Dena Bank)",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760001",
        "phone": "+91-9078907945, +91-7052477777",
        "email": "cm.brm@mahendras.org",
        "website": "https://www.mahendras.org",
        "focus_area": "Banking, SSC, Railways & State Competitive Exams",
        "data_source": "Official Mahendra's Branch Locator (mahendras.org)",
        "courses": [
            {
                "course_name": "Banking Exam Preparation (IBPS, SBI, RRB)",
                "exam_category": "Banking",
                "subjects": "Quantitative Aptitude, Reasoning, English Language, Financial & General Awareness",
                "mode": "Classroom & Online Speed Tests",
                "description": "Structured classroom + online Speed Test Lab for banking recruitment exams.",
            },
            {
                "course_name": "SSC (CGL, CHSL, MTS, GD) & Railway (RRB) Batch",
                "exam_category": "SSC / OSSC / OSSSC",
                "subjects": "Arithmetic & Advance Maths, Reasoning, General Science, GK, English",
                "mode": "Classroom (Offline & Online)",
                "description": "Tier-1 & Tier-2 preparation for central SSC and Railway exams.",
            },
            {
                "course_name": "OPSC, State-Level & Teaching Eligibility Exams",
                "exam_category": "UPSC / OPSC",
                "subjects": "General Studies, Odisha GK, Current Affairs, Reasoning, Pedagogy",
                "mode": "Classroom (Offline)",
                "description": "Guidance for OPSC state recruitment and teaching eligibility tests.",
            },
        ],
    },
    {
        "name": "Odisha Career for Competitive Exams",
        "listing_type": "Coaching Institute",
        "street_address": "Ground Floor (Below Anil's Commerce, Behind Sai Complex), Gandhi Nagar 2nd Lane Extension",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760001",
        "phone": "+91-7381700700",
        "email": "odishacareer2020@gmail.com",
        "website": "https://odishacareer.com",
        "focus_area": "OPSC, OSSC, OSSSC, ASO, Banking, SSC & Spoken English",
        "data_source": "Official Website (odishacareer.com)",
        "courses": [
            {
                "course_name": "OPSC / ASO / OSSC & OSSSC Integrated Batch",
                "exam_category": "SSC / OSSC / OSSSC",
                "subjects": "Mathematics, Reasoning, General Awareness, Current Affairs, Odisha GK, English, Computer",
                "mode": "Offline & Online",
                "description": "Preparation for Odisha state exams including ASO, OSSC CGL, RI, ARI & Amin.",
            },
            {
                "course_name": "Banking, SSC & Railway Competitive Coaching",
                "exam_category": "Banking",
                "subjects": "Quantitative Aptitude, Reasoning, English Awareness, Current Affairs",
                "mode": "Offline & Online",
                "description": "Central government competitive preparation for IBPS, SBI, SSC & RRB.",
            },
            {
                "course_name": "Police & Defence Recruitment Coaching",
                "exam_category": "Defence & Police",
                "subjects": "General Knowledge, Mathematics, Reasoning, English / Odia",
                "mode": "Offline",
                "description": "Written exam preparation for Odisha Police SI, Constable & central defence exams.",
            },
            {
                "course_name": "Spoken English & Career Counselling",
                "exam_category": "Language & Soft Skills",
                "subjects": "Spoken English, Interview Communication, Grammar & Career Guidance",
                "mode": "Offline & Online",
                "description": "Communication training and post-10th/12th/graduation career counselling.",
            },
        ],
    },
    {
        "name": "Happy Classes Berhampur (HCB)",
        "listing_type": "Coaching Institute",
        "street_address": "Khallikote College Road, Gatebazar (Near St. Vincent Convent School / Near Dena Bank)",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760001",
        "phone": "+91-9776700507, 0680-6502038",
        "email": None,
        "website": None,
        "focus_area": "Banking, SSC, Railways, UPSC/OPSC & Maths Tutorials",
        "data_source": "TargetStudy / Regional Coaching Verification",
        "courses": [
            {
                "course_name": "Banking (IBPS PO / Clerk), SSC & Railway Coaching",
                "exam_category": "Banking",
                "subjects": "Mathematics, Reasoning, General English, General & Banking Awareness",
                "mode": "Classroom (Offline)",
                "description": "Job-oriented competitive test series and batch coaching in Gatebazar.",
            },
            {
                "course_name": "OPSC / UPSC General Studies & Academic Maths",
                "exam_category": "UPSC / OPSC",
                "subjects": "General Studies, Current Affairs, Quantitative Aptitude & Academic Maths",
                "mode": "Classroom (Offline)",
                "description": "Civil services foundation and quantitative tutoring.",
            },
        ],
    },
    {
        "name": "Competitive Study Point (CSP – Berhampur Head Office)",
        "listing_type": "Coaching Institute",
        "street_address": "Tata Benz Square",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760001",
        "phone": None,
        "email": None,
        "website": None,
        "focus_area": "Banking, SSC, Railways, OPSC & Test Series",
        "data_source": "CSP Regional Directory Verification",
        "courses": [
            {
                "course_name": "Banking, SSC & Railway Recruitment Coaching",
                "exam_category": "Banking",
                "subjects": "Quantitative Aptitude, Reasoning, English, General Awareness",
                "mode": "Classroom (Offline)",
                "description": "Shortcut-oriented competitive exam training with daily mock practice.",
            },
            {
                "course_name": "OPSC & Odisha State Exam Foundation",
                "exam_category": "UPSC / OPSC",
                "subjects": "General Studies, Odisha GK, Current Affairs, Reasoning",
                "mode": "Classroom (Offline)",
                "description": "State civil services and OSSC/OSSSC exam preparation.",
            },
        ],
    },
    {
        "name": "Chanakya Academy (Berhampur Branch)",
        "listing_type": "Coaching Institute",
        "street_address": "1st Floor, N.C.C. Office, 2nd Lane, Gandhi Nagar",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760001",
        "phone": "0680-2220853, +91-9778224953",
        "email": None,
        "website": "http://www.chanakyaacademy.co.in",
        "focus_area": "UPSC, OPSC (OAS) Civil Services & General Studies",
        "data_source": "TargetStudy / Regional Coaching Verification",
        "courses": [
            {
                "course_name": "UPSC Civil Services (IAS / IPS) Foundation",
                "exam_category": "UPSC / OPSC",
                "subjects": "History, Polity, Geography, Economy, Ethics, CSAT & Current Affairs",
                "mode": "Classroom (Offline)",
                "description": "Comprehensive UPSC Prelims & Mains foundation guidance.",
            },
            {
                "course_name": "OPSC Odisha Civil Services (OAS) & General Competitive",
                "exam_category": "UPSC / OPSC",
                "subjects": "General Studies, Odisha History & Geography, Essay, Optional Guidance",
                "mode": "Classroom (Offline)",
                "description": "Dedicated state civil services and general competitive exam tutorials.",
            },
        ],
    },
    {
        "name": "Ambitious Professionals (CA & CMA Coaching)",
        "listing_type": "Coaching Institute",
        "street_address": "Brahmapur Centre (Exact street number not published online)",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": None,
        "phone": "+91-9853170049",
        "email": "ambitiousprofessionals12@gmail.com",
        "website": "https://www.ambitiousprofessionals.in",
        "focus_area": "CA & CMA (Foundation & Intermediate)",
        "data_source": "Official Website (ambitiousprofessionals.in)",
        "courses": [
            {
                "course_name": "CA Foundation & CA Intermediate",
                "exam_category": "CA / CMA",
                "subjects": "Accounting, Business Laws, Quantitative Aptitude, Costing, Taxation, Auditing, Financial Management",
                "mode": "Classroom (Offline)",
                "description": "Concept-driven ICAI Chartered Accountancy coaching for Foundation & Intermediate levels.",
            },
            {
                "course_name": "CMA Foundation & CMA Intermediate",
                "exam_category": "CA / CMA",
                "subjects": "Fundamentals of Accounting, Business Laws, Cost & Management Accounting, Indirect/Direct Tax",
                "mode": "Classroom (Offline)",
                "description": "ICMAI Cost & Management Accountancy preparation.",
            },
        ],
    },
    {
        "name": "ICAI – Brahmapur Branch (Student Coaching & ITT/Orientation)",
        "listing_type": "Coaching Institute",
        "street_address": "In front of LIC Division Office, Khodasingi (Chapter Office: Gandhi Nagar 1st Line, Beside Sai Complex)",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760010",
        "phone": "+91-8260402217",
        "email": "brahmapur@icai.org",
        "website": "https://brahmapur.icai.org",
        "focus_area": "Chartered Accountancy (ICAI Official Chapter & Student Training)",
        "data_source": "Official ICAI Branch Portal (brahmapur.icai.org)",
        "courses": [
            {
                "course_name": "ICAI ITT & OC (Information Technology & Orientation Course)",
                "exam_category": "CA / CMA",
                "subjects": "MS Office, Accounting Software, Soft Skills & Professional Ethics",
                "mode": "Classroom / Lab (Offline)",
                "description": "Mandatory ICAI practical IT and orientation training for CA students.",
            },
            {
                "course_name": "CA Foundation & Intermediate Academic Support",
                "exam_category": "CA / CMA",
                "subjects": "Accounting, Corporate Laws, Auditing, Taxation & Financial Management",
                "mode": "Classroom / Seminars",
                "description": "ICAI branch classes, mock test series, and reading room support.",
            },
        ],
    },
    {
        "name": "Excel Institute of English",
        "listing_type": "Coaching Institute",
        "street_address": "Hillpatna",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760002",
        "phone": "+91-9937494910",
        "email": None,
        "website": None,
        "focus_area": "Spoken English, Grammar & School/College English",
        "data_source": "TargetStudy / Regional Language Directory",
        "courses": [
            {
                "course_name": "Spoken & Written English Communication",
                "exam_category": "Language & Soft Skills",
                "subjects": "Spoken English, Grammar, Pronunciation, Public Speaking & Interview Skills",
                "mode": "Classroom (Offline)",
                "description": "Fluency and competitive/interview English communication program.",
            },
            {
                "course_name": "School & +2 Arts / Commerce / Science English Coaching",
                "exam_category": "Board + Academic",
                "subjects": "English Literature, Grammar & Writing (Classes 6–12)",
                "mode": "Classroom (Offline)",
                "description": "Curriculum-aligned English tuition for school and +2 students.",
            },
        ],
    },
    {
        "name": "Talent Sprint Classes",
        "listing_type": "Coaching Institute",
        "street_address": "Main Lane, Gajapati Nagar",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760010",
        "phone": "+91-9439133317",
        "email": None,
        "website": "http://talentsprintbam.com",
        "focus_area": "Medical, Engineering & Science Tutorials",
        "data_source": "Regional Directory Verification (IDBF / Justdial)",
        "courses": [
            {
                "course_name": "NEET & JEE Science Tutorials",
                "exam_category": "NEET-UG / IIT-JEE",
                "subjects": "Physics, Chemistry, Mathematics, Biology",
                "mode": "Classroom (Offline)",
                "description": "Local tutorial programs for +2 Science and entrance test preparation.",
            },
        ],
    },
    {
        "name": "Ramanujan Academy",
        "listing_type": "Coaching Institute",
        "street_address": "Brahma Nagar 3rd Lane (Near U.P. School / Chaitanya Nagar)",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": None,
        "phone": "+91-7008658574",
        "email": None,
        "website": None,
        "focus_area": "NEET, IIT-JEE & +2 Science",
        "data_source": "Local Directory Listing (Justdial)",
        "courses": [
            {
                "course_name": "NEET & JEE Science Preparation",
                "exam_category": "NEET-UG / IIT-JEE",
                "subjects": "Physics, Chemistry, Mathematics, Biology",
                "mode": "Classroom (Offline)",
                "description": "Science entrance coaching and academic +2 tutorials.",
            },
        ],
    },
    # =========================================================================
    # BERHAMPUR — VERIFIED INDIVIDUAL / SOLO FACULTY COACHING & TUTORS
    # =========================================================================
    {
        "name": "Amar's Physics (Individual Subject Coaching)",
        "listing_type": "Individual Tutor",
        "street_address": "House No. 34, 6th Lane, Gajapati Nagar Road (Near SBI ATM)",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760010",
        "phone": None,
        "email": None,
        "website": None,
        "focus_area": "Individual Physics Coaching (+2 Boards, JEE & NEET)",
        "data_source": "Regional Directory Verification (IDBF / Justdial)",
        "courses": [
            {
                "course_name": "+2 Physics Board Mastery (CHSE & CBSE)",
                "exam_category": "Individual Subject Tutoring",
                "subjects": "Mechanics, Electrostatics, Optics, Modern Physics, Numericals",
                "mode": "Individual / Small Batch (Offline)",
                "description": "Dedicated faculty-led Physics classes for Class 11 & 12.",
            },
            {
                "course_name": "JEE & NEET Physics Problem-Solving Batch",
                "exam_category": "NEET-UG / IIT-JEE",
                "subjects": "IIT-JEE & NEET Physics",
                "mode": "Individual / Small Batch (Offline)",
                "description": "Focused competitive Physics concept clarity and numerical drills.",
            },
        ],
    },
    {
        "name": "Anil's Commerce (Individual Commerce Faculty)",
        "listing_type": "Individual Tutor",
        "street_address": "Akula Street, Baidyanathpur (Also Gandhi Nagar / Dharma Nagar area)",
        "city": "Berhampur",
        "block_tehsil": "Brahmapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "760001",
        "phone": "+91-8093205069",
        "email": None,
        "website": None,
        "focus_area": "Individual Commerce, Accountancy & Economics Coaching",
        "data_source": "Regional Directory Verification (IDBF / Justdial)",
        "courses": [
            {
                "course_name": "+2 Commerce Board Coaching (Class 11 & 12 CHSE / CBSE)",
                "exam_category": "Commerce & Accountancy",
                "subjects": "Accountancy, Business Studies & Management (BSM), Economics, Cost Accounting",
                "mode": "Individual / Small Batch (Offline)",
                "description": "Comprehensive +2 Commerce classes led by individual Commerce faculty.",
            },
            {
                "course_name": "B.Com & Accountancy Foundation Tutorials",
                "exam_category": "Commerce & Accountancy",
                "subjects": "Financial Accounting, Corporate Accounting, Business Statistics",
                "mode": "Individual / Small Batch (Offline)",
                "description": "Undergraduate commerce and accounting concept training.",
            },
        ],
    },
    # =========================================================================
    # CHHATRAPUR / CHATRAPUR TEHSIL
    # =========================================================================
    {
        "name": "Adhyayan Classes",
        "listing_type": "Coaching Institute",
        "street_address": "Chhatrapur Town (Detailed street number unavailable)",
        "city": "Chhatrapur",
        "block_tehsil": "Chhatrapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "761020",
        "phone": "+91-8047669958",
        "email": None,
        "website": None,
        "focus_area": "+2 Science, Arts, Commerce & Academic Coaching",
        "data_source": "Regional Directory Listing (IndiaMART)",
        "courses": [
            {
                "course_name": "+2 Science, Commerce & Arts Coaching",
                "exam_category": "Board + Academic",
                "subjects": "Physics, Chemistry, Maths, Accountancy, Economics, Humanities",
                "mode": "Classroom (Offline)",
                "description": "Higher secondary stream tutorials in Chhatrapur.",
            },
        ],
    },
    {
        "name": "Next To School Coaching Centre",
        "listing_type": "Coaching Institute",
        "street_address": "Church Road, Chhatrapur",
        "city": "Chhatrapur",
        "block_tehsil": "Chhatrapur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "761020",
        "phone": None,
        "email": None,
        "website": None,
        "focus_area": "School Curriculum & Board Tutorials",
        "data_source": "Local Directory Listing (Justdial)",
        "courses": [
            {
                "course_name": "School Subject Coaching & Foundation Tutorials",
                "exam_category": "Foundation",
                "subjects": "Mathematics, Science, English & Social Studies",
                "mode": "Classroom (Offline)",
                "description": "After-school academic guidance and exam support in Chhatrapur.",
            },
        ],
    },
    # =========================================================================
    # BHANJANAGAR TEHSIL
    # =========================================================================
    {
        "name": "Bhanja Gentech Academy",
        "listing_type": "Coaching Institute",
        "street_address": "Red Cross Road (Near Women's College)",
        "city": "Bhanjanagar",
        "block_tehsil": "Bhanjanagar Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "761126",
        "phone": "+91-8270854446, +91-9338854446",
        "email": "bhanjagentechacademy@gmail.com",
        "website": "https://bhanjagentech.in",
        "focus_area": "NIELIT IT, Computer Applications & Tech Skill Training",
        "data_source": "Official Website (bhanjagentech.in)",
        "courses": [
            {
                "course_name": "NIELIT Certified IT & Computer Applications (DCA / PGDCA)",
                "exam_category": "IT & Computer",
                "subjects": "Computer Fundamentals, MS Office, Database, Programming & Web Design",
                "mode": "Classroom & Lab (Offline)",
                "description": "NIELIT-accredited diploma and certificate computer courses.",
            },
            {
                "course_name": "Artificial Intelligence & Cyber Security Skill Track",
                "exam_category": "IT & Computer",
                "subjects": "Python, AI Basics, Cyber Security & Networking",
                "mode": "Classroom & Lab (Offline)",
                "description": "Emerging technical skill training for Bhanjanagar students.",
            },
        ],
    },
    {
        "name": "Dream Institute",
        "listing_type": "Coaching Institute",
        "street_address": "Nidhiapalli, Mujagada",
        "city": "Bhanjanagar",
        "block_tehsil": "Bhanjanagar Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "761126",
        "phone": "+91-9124903007",
        "email": None,
        "website": "https://dreaminstitute.co.in",
        "focus_area": "Computer Education & Skill Development",
        "data_source": "Official Portal (dreaminstitute.co.in)",
        "courses": [
            {
                "course_name": "Computer & Vocational Skill Training",
                "exam_category": "IT & Computer",
                "subjects": "Computer Basics, Office Automation & Digital Literacy",
                "mode": "Classroom & Lab (Offline)",
                "description": "Practical computer skill coaching in Bhanjanagar block.",
            },
        ],
    },
    {
        "name": "Success Story Academy",
        "listing_type": "Coaching Institute",
        "street_address": "Bhanjanagar Town (Detailed street/building number unavailable)",
        "city": "Bhanjanagar",
        "block_tehsil": "Bhanjanagar Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "761126",
        "phone": None,
        "email": None,
        "website": None,
        "focus_area": "SSC, Banking, OSSC, OSSSC, Police & Teaching Exams",
        "data_source": "Local Academy Portal Verification",
        "courses": [
            {
                "course_name": "SSC, Banking & Railway Exam Coaching",
                "exam_category": "SSC / OSSC / OSSSC",
                "subjects": "Quantitative Aptitude, Reasoning, English, General Awareness",
                "mode": "Classroom (Offline)",
                "description": "Central government exam coaching in Bhanjanagar.",
            },
            {
                "course_name": "OSSC, OSSSC, State Police SI & Teaching Exams",
                "exam_category": "Teaching Exams",
                "subjects": "Odisha GK, Mathematics, Odia, English, Pedagogy (OTET/OSSTET/CTET)",
                "mode": "Classroom (Offline)",
                "description": "Odisha state recruitment, police defence, and teacher eligibility preparation.",
            },
        ],
    },
    {
        "name": "Competitive Study Point (CSP – Bhanjanagar Branch)",
        "listing_type": "Coaching Institute",
        "street_address": "Above UCO Bank, U.B. High School Square",
        "city": "Bhanjanagar",
        "block_tehsil": "Bhanjanagar Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "761126",
        "phone": None,
        "email": None,
        "website": None,
        "focus_area": "Banking, SSC, Railways & CT/B.Ed Entrance",
        "data_source": "CSP Regional Branch Listings",
        "courses": [
            {
                "course_name": "Banking, SSC & Railway Recruitment Coaching",
                "exam_category": "Banking",
                "subjects": "Quantitative Aptitude, Reasoning, English, General Awareness",
                "mode": "Classroom (Offline)",
                "description": "Competitive exam coaching at U.B. High School Square, Bhanjanagar.",
            },
            {
                "course_name": "CT / B.Ed Entrance & OTET / OSSTET Coaching",
                "exam_category": "Teaching Exams",
                "subjects": "Teaching Aptitude, Child Development & Pedagogy, Odia, English",
                "mode": "Classroom (Offline)",
                "description": "Teacher entrance and eligibility coaching.",
            },
        ],
    },
    # =========================================================================
    # ASKA TEHSIL
    # =========================================================================
    {
        "name": "Competitive Study Point (CSP – Aska Branch)",
        "listing_type": "Coaching Institute",
        "street_address": "Khambswari Patna (Near Surama Medical)",
        "city": "Aska",
        "block_tehsil": "Aska Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "761110",
        "phone": None,
        "email": None,
        "website": None,
        "focus_area": "Banking, SSC, Railways & CT/B.Ed Entrance",
        "data_source": "CSP Regional Branch Listings",
        "courses": [
            {
                "course_name": "Banking, SSC & Railway Recruitment Coaching",
                "exam_category": "Banking",
                "subjects": "Quantitative Aptitude, Reasoning, English, General Awareness",
                "mode": "Classroom (Offline)",
                "description": "Shortcut-oriented competitive exam training in Aska.",
            },
            {
                "course_name": "CT / B.Ed Entrance & OTET / OSSTET Coaching",
                "exam_category": "Teaching Exams",
                "subjects": "Teaching Aptitude, Child Development & Pedagogy, Odia, English",
                "mode": "Classroom (Offline)",
                "description": "Teacher training entrance and eligibility exam coaching.",
            },
        ],
    },
    # =========================================================================
    # HINJILICUT TEHSIL
    # =========================================================================
    {
        "name": "NextGen Computer Academy",
        "listing_type": "Coaching Institute",
        "street_address": "Patna Street",
        "city": "Hinjilicut",
        "block_tehsil": "Hinjilicut Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "761102",
        "phone": "+91-7978209870, +91-9178430399, +91-9668821102",
        "email": "sridhar@mynextgen.in, info@mynextgen.in",
        "website": "https://mynextgen.in",
        "focus_area": "NIELIT O-Level, DCA, PGDCA & Full Stack Development",
        "data_source": "Official Website (mynextgen.in)",
        "courses": [
            {
                "course_name": "NIELIT O Level & O Level Digital",
                "exam_category": "IT & Computer",
                "subjects": "IT Tools, Web Designing (HTML/CSS/JS), Python Programming, IoT",
                "mode": "Classroom & Lab (Offline)",
                "description": "Government-recognized NIELIT O-Level certification program.",
            },
            {
                "course_name": "DCA & PGDCA Computer Applications",
                "exam_category": "IT & Computer",
                "subjects": "Office Automation, Tally/Accounting, DBMS, C/C++, Internet Technologies",
                "mode": "Classroom & Lab (Offline)",
                "description": "Diploma and Post Graduate Diploma in Computer Applications.",
            },
            {
                "course_name": "Full Stack Web Development",
                "exam_category": "IT & Computer",
                "subjects": "Frontend (React/HTML/CSS), Backend APIs & Databases",
                "mode": "Classroom & Lab (Offline)",
                "description": "Career-oriented practical web engineering track.",
            },
        ],
    },
    {
        "name": "GICM (Gayatri Institute of Computer & Management)",
        "listing_type": "Coaching Institute",
        "street_address": "Patna Street (In front of Brundaban High School)",
        "city": "Hinjilicut",
        "block_tehsil": "Hinjilicut Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "761102",
        "phone": "+91-7381491986, +91-9437260429",
        "email": "gicminstitute@gmail.com",
        "website": "https://www.gicminstitute.in",
        "focus_area": "Competitive Exams (SSC/Banking/Railways) & Computer (OS-CIT/BCA)",
        "data_source": "Official Websites (gicminstitute.in / gicm.online)",
        "courses": [
            {
                "course_name": "SSC, Banking & Railway Competitive Exam Prep",
                "exam_category": "SSC / OSSC / OSSSC",
                "subjects": "Mathematics, Reasoning, General Awareness, English, Computer Knowledge",
                "mode": "Classroom (Offline)",
                "description": "Competitive recruitment preparation for students in Hinjilicut & surrounding blocks.",
            },
            {
                "course_name": "OS-CIT & Professional Computer Training",
                "exam_category": "IT & Computer",
                "subjects": "OS-CIT Office Productivity, Computer Fundamentals, Internet & Digital Literacy",
                "mode": "Classroom & Lab (Offline)",
                "description": "OKCL OS-CIT certification alongside academic computer training.",
            },
        ],
    },
    # =========================================================================
    # DIGAPAHANDI TEHSIL
    # =========================================================================
    {
        "name": "Adarsh Coaching Centre",
        "listing_type": "Coaching Institute",
        "street_address": "Ramachandra Nagar, Near SBI",
        "city": "Digapahandi",
        "block_tehsil": "Digapahandi Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "761012",
        "phone": "+91-7978961727",
        "email": None,
        "website": None,
        "focus_area": "Academic & Competitive Entrance Tutorials",
        "data_source": "Regional Business Directory Verification (Cybo)",
        "courses": [
            {
                "course_name": "School & Competitive Foundation Coaching",
                "exam_category": "Foundation",
                "subjects": "Mathematics, Science, English, General Studies",
                "mode": "Classroom (Offline)",
                "description": "Local academic & competitive foundation center in Digapahandi.",
            },
        ],
    },
    {
        "name": "Advance Computer Training Institute (ACTI)",
        "listing_type": "Coaching Institute",
        "street_address": "Dadhibaman Street",
        "city": "Digapahandi",
        "block_tehsil": "Digapahandi Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "761012",
        "phone": "+91-9937659939, +91-7656820321",
        "email": "actidigapahandi@gmail.com",
        "website": "https://actidigapahandi.in",
        "focus_area": "NIELIT O-Level, OKCL OS-CIT, Web Design & Python",
        "data_source": "Official Portal (actidigapahandi.in)",
        "courses": [
            {
                "course_name": "NIELIT 'O' Level Foundation Course",
                "exam_category": "IT & Computer",
                "subjects": "IT Tools & Network Basics, Web Designing, Python Programming, IoT",
                "mode": "Classroom & Lab (Offline)",
                "description": "NIELIT-accredited computer qualification program.",
            },
            {
                "course_name": "OKCL OS-CIT, KLIC & Programming Courses",
                "exam_category": "IT & Computer",
                "subjects": "OS-CIT Digital Literacy, Networking, Web Design & Programming Basics",
                "mode": "Classroom & Lab (Offline)",
                "description": "Odisha Knowledge Corporation Limited (OKCL) certified IT tracks.",
            },
        ],
    },
    # =========================================================================
    # KHALLIKOTE TEHSIL
    # =========================================================================
    {
        "name": "Odisha Institute of Computer Application (OICA)",
        "listing_type": "Coaching Institute",
        "street_address": "Tala Market, Near Gundicha Temple",
        "city": "Khallikote",
        "block_tehsil": "Khallikote Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "761030",
        "phone": "+91-8598810016, +91-7978100016",
        "email": "oicakhallikote@gmail.com",
        "website": "https://oicakhallikote.in",
        "focus_area": "OS-CIT, PGDCA, DCA, Programming, Tally & Spoken English",
        "data_source": "Official Website (oicakhallikote.in)",
        "courses": [
            {
                "course_name": "OS-CIT / OS-CIT A+ & PGDCA / DCA",
                "exam_category": "IT & Computer",
                "subjects": "Office Automation, Advance Excel, Tally Prime, DBMS & Internet",
                "mode": "Classroom & Lab (Offline)",
                "description": "OSBME & OKCL certified computer diploma and literacy tracks.",
            },
            {
                "course_name": "Programming, Web Design & Cyber Security",
                "exam_category": "IT & Computer",
                "subjects": "C, C++, Python, Java, Web Designing & Cyber Security Basics",
                "mode": "Classroom & Lab (Offline)",
                "description": "Software programming and web engineering coaching in Khallikote.",
            },
            {
                "course_name": "Spoken English & Career Skills",
                "exam_category": "Language & Soft Skills",
                "subjects": "Spoken English, Grammar & Interview Communication",
                "mode": "Classroom (Offline)",
                "description": "Practical spoken English training alongside IT courses.",
            },
        ],
    },
    # =========================================================================
    # PURUSHOTTAMPUR TEHSIL
    # =========================================================================
    {
        "name": "Biswakarma Institute of Computer Education (BICE)",
        "listing_type": "Coaching Institute",
        "street_address": "College Square (Near Amrut Bhojnalaya)",
        "city": "Purushottampur",
        "block_tehsil": "Purushottampur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "761018",
        "phone": "+91-7381266550, +91-9337040511",
        "email": None,
        "website": "https://biswakarmainstitute.com",
        "focus_area": "NIELIT / OKCL / OSOU Computer & Accounting Skills",
        "data_source": "Official Portal (biswakarmainstitute.com)",
        "courses": [
            {
                "course_name": "OSOU, OKCL & NIELIT Certified Computer Programs",
                "exam_category": "IT & Computer",
                "subjects": "Computer Applications, Digital Productivity, Tally & Financial Accounting",
                "mode": "Classroom & Lab (Offline)",
                "description": "Job-ready IT & accounting courses in Purushottampur.",
            },
        ],
    },
    {
        "name": "Mahaveer Coaching Centre",
        "listing_type": "Coaching Institute",
        "street_address": "Purushottampur Main Road",
        "city": "Purushottampur",
        "block_tehsil": "Purushottampur Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "761018",
        "phone": None,
        "email": None,
        "website": None,
        "focus_area": "School & Board Tutorials",
        "data_source": "Local Directory Listing (Justdial)",
        "courses": [
            {
                "course_name": "School & Secondary Academic Tutorials",
                "exam_category": "Board + Academic",
                "subjects": "Mathematics, Science, English",
                "mode": "Classroom (Offline)",
                "description": "Academic subject coaching along Purushottampur Main Road.",
            },
        ],
    },
    # =========================================================================
    # BUGUDA & KABISURYANAGAR TEHSILS
    # =========================================================================
    {
        "name": "Gyanabindu Classes",
        "listing_type": "Coaching Institute",
        "street_address": "Main Road, Near IOB Bank",
        "city": "Buguda",
        "block_tehsil": "Buguda Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "761118",
        "phone": None,
        "email": None,
        "website": None,
        "focus_area": "Academic & Competitive Tutorials",
        "data_source": "Local Directory Listing (Justdial)",
        "courses": [
            {
                "course_name": "Secondary & +2 Academic / Competitive Tutorials",
                "exam_category": "Board + Academic",
                "subjects": "Mathematics, Science & General Competitive Aptitude",
                "mode": "Classroom (Offline)",
                "description": "Classroom coaching center near IOB Bank, Buguda.",
            },
        ],
    },
    {
        "name": "Beenapani Tutorial",
        "listing_type": "Coaching Institute",
        "street_address": "Kabisuryanagar Town (Detailed street number unavailable)",
        "city": "Kabisuryanagar",
        "block_tehsil": "Kabisuryanagar Tehsil",
        "district": "Ganjam",
        "state": "Odisha",
        "pin_code": "761104",
        "phone": None,
        "email": None,
        "website": None,
        "focus_area": "School & Board Tutorials",
        "data_source": "Local Directory Listing (Justdial)",
        "courses": [
            {
                "course_name": "School & Board Academic Tutorials",
                "exam_category": "Board + Academic",
                "subjects": "Mathematics, Science, Odia & English",
                "mode": "Classroom (Offline)",
                "description": "Local school tutorial center in Kabisuryanagar.",
            },
        ],
    },
]


def _build_full_address(rec: Dict[str, Any]) -> str:
    parts = [
        p
        for p in (
            rec.get("street_address"),
            rec.get("city"),
            rec.get("block_tehsil"),
            rec.get("district"),
            rec.get("state"),
        )
        if p
    ]
    addr = ", ".join(parts)
    if rec.get("pin_code"):
        addr = f"{addr} - {rec['pin_code']}"
    return addr


def seed_ganjam_coaching_centers(db: Session) -> Dict[str, int]:
    """Idempotently seed/update verified Ganjam District coaching centers, individual tutors, and courses."""
    for old_name in DEPRECATED_MERGED_NAMES:
        db.query(Coaching).filter(func.lower(func.trim(Coaching.name)) == old_name.lower()).delete(synchronize_session=False)

    inserted = 0
    updated = 0
    courses_added = 0

    for rec in VERIFIED_GANJAM_COACHINGS:
        existing = (
            db.query(Coaching)
            .filter(
                func.lower(func.trim(Coaching.name)) == rec["name"].strip().lower(),
                func.lower(func.trim(func.coalesce(Coaching.district, "Ganjam"))) == "ganjam",
            )
            .first()
        )
        full_addr = _build_full_address(rec)
        ltype = rec.get("listing_type") or "Coaching Institute"

        if existing:
            existing.street_address = rec.get("street_address")
            existing.city = rec.get("city")
            existing.block_tehsil = rec.get("block_tehsil")
            existing.district = rec.get("district", "Ganjam")
            existing.state = rec.get("state", "Odisha")
            existing.pin_code = rec.get("pin_code")
            existing.address = full_addr
            existing.phone = rec.get("phone")
            existing.email = rec.get("email")
            existing.website = rec.get("website")
            existing.focus_area = rec.get("focus_area")
            existing.listing_type = ltype
            existing.data_source = rec.get("data_source")
            center = existing
            updated += 1
        else:
            center = Coaching(
                name=rec["name"],
                street_address=rec.get("street_address"),
                city=rec.get("city"),
                block_tehsil=rec.get("block_tehsil"),
                district=rec.get("district", "Ganjam"),
                state=rec.get("state", "Odisha"),
                pin_code=rec.get("pin_code"),
                address=full_addr,
                phone=rec.get("phone"),
                email=rec.get("email"),
                website=rec.get("website"),
                focus_area=rec.get("focus_area"),
                listing_type=ltype,
                data_source=rec.get("data_source"),
            )
            db.add(center)
            db.flush()
            inserted += 1

        existing_courses = {
            c.course_name.strip().lower(): c
            for c in db.query(CoachingCourse).filter(CoachingCourse.coaching_id == center.id).all()
        }
        for c_rec in rec.get("courses", []):
            ckey = c_rec["course_name"].strip().lower()
            if ckey in existing_courses:
                cur_c = existing_courses[ckey]
                cur_c.exam_category = c_rec.get("exam_category")
                cur_c.subjects = c_rec.get("subjects")
                cur_c.mode = c_rec.get("mode")
                cur_c.description = c_rec.get("description")
            else:
                db.add(
                    CoachingCourse(
                        coaching_id=center.id,
                        course_name=c_rec["course_name"],
                        exam_category=c_rec.get("exam_category"),
                        subjects=c_rec.get("subjects"),
                        mode=c_rec.get("mode"),
                        price=None,
                        description=c_rec.get("description"),
                        syllabus_url=None,
                    )
                )
                courses_added += 1

    db.commit()
    return {
        "centers_inserted": inserted,
        "centers_updated": updated,
        "courses_added": courses_added,
        "total_ganjam_centers": db.query(func.count(Coaching.id))
        .filter(func.lower(func.trim(Coaching.district)) == "ganjam")
        .scalar()
        or 0,
    }
