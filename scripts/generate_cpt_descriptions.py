#!/usr/bin/env python3
"""
Generate user-friendly CPT code descriptions.

Takes the short descriptions from Medicare Fee Schedule and expands them into
readable descriptions using:
1. Medical abbreviation expansion (public knowledge)
2. CPT category classification (publicly documented ranges)
3. Readable formatting

This does NOT reproduce AMA copyrighted long descriptions - it generates
our own user-friendly summaries from abbreviated short descriptions.
"""

import re
import sys

# =============================================================================
# MEDICAL ABBREVIATION EXPANSIONS (Public medical terminology)
# =============================================================================

ABBREVIATIONS = {
    # Common procedure abbreviations
    'anesth': 'Anesthesia for',
    'anes': 'Anesthesia',
    'proc': 'procedure',
    'procs': 'procedures',
    'surg': 'surgery',
    'dx': 'diagnostic',
    'tx': 'treatment',
    'rx': 'prescription',
    'hx': 'history',
    'px': 'physical',
    'sx': 'symptoms',
    'bx': 'biopsy',
    'excis': 'excision',
    'remov': 'removal',
    'rmvl': 'removal',
    'insrt': 'insertion',
    'insert': 'insertion',
    'repl': 'replacement',
    'repr': 'repair',
    'rpr': 'repair',
    'reconst': 'reconstruction',
    'revise': 'revision',
    'revis': 'revision',
    'rev': 'revision',

    # Body parts
    'abd': 'abdominal',
    'abdom': 'abdominal',
    'cerv': 'cervical',
    'crvl': 'cervical',
    'thor': 'thoracic',
    'lumb': 'lumbar',
    'sacr': 'sacral',
    'cran': 'cranial',
    'intracran': 'intracranial',
    'spin': 'spinal',
    'vert': 'vertebral',
    'musc': 'muscle',
    'muscl': 'muscle',
    'tend': 'tendon',
    'lig': 'ligament',
    'arth': 'joint',
    'arthr': 'joint',
    'brn': 'brain',
    'nrv': 'nerve',
    'nerv': 'nerve',
    'vasc': 'vascular',
    'arter': 'artery',
    'ven': 'vein',
    'lymph': 'lymphatic',
    'pulm': 'pulmonary',
    'resp': 'respiratory',
    'card': 'cardiac',
    'cardio': 'cardiovascular',
    'gastr': 'gastric',
    'intest': 'intestinal',
    'hepat': 'hepatic',
    'ren': 'renal',
    'urin': 'urinary',
    'genit': 'genital',
    'gyn': 'gynecological',
    'obst': 'obstetric',
    'opth': 'ophthalmic',
    'oph': 'ophthalmic',
    'otic': 'ear',
    'aur': 'ear',
    'nas': 'nasal',
    'laryng': 'laryngeal',
    'pharyng': 'pharyngeal',
    'trach': 'tracheal',
    'bronch': 'bronchial',
    'esoph': 'esophageal',
    'rect': 'rectal',
    'col': 'colon',
    'hepat': 'liver',
    'panc': 'pancreatic',
    'bil': 'biliary',
    'splenic': 'spleen',
    'mamm': 'breast',
    'derm': 'skin',
    'integ': 'integumentary',
    'subcut': 'subcutaneous',
    'subq': 'subcutaneous',
    'im': 'intramuscular',
    'iv': 'intravenous',
    'perq': 'percutaneous',
    'perc': 'percutaneous',

    # Procedures
    'i&d': 'incision and drainage',
    'i & d': 'incision and drainage',
    'inc': 'incision',
    'drain': 'drainage',
    'drg': 'drainage',
    'asp': 'aspiration',
    'aspir': 'aspiration',
    'inj': 'injection',
    'njx': 'injection',
    'infus': 'infusion',
    'cath': 'catheter',
    'endo': 'endoscopic',
    'scope': 'endoscopy',
    'scopy': 'endoscopy',
    'lapar': 'laparoscopic',
    'lap': 'laparoscopic',
    'thorac': 'thoracoscopic',
    'arthro': 'arthroscopic',
    'cysto': 'cystoscopy',
    'broncho': 'bronchoscopy',
    'gastro': 'gastroscopy',
    'colon': 'colonoscopy',
    'sigmoid': 'sigmoidoscopy',
    'rect': 'proctoscopy',
    'laparo': 'laparoscopy',
    'debrid': 'debridement',
    'dbrdmt': 'debridement',
    'destruct': 'destruction',
    'ablat': 'ablation',
    'excise': 'excision',
    'resect': 'resection',
    'amput': 'amputation',
    'graft': 'graft',
    'grft': 'graft',
    'xplnt': 'transplant',
    'implnt': 'implant',
    'impl': 'implant',
    'stim': 'stimulator',
    'pacem': 'pacemaker',
    'defib': 'defibrillator',
    'prosth': 'prosthesis',

    # Imaging
    'xray': 'X-ray',
    'x-ray': 'X-ray',
    'radex': 'radiologic examination',
    'fluoro': 'fluoroscopy',
    'ct': 'CT scan',
    'mri': 'MRI',
    'mra': 'MRA',
    'us': 'ultrasound',
    'echo': 'echocardiography',
    'nuc': 'nuclear',
    'pet': 'PET scan',
    'mammo': 'mammography',
    'angio': 'angiography',

    # Lab
    'assay': 'assay/measurement of',
    'quant': 'quantitative',
    'qual': 'qualitative',
    'panel': 'panel',
    'cult': 'culture',
    'smear': 'smear',
    'antib': 'antibody',
    'antig': 'antigen',
    'immun': 'immunology',

    # Qualifiers
    'w/o': 'without ',
    'w/': 'with ',
    'wo': 'without',
    's/p': 'status post',
    'init': 'initial',
    'subseq': 'subsequent',
    'addl': 'additional',
    'ea': 'each',
    'bilat': 'bilateral',
    'unilat': 'unilateral',
    'rt': 'right',
    'lt': 'left',
    'ant': 'anterior',
    'post': 'posterior',
    'lat': 'lateral',
    'med': 'medial',
    'prox': 'proximal',
    'dist': 'distal',
    'sup': 'superior',
    'inf': 'inferior',
    'ext': 'external',
    'int': 'internal',
    'xtrnl': 'external',
    'intrnl': 'internal',
    'simp': 'simple',
    'smpl': 'simple',
    'compl': 'complex',
    'cmplx': 'complex',
    'intermed': 'intermediate',
    'intrm': 'intermediate',
    'maj': 'major',
    'min': 'minor',
    'sm': 'small',
    'lg': 'large',
    'mod': 'moderate',

    # Clinical terms
    'malign': 'malignant',
    'malig': 'malignant',
    'benign': 'benign',
    'premalg': 'premalignant',
    'neopl': 'neoplasm',
    'tumor': 'tumor',
    'lesion': 'lesion',
    'cyst': 'cyst',
    'abscess': 'abscess',
    'absc': 'abscess',
    'infect': 'infection',
    'inflam': 'inflammation',
    'hem': 'hemorrhage',
    'hemorr': 'hemorrhage',
    'fract': 'fracture',
    'fx': 'fracture',
    'disloc': 'dislocation',
    'deform': 'deformity',
    'anom': 'anomaly',
    'cong': 'congenital',
    'chron': 'chronic',
    'ac': 'acute',
    'recurr': 'recurrent',

    # Visit types
    'e&m': 'evaluation and management',
    'e/m': 'evaluation and management',
    'eval': 'evaluation',
    'mgmt': 'management',
    'consult': 'consultation',
    'f/u': 'follow-up',
    'est': 'established',
    'estab': 'established',
    'pt': 'patient',
    'inpat': 'inpatient',
    'outpat': 'outpatient',
    'er': 'emergency room',
    'ed': 'emergency department',
    'icu': 'intensive care unit',
    'snf': 'skilled nursing facility',
    'hha': 'home health',

    # Miscellaneous
    'admin': 'administration',
    'ther': 'therapy',
    'therap': 'therapeutic',
    'diag': 'diagnostic',
    'prev': 'preventive',
    'screen': 'screening',
    'monit': 'monitoring',
    'mgmt': 'management',
    'coord': 'coordination',
    'educ': 'education',
    'couns': 'counseling',
    'rehab': 'rehabilitation',
    'phys': 'physical',
    'occup': 'occupational',
    'speech': 'speech',
    'psych': 'psychiatric',
    'psychol': 'psychological',
    'behav': 'behavioral',
    'cogn': 'cognitive',
    'nutrit': 'nutritional',

    # Units
    'sq cm': 'square cm',
    'cm': 'cm',
    'mm': 'mm',
    'ml': 'ml',
    'mg': 'mg',
    'hr': 'hour',
    'hrs': 'hours',
    'min': 'minutes',
    'mins': 'minutes',
}

