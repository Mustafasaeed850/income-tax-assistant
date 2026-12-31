"""Which tool a message in the chat is about: "budget banao, salary 2 lakh" opens the budget. No model is involved.

A question is never taken for a command: it is answered, and the tool is only offered below the answer.
"""
import re

ABOUT = {                      # the first one that fits counts
    "folder": r"\bfolders?\b|فولڈر",
    "news": r"\bcirculars?\b|\bs\.?r\.?os?\b|\bnotifications?\b|\bfbr\b.{0,15}\b(?:news|updates?|announce\w*|elaan\w*)\b|\b(?:new|nay[aei]|nai)\b.{0,12}\bnotices\b|سرکلر|نوٹیفکیشن|نوٹیفیکیشن",
    "notice": r"\bnotices?\b|\bnotis\b|نوٹس",
    "payroll": r"\bpay\s?roll\b|پے\s?رول",
    "letter": r"\bletter\b|\bkhat\b|\bemail to (?:my )?(?:hr|employer|company)|خط\b",
    "traps": r"\btraps?\b|\bphand[ae]\w*|پھند",
    "simulator": r"\bslabs?\b|\bsimulat\w+|سلیب",
    "year": r"\b(?:whole|full|entire|poor[ae]|pur[ae])\s+(?:year|saal)|\bevery month|\bhar mah\w+|پورا سال|پورے سال|ہر مہین",
    "file": r"\bstep\s*by\s*step\b|\b(?:file|filing|submit|jama)\b.{0,25}\b(?:returns?|goshwar\w*|tax)\b|\b(?:returns?|goshwar\w*|tax)\b.{0,12}\b(?:file|filing|submit|jama)\b|(?:گوشوار\w*|ریٹرن).{0,12}(?:جمع|داخل|فائل)",
    "return": r"\breturns?\b|\bgoshwar\w*|گوشوار|ریٹرن",
    "budget": r"\bbudget\w*|\bbajat\b|بجٹ",
    "offers": r"\boffers?\b|\b(?:two|2|do|dono)\s+(?:salar(?:y|ies)|jobs?|tankh\w+|naukri\w*)|(?:دو|دونوں)\s+(?:تنخواہ|نوکری)|آفر",
    "savings": r"\b(?:lower|reduce|save|less)\b.{0,15}\btax\b|\btax\b.{0,12}\b(?:kam|bach\w+)|ٹیکس.{0,8}(?:کم|بچ)",
    "changes": r"\b(?:changes?|changed)\b.{0,20}\b(?:law|ordinance)|\b(?:law|ordinance|qanoon)\b.{0,20}\b(?:chang\w+|badl\w+|tabdeel\w*)|قانون.{0,15}(?:بدل|تبدیل)",
    "pay": r"\ballowances\b|\ballowance list\b|\b(?:all|every|sab|sar[ie]|saari|saare|har|tamam|jitn\w+)\b.{0,12}\ballowance|الاؤنسز",
    "map": r"\bmap\b|\bnaqsh\w*|نقش",
    "learned": r"\b(?:have you|you have|app)\b.{0,12}\blearn\w*|\bseekh[ae]\b|سیکھا",
}
DO = re.compile(r"(?i)\b(?:open|show|start|make|create|plan|build|prepare|write|draft|fill|compare|check|reply|find|kholo|kholein|khol|dikha\w*|ban[ao]\w*|likh\w*|kar[on]\w*|kar(?:ein|dein|do)|chal[ao]\w*|"
                r"shuru|chahiye|tay+ar|bhar\w*|dhoond\w*|nikaal\w*|nikalo)\b|کھول|دکھا|بنا|لکھ|کریں|کرو|کرنا|شروع|تیار|چاہیے|بھر|ڈھونڈ")
POLITE = re.compile(r"(?i)^\s*(?:please|kindly|(?:can|could|will) you|i (?:want|need|would like) to|help me|kya (?:aap|tum)|mujhe|mera|meri|mere|zara|کیا آپ|مجھے|میرا|میری)\s+(?:please\s+)?")
QUESTION = re.compile(r"(?i)[?؟]|\b(?:what|how|why|when|which|who|where|is|are|does|do i|should|must|can i|kya|kaise|kaisay|kyun?|kab|kitn\w+|kaun\w*|kis|kin|kahan|agar|if|zaroor\w*|tareeq\w*|tareek\w*|par[ea]g[ai]|ke liye|hot[aei]|jama)\b|کیا|کیسے|کیوں|کب|کتن|کون|کہاں|اگر|کس|کن|ضروری|ہوت|جمع|داخل")
GOT = re.compile(r"(?i)\b(?:a+y[aei]|mil[ai]|got|received|sent)\b|آیا|ملا")         # "FBR ka notice aya hai"
HELP = re.compile(r"(?i)\bhelp\b|\bmada+d\b|step\s*by\s*step|^\W*file my|مدد|قدم بہ قدم")
LONGEST = 40                   # words; a longer message is a story, not a command


def about(text):
    """The tool that the message has to do with, or None."""
    return next((name for name, words in ABOUT.items() if re.search(f"(?i){words}", text)), None)


def wanted(text):
    """The tool that the message tells the app to open, or None."""
    asked = POLITE.sub("", text)
    if asked != text:
        asked = asked.rstrip(" ?؟")            # "can you make a budget?" is not a question
    name, words = about(asked), len(asked.split())
    if name == "file" and HELP.search(text) and words <= LONGEST:
        return name
    told = DO.search(asked) or (name == "pay" and re.search(r"(?i)explain|samjh|\bbata|سمجھ|بتا", asked)) or words <= 2 or (name == "notice" and GOT.search(asked))
    return name if told and not QUESTION.search(asked) and words <= LONGEST else None
