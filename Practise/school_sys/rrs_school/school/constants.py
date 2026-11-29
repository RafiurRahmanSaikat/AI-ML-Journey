"""Static academic reference data: NCTB subject list, mark distributions, pass rules, class plan.

Everything here is only the *default*. After the first migration it is copied into the database
and the admin can change any of it from the UI (Academics -> Subjects, Settings, Exams).
"""

# ---------------------------------------------------------------- mark components
# key, label.  A subject only uses the components whose max > 0.
COMPONENTS = [
    ("cq", "CQ / Written"),
    ("short", "Short / Descriptive"),
    ("fin", "Financial Statement"),
    ("mcq", "MCQ"),
    ("practical", "Practical"),
    ("ca", "Class Assessment"),
    ("proj", "Project / Assignment"),
]
COMP_KEYS = [k for k, _ in COMPONENTS]
COMP_LABELS = dict(COMPONENTS)
COMP_SHORT = {"cq": "CQ", "short": "Short", "fin": "Fin.St.", "mcq": "MCQ",
              "practical": "Prac.", "ca": "C.A.", "proj": "Proj."}

NCTB_PASS_PERCENT = 33

GRADING_SCALE = [
    {"min": 80, "max": 100, "grade": "A+", "gp": 5.0},
    {"min": 70, "max": 79, "grade": "A", "gp": 4.0},
    {"min": 60, "max": 69, "grade": "A-", "gp": 3.5},
    {"min": 50, "max": 59, "grade": "B", "gp": 3.0},
    {"min": 40, "max": 49, "grade": "C", "gp": 2.0},
    {"min": 33, "max": 39, "grade": "D", "gp": 1.0},
    {"min": 0, "max": 32, "grade": "F", "gp": 0.0},
]

# Bangla 1st+2nd and English 1st+2nd are graded together (200 marks, combined pass 66).
COMBINED_PAIRS = {"101": "102", "107": "108"}

BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
RELIGIONS = ["Islam", "Hindu", "Buddhist", "Christian"]

# ---------------------------------------------------------------- subjects
def _rules(*items):
    return [{"label": l, "keys": k, "min": m} for l, k, m in items]


# Pass rule "min" values are the official 33% component minimums from the school's spec.
R_GENERAL = _rules(("Written", ["cq", "short"], 24), ("MCQ", ["mcq"], 10))                 # 70 + 30
R_PRACTICAL = _rules(("Theory", ["cq", "short"], 17), ("MCQ", ["mcq"], 8), ("Practical", ["practical"], 8))
R_ACCOUNTING = _rules(("Written", ["cq", "fin", "short"], 24), ("MCQ", ["mcq"], 10))      # 40+20+10 + 30


def _s(code, name, bn, order, maxes, rules, religion="", labels=None):
    return {"code": code, "name": name, "name_bn": bn, "sort_order": order, "religion": religion,
            "max": maxes, "pass_rules": rules, "labels": labels or {}}


GEN = {"cq": 50, "short": 20, "mcq": 30}
PRAC = {"cq": 40, "short": 10, "mcq": 25, "practical": 25}