# =============================================================================
# CPT CATEGORY CLASSIFICATION (Publicly documented ranges)
# =============================================================================

CPT_CATEGORIES = [
    # (start, end, category, subcategory)
    (100, 1999, 'Anesthesia', 'Anesthesia Services'),
    (10004, 10021, 'Surgery', 'Fine Needle Aspiration'),
    (10030, 10180, 'Surgery', 'Incision and Drainage'),
    (11000, 11012, 'Surgery', 'Debridement'),
    (11042, 11047, 'Surgery', 'Debridement'),
    (11055, 11057, 'Surgery', 'Skin Lesion Paring'),
    (11102, 11107, 'Surgery', 'Skin Biopsy'),
    (11200, 11201, 'Surgery', 'Skin Tag Removal'),
    (11300, 11313, 'Surgery', 'Skin Lesion Shaving'),
    (11400, 11446, 'Surgery', 'Skin Lesion Excision - Benign'),
    (11600, 11646, 'Surgery', 'Skin Lesion Excision - Malignant'),
    (11719, 11765, 'Surgery', 'Nail Procedures'),
    (12001, 12021, 'Surgery', 'Simple Wound Repair'),
    (12031, 12057, 'Surgery', 'Intermediate Wound Repair'),
    (13100, 13160, 'Surgery', 'Complex Wound Repair'),
    (14000, 14350, 'Surgery', 'Tissue Transfer'),
    (15002, 15278, 'Surgery', 'Skin Grafts'),
    (15570, 15738, 'Surgery', 'Flaps'),
    (15769, 15879, 'Surgery', 'Other Skin Procedures'),
    (16000, 16036, 'Surgery', 'Burns Treatment'),
    (17000, 17999, 'Surgery', 'Destruction of Lesions'),
    (19000, 19499, 'Surgery', 'Breast Procedures'),
    (20100, 20999, 'Surgery', 'Musculoskeletal General'),
    (21010, 21499, 'Surgery', 'Head and Neck'),
    (21501, 21899, 'Surgery', 'Spine (Thorax)'),
    (22010, 22899, 'Surgery', 'Spine'),
    (23000, 23929, 'Surgery', 'Shoulder'),
    (24000, 24999, 'Surgery', 'Humerus/Elbow'),
    (25000, 25999, 'Surgery', 'Forearm/Wrist'),
    (26010, 26989, 'Surgery', 'Hand/Fingers'),
    (27000, 27599, 'Surgery', 'Pelvis/Hip'),
    (27600, 27899, 'Surgery', 'Femur/Knee'),
    (27700, 27899, 'Surgery', 'Leg/Ankle'),
    (28001, 28899, 'Surgery', 'Foot/Toes'),
    (29000, 29999, 'Surgery', 'Casting/Splinting'),
    (30000, 30999, 'Surgery', 'Nose'),
    (31000, 31299, 'Surgery', 'Sinuses'),
    (31300, 31599, 'Surgery', 'Larynx'),
    (31600, 31899, 'Surgery', 'Trachea/Bronchi'),
    (32035, 32999, 'Surgery', 'Lungs/Pleura'),
    (33010, 33999, 'Surgery', 'Heart/Pericardium'),
    (34001, 34900, 'Surgery', 'Arteries/Veins'),
    (35001, 35907, 'Surgery', 'Vascular Repair'),
    (36000, 36598, 'Surgery', 'Vascular Access'),
    (36600, 36898, 'Surgery', 'Vascular Injection'),
    (37140, 37799, 'Surgery', 'Vascular Procedures'),
    (38100, 38999, 'Surgery', 'Lymphatic/Spleen'),
    (39000, 39599, 'Surgery', 'Mediastinum/Diaphragm'),
    (40490, 40899, 'Surgery', 'Lips'),
    (41000, 41599, 'Surgery', 'Tongue/Floor of Mouth'),
    (42000, 42999, 'Surgery', 'Palate/Uvula/Pharynx'),
    (43020, 43499, 'Surgery', 'Esophagus'),
    (43500, 43999, 'Surgery', 'Stomach'),
    (44005, 44799, 'Surgery', 'Intestines'),
    (44800, 44899, 'Surgery', 'Meckel Diverticulum'),
    (44900, 44979, 'Surgery', 'Appendix'),
    (45000, 45999, 'Surgery', 'Rectum'),
    (46020, 46999, 'Surgery', 'Anus'),
    (47000, 47999, 'Surgery', 'Liver'),
    (48000, 48999, 'Surgery', 'Pancreas'),
    (49000, 49999, 'Surgery', 'Abdomen/Peritoneum'),
    (50010, 50593, 'Surgery', 'Kidney'),
    (50600, 50980, 'Surgery', 'Ureter'),
    (51020, 51999, 'Surgery', 'Bladder'),
    (52000, 52700, 'Surgery', 'Urethra/Cystoscopy'),
    (53000, 53899, 'Surgery', 'Urethra'),
    (54000, 54699, 'Surgery', 'Male Genitalia'),
    (55000, 55899, 'Surgery', 'Male Reproductive'),
    (55920, 55980, 'Surgery', 'Intersex Surgery'),
    (56405, 56821, 'Surgery', 'Female Genitalia'),
    (57000, 57426, 'Surgery', 'Vagina'),
    (57452, 57800, 'Surgery', 'Cervix'),
    (58100, 58579, 'Surgery', 'Uterus'),
    (58600, 58770, 'Surgery', 'Fallopian Tubes'),
    (58800, 58960, 'Surgery', 'Ovary'),
    (59000, 59899, 'Surgery', 'Maternity/Obstetrics'),
    (60000, 60699, 'Surgery', 'Thyroid/Parathyroid'),
    (60650, 60699, 'Surgery', 'Adrenal Glands'),
    (61000, 61888, 'Surgery', 'Brain/Skull'),
    (62000, 62258, 'Surgery', 'Skull/Brain Surgery'),
    (62263, 62398, 'Surgery', 'Spine Injections'),
    (63001, 63746, 'Surgery', 'Spine Surgery'),
    (64400, 64999, 'Surgery', 'Peripheral Nerves'),
    (65091, 65290, 'Surgery', 'Eye - Globe'),
    (65400, 65782, 'Surgery', 'Eye - Cornea'),
    (65800, 66030, 'Surgery', 'Eye - Anterior Chamber'),
    (66130, 66761, 'Surgery', 'Eye - Iris/Lens'),
    (66820, 66986, 'Surgery', 'Eye - Lens/Cataract'),
    (67005, 67299, 'Surgery', 'Eye - Posterior Segment'),
    (67311, 67399, 'Surgery', 'Eye - Muscles'),
    (67400, 67599, 'Surgery', 'Eye - Orbit'),
    (67700, 67999, 'Surgery', 'Eyelids'),
    (68020, 68899, 'Surgery', 'Conjunctiva/Lacrimal'),
    (69000, 69399, 'Surgery', 'External Ear'),
    (69400, 69799, 'Surgery', 'Middle Ear'),
    (69801, 69979, 'Surgery', 'Inner Ear'),
    (70010, 70559, 'Radiology', 'Head/Neck Imaging'),
    (70540, 70559, 'Radiology', 'MRI Head/Neck'),
    (71045, 71552, 'Radiology', 'Chest Imaging'),
    (72020, 72295, 'Radiology', 'Spine Imaging'),
    (72100, 72295, 'Radiology', 'Spine X-ray/CT/MRI'),
    (73000, 73725, 'Radiology', 'Upper Extremity Imaging'),
    (73501, 73725, 'Radiology', 'Lower Extremity Imaging'),
    (74018, 74363, 'Radiology', 'Abdomen Imaging'),
    (74400, 74485, 'Radiology', 'Urinary Tract Imaging'),
    (75557, 75989, 'Radiology', 'Cardiovascular Imaging'),
    (76000, 76499, 'Radiology', 'Diagnostic Ultrasound'),
    (76506, 76999, 'Radiology', 'Ultrasound'),
    (77001, 77022, 'Radiology', 'Fluoroscopic Guidance'),
    (77046, 77299, 'Radiology', 'Radiation Oncology'),
    (77300, 77799, 'Radiology', 'Radiation Treatment'),
    (78012, 79999, 'Radiology', 'Nuclear Medicine'),
    (80047, 80081, 'Pathology/Lab', 'Organ/Disease Panels'),
    (80143, 80377, 'Pathology/Lab', 'Drug Testing'),
    (80400, 80439, 'Pathology/Lab', 'Evocative/Suppression Testing'),
    (81000, 81099, 'Pathology/Lab', 'Urinalysis'),
    (81105, 81479, 'Pathology/Lab', 'Molecular Pathology'),
    (81500, 81599, 'Pathology/Lab', 'Multianalyte Assays'),
    (82009, 84999, 'Pathology/Lab', 'Chemistry'),
    (85002, 85999, 'Pathology/Lab', 'Hematology/Coagulation'),
    (86000, 86849, 'Pathology/Lab', 'Immunology'),
    (86850, 86999, 'Pathology/Lab', 'Transfusion Medicine'),
    (87003, 87999, 'Pathology/Lab', 'Microbiology'),
    (88000, 88099, 'Pathology/Lab', 'Autopsy'),
    (88104, 88199, 'Pathology/Lab', 'Cytopathology'),
    (88230, 88299, 'Pathology/Lab', 'Cytogenetics'),
    (88300, 88399, 'Pathology/Lab', 'Surgical Pathology'),
    (88720, 88749, 'Pathology/Lab', 'Transcutaneous Procedures'),
    (89049, 89398, 'Pathology/Lab', 'Other Lab Services'),
    (90281, 90399, 'Medicine', 'Immune Globulins'),
    (90460, 90474, 'Medicine', 'Vaccine Administration'),
    (90476, 90759, 'Medicine', 'Vaccines/Toxoids'),
    (90785, 90899, 'Medicine', 'Psychiatry'),
    (90901, 90913, 'Medicine', 'Biofeedback'),
    (90935, 90999, 'Medicine', 'Dialysis'),
    (91010, 91299, 'Medicine', 'Gastroenterology'),
    (92002, 92499, 'Medicine', 'Ophthalmology'),
    (92502, 92700, 'Medicine', 'Hearing/Vestibular'),
    (93000, 93352, 'Medicine', 'Cardiovascular'),
    (93451, 93799, 'Medicine', 'Cardiac Catheterization'),
    (93880, 93998, 'Medicine', 'Vascular Studies'),
    (94002, 94799, 'Medicine', 'Pulmonary'),
    (95004, 95199, 'Medicine', 'Allergy/Immunology'),
    (95249, 95251, 'Medicine', 'Glucose Monitoring'),
    (95700, 95999, 'Medicine', 'Neurology/EMG'),
    (96000, 96020, 'Medicine', 'Motion Analysis'),
    (96040, 96040, 'Medicine', 'Genetic Counseling'),
    (96105, 96155, 'Medicine', 'Psychological Testing'),
    (96360, 96379, 'Medicine', 'Infusion/Injection'),
    (96401, 96549, 'Medicine', 'Chemotherapy'),
    (96567, 96574, 'Medicine', 'Photodynamic Therapy'),
    (96900, 96999, 'Medicine', 'Dermatology'),
    (97010, 97799, 'Medicine', 'Physical Medicine/Rehab'),
    (97802, 97814, 'Medicine', 'Nutrition/Acupuncture'),
    (98000, 98019, 'Medicine', 'Telemedicine'),
    (98960, 98972, 'Medicine', 'Education/Self-Management'),
    (99000, 99091, 'Medicine', 'Special Services'),
    (99151, 99157, 'Medicine', 'Moderate Sedation'),
    (99170, 99199, 'Medicine', 'Other Services'),
    (99201, 99215, 'E/M', 'Office/Outpatient Visit'),
    (99217, 99239, 'E/M', 'Hospital Observation/Inpatient'),
    (99241, 99255, 'E/M', 'Consultations'),
    (99281, 99288, 'E/M', 'Emergency Department'),
    (99291, 99292, 'E/M', 'Critical Care'),
    (99304, 99318, 'E/M', 'Nursing Facility'),
    (99324, 99337, 'E/M', 'Domiciliary/Home'),
    (99339, 99345, 'E/M', 'Home Visit'),
    (99347, 99350, 'E/M', 'Home Services'),
    (99354, 99360, 'E/M', 'Prolonged Services'),
    (99366, 99368, 'E/M', 'Care Plan Oversight'),
    (99374, 99380, 'E/M', 'Care Management'),
    (99381, 99397, 'E/M', 'Preventive Medicine'),
    (99401, 99429, 'E/M', 'Counseling/Prevention'),
    (99441, 99458, 'E/M', 'Telephone/Online Services'),
    (99460, 99465, 'E/M', 'Newborn Care'),
    (99466, 99486, 'E/M', 'Critical Care Transport'),
    (99487, 99498, 'E/M', 'Complex Chronic Care'),
    (99500, 99607, 'E/M', 'Home Health Services'),
]

