"""Curated starter processes (India). Guidance only: always confirm fees, forms and
eligibility on the official portal because rules change often."""

AADHAAR = ("Aadhaar Card", "Identity and address proof accepted by most offices.")
PAN = ("PAN Card", "Permanent Account Number card (needed for tax, loans and business).")
PHOTO = ("Passport Size Photograph", "Recent, clear, plain-background photograph.")
SIGN = ("Signature", "Scanned specimen signature on white paper.")
ADDR = ("Address Proof", "Electricity bill, rent agreement, ration card or similar (recent).")
BANK = ("Bank Statement", "Recent statement, usually last 6 months, with account holder name visible.")
MARKS = ("Mark Sheets / Certificates", "Previous qualification mark sheets and certificates.")


def d(pair, required=True, note=None):
    name, desc = pair
    return {"name": name, "description": note or desc, "required": required}


def doc(name, desc, required=True):
    return {"name": name, "description": desc, "required": required}


def s(name, desc):
    return {"name": name, "description": desc}


PROCESSES = [
    {
        "name": "Education Loan",
        "category": "Finance",
        "description": "Apply for a bank education loan for domestic or overseas studies.",
        "documents": [
            d(AADHAAR), d(PAN), d(PHOTO), d(ADDR), d(MARKS),
            doc("Admission Letter", "Offer or admission letter from the institution."),
            doc("Fee Structure", "Official course fee and expense breakup from the institution."),
            doc("Co-applicant Income Proof", "Salary slips / ITR of parent or guardian acting as co-applicant."),
            d(BANK, True, "Bank statement of the co-applicant."),
            doc("Collateral Documents", "Only needed for higher loan amounts, as per bank rules.", False),
        ],
        "steps": [
            s("Check eligibility and loan amount", "Estimate total course cost and compare banks (interest rate, moratorium, collateral rules)."),
            s("Collect documents", "Gather the checklist below. Keep digital copies of every file."),
            s("Fill the application", "Apply on the bank branch or the Vidya Lakshmi portal."),
            s("Submit application and documents", "Submit the form with self-attested copies; keep the acknowledgement."),
            s("Bank verification", "Respond to bank queries; they may verify your co-applicant and institution."),
            s("Sanction letter", "Review interest rate, repayment terms and conditions before accepting."),
            s("Sign loan agreement", "Complete agreement and any collateral paperwork."),
            s("Disbursement", "The bank usually pays the fee directly to the institution."),
        ],
    },
    {
        "name": "Scholarship (NSP)",
        "category": "Education",
        "description": "Apply for central or state scholarships through the National Scholarship Portal.",
        "documents": [
            d(AADHAAR), d(PHOTO), d(MARKS),
            doc("Income Certificate", "Issued by the competent authority; many schemes have an income limit."),
            doc("Caste Certificate", "Only for category-based scholarships.", False),
            doc("Bank Passbook", "First page showing account number and IFSC. Account should be linked to Aadhaar."),
            doc("Institute Bonafide / Fee Receipt", "Proof of current enrolment and fees paid."),
        ],
        "steps": [
            s("Find a scheme you qualify for", "Check eligibility on the portal (course, income, category, marks)."),
            s("One-time registration", "Register on the portal and note your application ID."),
            s("Fill the application form", "Enter personal, academic and bank details carefully."),
            s("Upload documents", "Upload clear scans within the size limit."),
            s("Final submit and print", "Submit and download the application for your records."),
            s("Institute and nodal officer verification", "Follow up with your institute so they verify the application on time."),
            s("Track status until payment", "Check status regularly; the money goes straight to your bank account."),
        ],
    },
    {
        "name": "GST Registration",
        "category": "Business",
        "description": "Register a business for Goods and Services Tax on the GST portal.",
        "documents": [
            d(PAN, True, "PAN of the proprietor / company / partnership."), d(AADHAAR), d(PHOTO),
            doc("Business Address Proof", "Electricity bill / property tax receipt of the business premises."),
            doc("Rent Agreement / NOC", "Needed if premises are rented or not owned by you.", False),
            d(BANK, True, "Cancelled cheque or first page of bank passbook."),
            doc("Business Registration Proof", "Partnership deed / incorporation certificate (not needed for sole proprietors).", False),
        ],
        "steps": [
            s("Check whether you need GST", "Registration depends on turnover limits and type of supply (goods/services, inter-state)."),
            s("Collect documents", "Prepare the checklist with clear scans."),
            s("Fill Part A on the GST portal", "Enter PAN, mobile and email; verify through OTP and get a temporary reference number."),
            s("Fill Part B", "Add business details, promoters, place of business and bank details."),
            s("Upload documents and e-sign", "Verify with Aadhaar OTP or DSC as applicable."),
            s("Wait for officer review", "Respond to any clarification notice within the given time."),
            s("Receive GSTIN and certificate", "Download the certificate and display it at your place of business."),
        ],
    },
    {
        "name": "Private Limited Company Registration",
        "category": "Business",
        "description": "Incorporate a private limited company through the MCA portal.",
        "documents": [
            doc("Director PAN Cards", "PAN of every proposed director."),
            doc("Director Aadhaar / ID Proof", "Identity proof of every director."),
            d(ADDR, True, "Address proof of directors (recent)."),
            d(PHOTO), d(SIGN),
            doc("Registered Office Proof", "Utility bill plus owner's NOC if the premises are not owned."),
            doc("Proposed Company Names", "Two to three unique names, checked for availability.", False),
        ],
        "steps": [
            s("Get Digital Signature Certificates", "DSC is required for directors who will sign the forms."),
            s("Apply for Director Identification Number (DIN)", "Needed for new directors."),
            s("Choose and reserve company name", "Use the name reservation service on the MCA portal."),
            s("Prepare MOA and AOA", "Memorandum and Articles of Association define objectives and rules."),
            s("File the incorporation form (SPICe+)", "Submit with the documents and pay the government fee."),
            s("Respond to ROC queries", "Fix any objections raised by the Registrar."),
            s("Receive Certificate of Incorporation", "You also get CIN, PAN and TAN for the company."),
            s("Post-incorporation tasks", "Open a bank account, appoint auditor, and apply for GST and other registrations."),
        ],
    },
    {
        "name": "Passport (Fresh)",
        "category": "Government",
        "description": "Apply for a new Indian passport via the Passport Seva portal.",
        "documents": [
            d(AADHAAR), d(PAN, False, "Helpful as an additional identity proof."), d(ADDR),
            doc("Date of Birth Proof", "Birth certificate, school leaving certificate or 10th mark sheet."),
            d(PHOTO, False, "Photo is captured at the Passport Seva Kendra, bring spares anyway."),
            doc("Educational Certificate", "Needed only in specific categories.", False),
        ],
        "steps": [
            s("Register on Passport Seva", "Create your account and log in."),
            s("Fill the application form", "Provide personal, family and address details exactly as in your documents."),
            s("Pay the fee and book an appointment", "Choose the nearest Passport Seva Kendra."),
            s("Visit the PSK with original documents", "Biometrics and document check happen here."),
            s("Police verification", "A police officer may verify your address, either before or after issue."),
            s("Track status online", "Use the file number given on the receipt."),
            s("Receive passport by post", "Keep the tracking number from India Post."),
        ],
    },
    {
        "name": "Aadhaar Enrolment / Update",
        "category": "Government",
        "description": "Enrol for a new Aadhaar or update demographic details.",
        "documents": [
            doc("Proof of Identity", "Any document from the UIDAI list of accepted identity proofs."),
            d(ADDR, True, "Any document from the UIDAI list of accepted address proofs."),
            doc("Date of Birth Proof", "Birth certificate, school certificate or passport.", False),
            doc("Parent / Guardian Aadhaar", "Needed when enrolling a child.", False),
        ],
        "steps": [
            s("Find a nearby Aadhaar Seva Kendra", "Search and book an appointment on the UIDAI website."),
            s("Fill the enrolment or correction form", "Carry originals of your supporting documents."),
            s("Biometric capture", "Fingerprints, iris scan and photograph are taken at the centre."),
            s("Collect acknowledgement slip", "It contains the Enrolment ID (EID)."),
            s("Check update status", "Track with the EID on the UIDAI portal."),
            s("Download e-Aadhaar", "Once generated, download it and verify your details."),
        ],
    },
    {
        "name": "PAN Card (New)",
        "category": "Government",
        "description": "Apply for a new Permanent Account Number.",
        "documents": [
            d(AADHAAR), d(PHOTO), d(SIGN),
            doc("Date of Birth Proof", "Birth certificate or school certificate.", False),
        ],
        "steps": [
            s("Choose the portal", "Apply through NSDL or UTIITSL (or the Income Tax portal for instant e-PAN)."),
            s("Fill the form carefully", "Name, date of birth and parent details must match Aadhaar."),
            s("Upload documents or use e-KYC", "Aadhaar e-KYC is the quickest route."),
            s("Pay the fee", "Use the online payment option."),
            s("Note the acknowledgement number", "Use it to track the application."),
            s("Receive e-PAN or physical card", "e-PAN usually comes by email first."),
        ],
    },
    {
        "name": "Driving Licence (Learner + Permanent)",
        "category": "Government",
        "description": "Get a learner's licence and then a permanent driving licence from the RTO.",
        "documents": [
            d(AADHAAR), d(ADDR), d(PHOTO), d(SIGN),
            doc("Age Proof", "Birth certificate or school certificate."),
            doc("Medical Certificate (Form 1A)", "Needed for some categories and age groups.", False),
        ],
        "steps": [
            s("Apply for a learner's licence on Parivahan", "Fill the form, upload documents and book the test slot."),
            s("Pass the learner test", "Computer-based test on traffic rules and signs."),
            s("Practise driving with L-plate", "Wait for the minimum period required before applying for the permanent licence."),
            s("Book the driving test", "Book a slot for the permanent licence."),
            s("Attend the driving test at the RTO", "Bring original documents and the vehicle where required."),
            s("Receive the licence", "It is delivered to your registered address."),
        ],
    },
    {
        "name": "Income Certificate",
        "category": "Government",
        "description": "Get an income certificate from your state e-district portal.",
        "documents": [
            d(AADHAAR), d(PHOTO), d(ADDR),
            doc("Self Declaration of Income", "Signed declaration, often on the format given by the state."),
            doc("Income Proof", "Salary slip, Form 16 or employer certificate if available.", False),
            doc("Ration Card", "Accepted as supporting family and address proof in many states.", False),
        ],
        "steps": [
            s("Open your state's e-district portal", "Register or log in with mobile number."),
            s("Select Income Certificate service", "Choose the correct service name."),
            s("Fill applicant and family income details", "Enter details carefully; they are verified."),
            s("Upload documents", "Use clear scans within the size limit."),
            s("Submit and note application number", "Download the acknowledgement."),
            s("Field verification", "A revenue official may verify details."),
            s("Download the certificate", "Download it from the portal once approved."),
        ],
    },
    {
        "name": "Domicile / Residence Certificate",
        "category": "Government",
        "description": "Get a domicile (nivas praman patra) certificate from your state portal.",
        "documents": [
            d(AADHAAR), d(PHOTO), d(ADDR),
            doc("Proof of Residence Duration", "School certificate, ration card or voter ID showing residence in the state.", True),
            doc("Self Declaration", "Signed declaration if required by your state.", False),
        ],
        "steps": [
            s("Open the e-district portal", "Log in or register."),
            s("Select Domicile / Residence Certificate", "Choose the service for your state."),
            s("Fill applicant details", "Enter name, parent name, address and duration of residence."),
            s("Upload documents and submit", "Keep the application number."),
            s("Verification by the local authority", "Tehsil or revenue officer may verify your details."),
            s("Download the certificate", "Download once the application is approved."),
        ],
    },
    {
        "name": "Voter ID (New Registration)",
        "category": "Government",
        "description": "Register as a new voter and get an EPIC card.",
        "documents": [
            d(AADHAAR, False), d(PHOTO), d(ADDR),
            doc("Age Proof", "Birth certificate, school certificate or passport."),
        ],
        "steps": [
            s("Check that you are eligible", "You must be an Indian citizen aged 18 or above on the qualifying date."),
            s("Fill Form 6 online", "Use the Voters' Service Portal or the Voter Helpline app."),
            s("Upload documents", "Photo, age proof and address proof."),
            s("Submit and note the reference ID", "Track your application with it."),
            s("Verification by the Booth Level Officer", "The officer may visit your address."),
            s("Receive or download your e-EPIC", "Your name appears on the electoral roll."),
        ],
    },
]