SUBJECTS = [
    # ---- compulsory
    _s("101", "Bangla 1st Paper", "বাংলা ১ম পত্র", 10, GEN, R_GENERAL, labels={"short": "Descriptive"}),
    _s("102", "Bangla 2nd Paper", "বাংলা ২য় পত্র", 11, {"cq": 70, "mcq": 30},
       _rules(("Written", ["cq"], 24), ("MCQ", ["mcq"], 10)), labels={"cq": "Written"}),
    _s("107", "English 1st Paper", "ইংরেজি ১ম পত্র", 12, {"cq": 100},
       _rules(("Written", ["cq"], 33)), labels={"cq": "Written"}),
    _s("108", "English 2nd Paper", "ইংরেজি ২য় পত্র", 13, {"cq": 100},
       _rules(("Written", ["cq"], 33)), labels={"cq": "Written"}),
    _s("109", "Mathematics", "গণিত", 14, GEN, R_GENERAL),
    _s("154", "Information and Communication Technology", "তথ্য ও যোগাযোগ প্রযুক্তি", 15,
       {"short": 10, "mcq": 15, "practical": 25},
       _rules(("Short + MCQ", ["short", "mcq"], 9), ("Practical", ["practical"], 9))),
    # ---- religion
    _s("111", "Islam and Moral Education", "ইসলাম ও নৈতিক শিক্ষা", 20, GEN, R_GENERAL, "Islam"),
    _s("112", "Hindu Religion and Moral Education", "হিন্দুধর্ম ও নৈতিক শিক্ষা", 21, GEN, R_GENERAL, "Hindu"),
    _s("113", "Buddhist Religion and Moral Education", "বৌদ্ধধর্ম ও নৈতিক শিক্ষা", 22, GEN, R_GENERAL, "Buddhist"),
    _s("114", "Christian Religion and Moral Education", "খ্রিষ্টধর্ম ও নৈতিক শিক্ষা", 23, GEN, R_GENERAL, "Christian"),
    # ---- science
    _s("136", "Physics", "পদার্থবিজ্ঞান", 30, PRAC, R_PRACTICAL),
    _s("137", "Chemistry", "রসায়ন", 31, PRAC, R_PRACTICAL),
    _s("138", "Biology", "জীববিজ্ঞান", 32, PRAC, R_PRACTICAL),
    _s("126", "Higher Mathematics", "উচ্চতর গণিত", 33, PRAC, R_PRACTICAL),
    # ---- humanities / general
    _s("150", "Bangladesh and Global Studies", "বাংলাদেশ ও বিশ্বপরিচয়", 40, GEN, R_GENERAL),
    _s("127", "General Science", "সাধারণ বিজ্ঞান", 41, GEN, R_GENERAL),
    _s("153", "History of Bangladesh and World Civilization", "বাংলাদেশের ইতিহাস ও বিশ্বসভ্যতা", 42, GEN, R_GENERAL),
    _s("110", "Geography and Environment", "ভূগোল ও পরিবেশ", 43, GEN, R_GENERAL),
    _s("140", "Civics and Citizenship", "পৌরনীতি ও নাগরিকতা", 44, GEN, R_GENERAL),
    _s("141", "Economics", "অর্থনীতি", 45, GEN, R_GENERAL),
    # ---- business studies
    _s("146", "Accounting", "হিসাববিজ্ঞান", 50, {"cq": 40, "fin": 20, "short": 10, "mcq": 30}, R_ACCOUNTING),
    _s("152", "Finance and Banking", "ফিন্যান্স ও ব্যাংকিং", 51, GEN, R_GENERAL),
    _s("143", "Business Entrepreneurship", "ব্যবসায় উদ্যোগ", 52, GEN, R_GENERAL),
    # ---- agriculture / practical
    _s("134", "Agricultural Studies", "কৃষিশিক্ষা", 60, {"cq": 50, "mcq": 25, "practical": 25},
       _rules(("Theory", ["cq"], 17), ("MCQ", ["mcq"], 8), ("Practical", ["practical"], 8))),
    _s("151", "Home Science", "গার্হস্থ্যবিজ্ঞান", 61, PRAC, R_PRACTICAL),
    # ---- school based assessment (50 marks)
    _s("133", "Physical Education, Health Science and Sports", "শারীরিক শিক্ষা, স্বাস্থ্যবিজ্ঞান ও খেলাধুলা", 70,
       {"ca": 20, "practical": 30}, _rules(("Class Assessment", ["ca"], 7), ("Practical", ["practical"], 10)),
       labels={"ca": "Class Assessment / Project"}),
    _s("156", "Career Education", "ক্যারিয়ার শিক্ষা", 71, {"ca": 30, "proj": 20},
       _rules(("Basic Work", ["ca"], 10), ("Assignment", ["proj"], 7)),
       labels={"ca": "Class Assessment / Basic Work", "proj": "Practical / Assignment / Project"}),
]

# ---------------------------------------------------------------- classes, groups, curriculum
CLASSES = [("Six", 6), ("Seven", 7), ("Eight", 8), ("Nine", 9), ("Ten", 10)]
GROUPS = ["Science", "Arts", "Commerce"]

RELIGION_CODES = ["111", "112", "113", "114"]
COMMON_6_8 = ["101", "102", "107", "108", "109", "154", "150", "127", *RELIGION_CODES, "133", "156"]
COMMON_9_10 = ["101", "102", "107", "108", "109", "154", *RELIGION_CODES]
OPTIONAL_6_8 = ["134", "151"]
GROUP_SUBJECTS = {
    "Science": ["136", "137", "138", "150"],
    "Arts": ["150", "127", "141", "140", "153", "110"],
    "Commerce": ["127", "146", "143", "152"],
}
GROUP_OPTIONAL = {"Science": ["126"], "Arts": ["134", "151"], "Commerce": ["134", "151"]}
# Present for classes 9-10 but switched off by default (school-based, not board subjects).
DISABLED_9_10 = ["133", "156"]

# ---------------------------------------------------------------- exams
EXAM_TYPES = [
    ("half_yearly", "Half Yearly"),
    ("annual", "Annual"),
    ("pre_test", "Pre-Test (Model)"),
    ("model_test", "Model Test"),
    ("test", "Test Exam"),
    ("other", "Other"),
]
EXAM_PLAN_DEFAULT = [("Half Yearly", "half_yearly"), ("Annual", "annual")]            # classes 6-9
EXAM_PLAN_BY_LEVEL = {
    10: [("Half Yearly", "half_yearly"), ("Pre-Test (Model)", "pre_test"), ("Test Exam", "test")],
}


def exam_plan(level):
    return EXAM_PLAN_BY_LEVEL.get(level, EXAM_PLAN_DEFAULT)
