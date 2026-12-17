"""A built-in base list of strong insults, slurs and sexual profanity, used where no reviewed moderation
dictionary has been set (league chat and league names). Matching uses match_discussion's normalisation
(case, accents, look-alike letters and digits such as f4ck), whole words, plus compacted forms.
Kept short on purpose: only words that are offensive in any football chat. Extend it in the admin
moderation dictionary once one is reviewed."""
import seo

BASE = {
    "en": ["fuck", "fucking", "fucker", "motherfucker", "shit", "bullshit", "bitch", "bastard", "asshole", "pussy", "slut", "whore", "nigger", "nigga", "faggot", "fag", "retard", "wanker", "twat", "dickhead"],
    "ar": ["كس", "كسمك", "كس امك", "شرموط", "شرموطة", "عرص", "منيوك", "متناك", "زب", "خول", "قحبة", "كلب ابن كلب",
           "ابن الكلب", "ابن القحبة", "يلعن ابوك", "طيز", "لوطي"],
    "ku": ["قەحبە", "قەحپە", "گووت", "گو بخۆ", "سەگباب", "حیز", "کونەکەر", "دایکت بگێم", "گێم", "قوزی", "قوز",
           "ئەسپی دایکت", "بێ شەرەف", "بێناموس"],
    "fa": ["کسکش", "کس کش", "جنده", "کیر", "کس", "کونی", "حرومزاده", "مادرجنده", "خارکسده", "گاییدم", "بی ناموس", "لاشی"],
    "tr": ["amk", "amına", "orospu", "orospu çocuğu", "piç", "sik", "siktir", "yarrak", "göt", "ibne", "pezevenk", "kahpe"],
    "es": ["mierda", "cabrón", "cabron", "coño", "pendejo", "gilipollas", "maricón", "maricon", "joder", "verga"],
    "pt": ["porra", "caralho", "merda", "viado", "buceta", "filho da puta", "cu", "arrombado", "corno"],
    "fr": ["putain", "merde", "connard", "connasse", "salope", "enculé", "encule", "fils de pute", "batard"],
    "de": ["scheiße", "scheisse", "arschloch", "hurensohn", "fotze", "wichser", "schlampe", "missgeburt", "spast"],
    "it": ["cazzo", "stronzo", "vaffanculo", "puttana", "troia", "coglione", "merda", "frocio"],
    "id": ["bangsat", "kontol", "memek", "ngentot", "bajingan", "goblok", "tolol", "brengsek"],
    "hi": ["madarchod", "behenchod", "bhenchod", "chutiya", "bhosdike", "gandu", "randi", "मादरचोद", "बहनचोद", "चूतिया", "रंडी"],
    "nl": ["kut", "klootzak", "hoer", "tering", "godverdomme"],
    "pl": ["kurwa", "chuj", "pierdol", "jebać", "jebac", "skurwysyn", "pizda", "cwel"],
    "sv": ["fitta", "kuk", "jävla", "javla", "knulla"],
    "no": ["faen", "fitte", "kuk", "jævla", "javla"],
    "ja": ["死ね", "クソ野郎", "まんこ", "ちんこ"],
    "ko": ["씨발", "시발", "병신", "개새끼", "좆", "니미"],
    "vi": ["địt", "đụ", "đéo", "lồn", "cặc", "đĩ", "dit me", "du ma"],
    "th": ["เหี้ย", "ควย", "หี", "สัส", "เย็ด", "อีดอก"],
}


def policy():
    """In the shape match_discussion.moderation_decision expects."""
    return {"languages": {lang: list(BASE.get(lang, [])) for lang in seo.LANGUAGES},
            "transliterations": [w for words in BASE.values() for w in words if w.isascii()]}
