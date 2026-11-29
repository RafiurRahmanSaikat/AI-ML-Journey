"""NCTB-based defaults used to bootstrap a fresh school database.

Everything here is only a *starting point*: the admin can edit marks distribution, pass marks,
grading scale, enabled subjects, groups, etc. from the web UI afterwards.
"""

GRADING_SCALE = [
    {"min": 80, "max": 100, "grade": "A+", "gp": 5.0},
    {"min": 70, "max": 79, "grade": "A", "gp": 4.0},
    {"min": 60, "max": 69, "grade": "A-", "gp": 3.5},
    {"min": 50, "max": 59, "grade": "B", "gp": 3.0},
    {"min": 40, "max": 49, "grade": "C", "gp": 2.0},
    {"min": 33, "max": 39, "grade": "D", "gp": 1.0},
    {"min": 0, "max": 32, "grade": "F", "gp": 0.0},
]

# Bangla + English are graded as one 200-mark unit (first paper -> second paper)
COMBINED_PAPERS = {"101": "102", "107": "108"}

# Component keys stored on Mark: cq, short, mcq, practical, other
# Pass groups: components in the same group are summed and passed *as a whole*.
#   written  = CQ + short answer (+ financial statement ...)    mcq = MCQ    practical = practical
#   ca       = class assessment / project / assignment
# NCTB minimum (33%) per component size; an admin can override per subject.
PASS_TABLE = {
    10: 4,
    15: 5,
    20: 7,
    25: 8,
    30: 10,
    40: 14,
    50: 17,
    70: 24,
    100: 33,
    200: 66,
}

WR, MC, PR, CA = "written", "mcq", "practical", "ca"


def _c(key, label, mx, pg):
    return {"key": key, "label": label, "max": mx, "pg": pg}


STD3 = [_c("cq", "CQ", 50, WR), _c("short", "Short", 20, WR), _c("mcq", "MCQ", 30, MC)]
SCI4 = [
    _c("cq", "CQ", 40, WR),
    _c("short", "Short", 10, WR),
    _c("mcq", "MCQ", 25, MC),
    _c("practical", "Practical", 25, PR),
]