def get_category(code: int) -> tuple:
    """Get category and subcategory for a CPT code."""
    for start, end, category, subcategory in CPT_CATEGORIES:
        if start <= code <= end:
            return category, subcategory, f"{start:05d}-{end:05d}"

    # Fallback based on first two digits
    prefix = code // 1000
    if prefix < 10:
        return 'Anesthesia', 'Anesthesia Services', f"{prefix*1000:05d}-{(prefix+1)*1000-1:05d}"
    elif prefix < 70:
        return 'Surgery', 'Surgical Procedures', f"{prefix*1000:05d}-{(prefix+1)*1000-1:05d}"
    elif prefix < 80:
        return 'Radiology', 'Diagnostic Imaging', f"{prefix*1000:05d}-{(prefix+1)*1000-1:05d}"
    elif prefix < 90:
        return 'Pathology/Lab', 'Laboratory Services', f"{prefix*1000:05d}-{(prefix+1)*1000-1:05d}"
    else:
        return 'Medicine', 'Medical Services', f"{prefix*1000:05d}-{(prefix+1)*1000-1:05d}"


def expand_abbreviations(text: str) -> str:
    """Expand medical abbreviations in text."""
    result = text.lower()

    # Handle special patterns first (with slashes, etc.)
    special_patterns = [
        (r'\bw/o\b', 'without '),
        (r'\bw/', 'with '),
        (r'\bs/p\b', 'status post'),
        (r'\bi&d\b', 'incision and drainage'),
        (r'\bi & d\b', 'incision and drainage'),
        (r'\be&m\b', 'evaluation and management'),
        (r'\be/m\b', 'evaluation and management'),
        (r'\bf/u\b', 'follow-up'),
        (r'<', ' less than '),
        (r'>', ' greater than '),
        (r'&', ' and '),
    ]
    for pattern, replacement in special_patterns:
        result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)

    # Sort by length (longest first) to avoid partial replacements
    sorted_abbrevs = sorted(ABBREVIATIONS.items(), key=lambda x: -len(x[0]))

    for abbrev, expansion in sorted_abbrevs:
        # Skip special patterns we already handled
        if '/' in abbrev or '&' in abbrev:
            continue
        # Use word boundary matching
        pattern = r'\b' + re.escape(abbrev) + r'\b'
        result = re.sub(pattern, expansion, result, flags=re.IGNORECASE)

    # Clean up multiple spaces and capitalize
    result = re.sub(r'\s+', ' ', result).strip()

    # Capitalize first letter of each sentence
    if result:
        result = result[0].upper() + result[1:]

    return result


