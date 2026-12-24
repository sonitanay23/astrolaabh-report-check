"""How to confirm a report with the lab that issued it.

Reading a report tells us what the DOCUMENT says. Only the lab's own database can say whether
the document is genuine and unaltered. For each lab we store the official way to check.

automatic: None means no free, permitted way for software to check (a person must look it up).
GIA offers an official API (Report Results API) for companies with a GIA lab account; it is
listed here so AstroLaabh could switch it on later, but this tool does not call it.
"""
import re

LABS = [
    {"key": "gia", "name": "GIA (Gemological Institute of America)",
     "match": [r"\bgia\b", r"gemological institute of america"],
     "url": "https://www.gia.edu/report-check-landing",
     "needs": ["report number"],
     "note": "GIA's page asks you to confirm you are a person (CAPTCHA), so this is done by hand.",
     "automatic": "Possible with the GIA Report Results API (needs a GIA laboratory account and API access)."},
    {"key": "lotus", "name": "Lotus Gemology",
     "match": [r"lotus gemology", r"\blotus\b"],
     "url": "https://www.lotusgemology.com/reports/report-lookup-guide",
     "needs": ["report number (with the hyphen)", "PIN"],
     "note": "The PIN is printed on the report. New reports can take a few days to appear online."},
    {"key": "agl", "name": "AGL (American Gemological Laboratories)",
     "match": [r"\bagl\b", r"american gemological laborator"],
     "url": "mailto:agl@aglgemlab.com",
     "needs": ["report (document) number"],
     "note": "AGL has no online report check. Verify by email (agl@aglgemlab.com) or phone (+1 212-704-0727)."},
    {"key": "gubelin", "name": "Gübelin Gem Lab",
     "match": [r"g(ü|u|ue)belin"],
     "url": "https://gubelingemlab.com/en/gemlab/report-verification",
     "needs": ["report number", "verification number (back of reports issued after 2018)"],
     "note": "The online database only covers reports issued after 2011."},
    {"key": "gii", "name": "GII (Gemmological Institute of India)",
     "match": [r"\bgii\b", r"gemmological institute of india"],
     "url": "https://giionline.com",
     "needs": ["certificate number"],
     "note": "Use 'Certificate Verification' on the home page. Online data starts from 1 April 2013."},
    {"key": "iigj", "name": "IIGJ Research & Laboratories (GJEPC)",
     "match": [r"\biigj\b", r"gjepc", r"gtl jaipur", r"gem testing laboratory.*jaipur"],
     "url": "https://iigjrlc.com/",
     "needs": ["certificate (Ref.) number"],
     "note": "Older reports from the Jaipur lab print www.gtljaipur.info as their verification site."},
    {"key": "igi", "name": "IGI (International Gemological Institute)",
     "match": [r"\bigi\b", r"international gemological institute"],
     "url": "https://www.igi.org/",
     "needs": ["report number"],
     "note": "Use 'Verify your report' on IGI's website."},
    {"key": "grs", "name": "GRS (GemResearch Swisslab)",
     "match": [r"\bgrs\b", r"gemresearch"],
     "url": "https://www.gemresearch.ch/report-verification",
     "needs": ["report number"], "note": ""},
    {"key": "ssef", "name": "SSEF (Swiss Gemmological Institute)",
     "match": [r"\bssef\b", r"swiss gemmological institute"],
     "url": "https://www.ssef.ch/",
     "needs": ["report number"],
     "note": "Use SSEF's report verification on its website."},
]


def find_lab(lab_name, document_text=""):
    """Identify the lab from the extracted lab name, falling back to the document text."""
    for source in (lab_name or "", document_text or ""):
        s = source.lower()
        for lab in LABS:
            if any(re.search(p, s) for p in lab["match"]):
                return lab
    return None


def find_pin(document_text):
    """Some labs print a PIN or verification code needed for the online lookup."""
    m = re.search(r"\b(?:PIN|verification (?:code|number))\s*(?:No\.?|Number)?\s*[:#]?\s*([A-Z0-9]{4,})",
                  document_text or "", re.I)
    return m.group(1) if m else None


def verification(fields, document_text):
    lab_name = fields["lab_name"].get("value")
    number = fields["report_number"].get("value")
    lab = find_lab(lab_name, document_text)
    pin = find_pin(document_text)
    printed = re.search(r"(www\.[a-z0-9\-]+\.[a-z.]+)[^\n]{0,30}verify|verify[^\n]{0,40}?(www\.[a-z0-9\-]+\.[a-z.]+)",
                        document_text or "", re.I)
    printed_site = (printed.group(1) or printed.group(2)) if printed else None
    return {
        "checked": False,
        "note": "This tool reads what the document says. It cannot tell whether the document is genuine, "
                "unaltered, or belongs to this stone. Only the issuing lab can confirm that.",
        "lab": lab["name"] if lab else (lab_name or "Unknown lab"),
        "url": lab["url"] if lab else None,
        "report_number": number,
        "pin": pin,
        "needs": lab["needs"] if lab else ["report number"],
        "lab_note": lab["note"] if lab else "Find the issuing lab's report verification page.",
        "printed_verification_site": printed_site,
        "automatic": (lab or {}).get("automatic"),
        "how_to_verify": (f"{lab['name']}: {lab['url']}" if lab else
                          "Find the issuing lab's report verification page and enter the report number."),
    }