# code, name, name_bn, category, religion, components, pass_overrides, counts_in_result
SUBJECTS = [
    (
        "101",
        "Bangla 1st Paper",
        "বাংলা ১ম পত্র",
        "compulsory",
        "",
        [
            _c("cq", "CQ", 50, WR),
            _c("short", "Descriptive", 20, WR),
            _c("mcq", "MCQ", 30, MC),
        ],
        {},
        True,
    ),
    (
        "102",
        "Bangla 2nd Paper",
        "বাংলা ২য় পত্র",
        "compulsory",
        "",
        [_c("cq", "Written", 70, WR), _c("mcq", "MCQ", 30, MC)],
        {},
        True,
    ),
    (
        "107",
        "English 1st Paper",
        "ইংরেজি ১ম পত্র",
        "compulsory",
        "",
        [_c("cq", "Written", 100, WR)],
        {},
        True,
    ),
    (
        "108",
        "English 2nd Paper",
        "ইংরেজি ২য় পত্র",
        "compulsory",
        "",
        [_c("cq", "Written", 100, WR)],
        {},
        True,
    ),
    ("109", "Mathematics", "গণিত", "compulsory", "", STD3, {}, True),
    (
        "154",
        "Information & Communication Technology",
        "তথ্য ও যোগাযোগ প্রযুক্তি",
        "compulsory",
        "",
        [
            _c("short", "Short", 10, WR),
            _c("mcq", "MCQ", 15, MC),
            _c("practical", "Practical", 25, PR),
        ],
        {"practical": 9},
        True,
    ),
    (
        "111",
        "Islam and Moral Education",
        "ইসলাম ও নৈতিক শিক্ষা",
        "religion",
        "Islam",
        STD3,
        {},
        True,
    ),
    (
        "112",
        "Hindu Religion and Moral Education",
        "হিন্দুধর্ম ও নৈতিক শিক্ষা",
        "religion",
        "Hindu",
        STD3,
        {},
        True,
    ),
    (
        "113",
        "Buddhist Religion and Moral Education",
        "বৌদ্ধধর্ম ও নৈতিক শিক্ষা",
        "religion",
        "Buddhist",
        STD3,
        {},
        True,
    ),
    (
        "114",
        "Christian Religion and Moral Education",
        "খ্রিষ্টধর্ম ও নৈতিক শিক্ষা",
        "religion",
        "Christian",
        STD3,
        {},
        True,
    ),
    ("136", "Physics", "পদার্থবিজ্ঞান", "science", "", SCI4, {}, True),
    ("137", "Chemistry", "রসায়ন", "science", "", SCI4, {}, True),
    ("138", "Biology", "জীববিজ্ঞান", "science", "", SCI4, {}, True),
    ("126", "Higher Mathematics", "উচ্চতর গণিত", "science", "", SCI4, {}, True),
    (
        "150",
        "Bangladesh and Global Studies",
        "বাংলাদেশ ও বিশ্বপরিচয়",
        "humanities",
        "",
        STD3,
        {},
        True,
    ),
    (
        "153",
        "History of Bangladesh and World Civilization",
        "বাংলাদেশের ইতিহাস ও বিশ্বসভ্যতা",
        "humanities",
        "",
        STD3,
        {},
        True,
    ),
    (
        "110",
        "Geography and Environment",
        "ভূগোল ও পরিবেশ",
        "humanities",
        "",
        STD3,
        {},
        True,
    ),
    (
        "140",
        "Civics and Citizenship",
        "পৌরনীতি ও নাগরিকতা",
        "humanities",
        "",
        STD3,
        {},
        True,
    ),
    ("141", "Economics", "অর্থনীতি", "humanities", "", STD3, {}, True),
    (
        "146",
        "Accounting",
        "হিসাববিজ্ঞান",
        "business",
        "",
        [
            _c("cq", "CQ", 40, WR),
            _c("other", "Fin. Statement", 20, WR),
            _c("short", "Short", 10, WR),
            _c("mcq", "MCQ", 30, MC),
        ],
        {},
        True,
    ),
    (
        "152",
        "Finance and Banking",
        "ফিন্যান্স ও ব্যাংকিং",
        "business",
        "",
        STD3,
        {},
        True,
    ),
    (
        "143",
        "Business Entrepreneurship",
        "ব্যবসায় উদ্যোগ",
        "business",
        "",
        STD3,
        {},
        True,
    ),
    (
        "134",
        "Agricultural Studies",
        "কৃষিশিক্ষা",
        "practical",
        "",
        [
            _c("cq", "CQ", 50, WR),
            _c("mcq", "MCQ", 25, MC),
            _c("practical", "Practical", 25, PR),
        ],
        {},
        True,
    ),
    ("151", "Home Science", "গার্হস্থ্যবিজ্ঞান", "practical", "", SCI4, {}, True),
    ("127", "General Science", "সাধারণ বিজ্ঞান", "science", "", STD3, {}, True),
    (
        "133",
        "Physical Education, Health Science and Sports",
        "শারীরিক শিক্ষা, স্বাস্থ্যবিজ্ঞান ও খেলাধুলা",
        "school_based",
        "",
        [
            _c("other", "Class Assess./Project", 20, CA),
            _c("practical", "Practical", 30, PR),
        ],
        {},
        False,
    ),
    (
        "156",
        "Career Education",
        "ক্যারিয়ার শিক্ষা",
        "school_based",
        "",
        [
            _c("other", "Class Assess./Basic Work", 30, CA),
            _c("practical", "Practical/Project", 20, PR),
        ],
        {},
        False,
    ),
]

RELIGION_CODES = ("111", "112", "113", "114")
COMMON_ALL = [
    "101",
    "102",
    "107",
    "108",
    "109",
    "154",
    "111",
    "112",
    "113",
    "114",
    "133",
    "156",
    "150",
]

# Curriculum: class level -> {group name or None: [(code, is_optional), ...]}
GROUPS = ["Science", "Humanities", "Commerce"]
GROUP_CLASS_LEVELS = (9, 10)


def curriculum_for(level):
    base = [(c, False) for c in COMMON_ALL]
    if level in (6, 7, 8):
        return {None: base + [("127", False), ("134", True), ("151", True)]}
    return {
        None: base,
        "Science": [
            ("136", False),
            ("137", False),
            ("138", False),
            ("126", True),
            ("134", True),
            ("151", True),
        ],
        "Humanities": [
            ("153", False),
            ("110", False),
            ("140", False),
            ("141", False),
            ("127", False),
            ("134", True),
            ("151", True),
        ],
        "Commerce": [
            ("146", False),
            ("152", False),
            ("143", False),
            ("127", False),
            ("134", True),
            ("151", True),
        ],
    }


CLASSES = [("Six", 6), ("Seven", 7), ("Eight", 8), ("Nine", 9), ("Ten", 10)]

# Standard exam calendar. (name, exam_type)
STANDARD_EXAMS = {
    "default": [("Half Yearly Exam", "half_yearly"), ("Annual Exam", "annual")],
    10: [
        ("Half Yearly Exam", "half_yearly"),
        ("Pre-Test (Model Test)", "pre_test"),
        ("Test Exam", "test"),
    ],
}