def generate_description(code: str, short_desc: str) -> dict:
    """Generate a user-friendly description for a CPT code."""
    try:
        code_int = int(code)
    except ValueError:
        return None

    category, subcategory, code_range = get_category(code_int)

    # Expand the short description
    expanded = expand_abbreviations(short_desc)

    # Create user-friendly long description
    # Combine category context with expanded description
    if category in ('E/M', 'Evaluation and Management'):
        long_desc = f"{expanded}"
    else:
        # Add category context if not already present
        if subcategory.lower() not in expanded.lower():
            long_desc = f"{subcategory}: {expanded}"
        else:
            long_desc = expanded

    return {
        'cpt_code': code,
        'short_description': short_desc,
        'long_description': long_desc,
        'category': category,
        'subcategory': subcategory,
        'code_range': code_range,
    }


def main():
    """Read CPT codes from stdin (TSV: code, description) and output expanded descriptions."""
    import sys

    for line in sys.stdin:
        parts = line.strip().split('\t')
        if len(parts) >= 2:
            code, short_desc = parts[0], parts[1]
            result = generate_description(code, short_desc)
            if result:
                print('\t'.join([
                    result['cpt_code'],
                    result['short_description'],
                    result['long_description'],
                    result['category'],
                    result['subcategory'],
                    result['code_range'],
                    'medicare_fee_schedule',
                ]))


if __name__ == '__main__':
    main()
