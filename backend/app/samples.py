"""Sample content for the multilingual chatbot, campaigns and the document library.

Draft translations, to be checked by native speakers before real use.
Added by upgrade.py only where missing, so existing data is never overwritten.
"""
import hashlib
import json
import secrets
from datetime import date, datetime, timedelta

from sqlalchemy import select

from . import services as S
from .db import BASE_DIR
from .models import Campaign, Document, DocumentEvent, DocumentVersion, Festival, Household, Question

# Theme of each question already in the bank.
SECTIONS = {
    "How do you usually get rid of old clothes?": "Clothes",
    "Do you clear out more than usual before festivals?": "Festivals",
    "What matters most to you in a pickup service?": "General",
    "Would a voice note or a call-back be easier than typing?": "General",
    "Would you give clothes to waste pickers if you could see where they go?": "Clothes",
    "Would a reward or voucher bring you back to the service?": "Rewards",
    "Who in your home decides what to throw away?": "Habits",
    "Would a fair price per kg bring you to this service?": "Rewards",
    "Did you clean out your home before Diwali this year?": "Festivals",
    "What did you clear out most for Diwali?": "Festivals",
    "Would you join a Christmas collection drive in your area?": "Festivals",
    "After the rains, do you have damp cardboard or paper to give?": "Paper and metal",
    "During the rains, where do you keep dry waste until pickup?": "Habits",
    "In the summer holidays, do you clear out school books and notebooks?": "Paper and metal",
    "Who helps you sort waste at home?": "Habits",
    "Do you sell newspapers to a kabadiwala now?": "Paper and metal",
    "Would you like a reminder before a monthly pickup?": "General",
    "Do you buy second-hand clothes or furniture?": "Reuse",
}

# Questions written for particular people at particular times, so campaigns differ by profile.
# (text, options, trait, section, gender, age bands, season, festival)
CAMPAIGN_QUESTIONS = [
    ("Before Diwali, do you give away old school books, toys or clothes?",
     ["Yes, to younger children", "Yes, to a charity", "We keep them", "Not sure"], "Gives away before Diwali", "Festivals", "Woman", "Under 18", "Any", "Diwali"),
    ("Would you like to help collect waste from your neighbours for a Diwali drive?",
     ["Yes", "Maybe", "No"], "Would volunteer", "Festivals", "Any", "Under 18", "Any", "Diwali"),
    ("Does your school teach you how to sort waste?", ["Yes", "A little", "No"], "Learns sorting at school", "Habits", "Any", "Under 18", "Any", None),
    ("Do you sort old sarees and dress material before Diwali?",
     ["Yes, I reuse them", "Yes, I give them away", "No"], "Sarees before Diwali", "Clothes", "Woman", "26–40, 41–60, 60+", "Any", "Diwali"),
    ("Do you replace kitchen utensils before Diwali? What happens to the old ones?",
     ["Sold to a kabadiwala", "Given away", "Kept at home", "Thrown away"], "Old utensils", "Paper and metal", "Woman", "26–40, 41–60", "Any", "Diwali"),
    ("Before Diwali, do you clear out old electronics or wires?",
     ["Yes, I sell them", "Yes, I throw them away", "They stay at home", "I don't have any"], "Old electronics", "E-waste", "Man", "26–40, 41–60", "Any", "Diwali"),
    ("Do you sell old newspapers and metal before Diwali for extra cash?",
     ["Yes, every year", "Sometimes", "No"], "Sells before Diwali", "Paper and metal", "Man", "26–40, 41–60, 60+", "Any", "Diwali"),
    ("Is carrying waste out before Diwali hard for you?", ["Yes, I need help", "Sometimes", "No"], "Needs help carrying", "Habits", "Any", "60+", "Any", "Diwali"),
    ("Would you post about a Diwali clean-out drive on social media?", ["Yes", "Maybe", "No"], "Would share online", "Rewards", "Any", "18–25", "Any", "Diwali"),
    ("After the rains, do you wash and store old clothes before giving them?", ["Yes", "Sometimes", "No"], "Washes clothes first", "Clothes", "Woman", "Any", "Post-monsoon", None),
    ("Do you give old decorations or gift wrapping for recycling after Christmas?", ["Yes", "Sometimes", "No"], "Recycles after Christmas", "Reuse", "Any", "Any", "Any", "Christmas"),
]

# English question -> {language: (question, [choices in the same order])}
T = {
    "How do you usually get rid of old clothes?": {
        "Hindi": ("आप पुराने कपड़े आमतौर पर कैसे हटाते हैं?", ["घरेलू सहायक को देते हैं", "किसी NGO या संस्था को देते हैं", "बेचते या बदलते हैं", "कचरे में डाल देते हैं"]),
        "Kannada": ("ಹಳೆಯ ಬಟ್ಟೆಗಳನ್ನು ಸಾಮಾನ್ಯವಾಗಿ ಹೇಗೆ ವಿಲೇವಾರಿ ಮಾಡುತ್ತೀರಿ?", ["ಮನೆಗೆಲಸದವರಿಗೆ ಕೊಡುತ್ತೇವೆ", "NGO ಅಥವಾ ಸಂಸ್ಥೆಗೆ ಕೊಡುತ್ತೇವೆ", "ಮಾರುತ್ತೇವೆ ಅಥವಾ ಬದಲಾಯಿಸುತ್ತೇವೆ", "ಕಸಕ್ಕೆ ಹಾಕುತ್ತೇವೆ"]),
        "Tamil": ("பழைய துணிகளை வழக்கமாக எப்படி அகற்றுகிறீர்கள்?", ["வீட்டு உதவியாளருக்குக் கொடுப்போம்", "NGO அல்லது அறக்கட்டளைக்குக் கொடுப்போம்", "விற்போம் அல்லது மாற்றுவோம்", "குப்பையில் போடுவோம்"]),
    },
    "Do you clear out more than usual before festivals?": {
        "Hindi": ("क्या त्योहारों से पहले आप सामान्य से ज़्यादा सामान निकालते हैं?", ["हाँ, बहुत ज़्यादा", "थोड़ा ज़्यादा", "कोई फ़र्क नहीं"]),
        "Kannada": ("ಹಬ್ಬಗಳ ಮೊದಲು ಸಾಮಾನ್ಯಕ್ಕಿಂತ ಹೆಚ್ಚು ವಸ್ತುಗಳನ್ನು ತೆರವುಗೊಳಿಸುತ್ತೀರಾ?", ["ಹೌದು, ತುಂಬಾ ಹೆಚ್ಚು", "ಸ್ವಲ್ಪ ಹೆಚ್ಚು", "ವ್ಯತ್ಯಾಸವಿಲ್ಲ"]),
        "Tamil": ("பண்டிகைகளுக்கு முன் வழக்கத்தைவிட அதிகமாகப் பொருட்களை அகற்றுகிறீர்களா?", ["ஆம், மிக அதிகமாக", "கொஞ்சம் அதிகமாக", "வித்தியாசம் இல்லை"]),
    },
    "What matters most to you in a pickup service?": {
        "Hindi": ("पिकअप सेवा में आपके लिए सबसे ज़रूरी क्या है?", ["समय पर आना", "सही दाम", "यह जानना कि कचरा कहाँ जाता है", "मेरे लिए कम मेहनत"]),
        "Kannada": ("ಪಿಕಪ್ ಸೇವೆಯಲ್ಲಿ ನಿಮಗೆ ಅತ್ಯಂತ ಮುಖ್ಯವಾದುದು ಯಾವುದು?", ["ಸರಿಯಾದ ಸಮಯ", "ನ್ಯಾಯಯುತ ಬೆಲೆ", "ತ್ಯಾಜ್ಯ ಎಲ್ಲಿಗೆ ಹೋಗುತ್ತದೆ ಎಂದು ತಿಳಿಯುವುದು", "ನನಗೆ ಕಡಿಮೆ ಶ್ರಮ"]),
        "Tamil": ("பிக்கப் சேவையில் உங்களுக்கு மிக முக்கியமானது எது?", ["சரியான நேரம்", "நியாயமான விலை", "கழிவு எங்கே போகிறது எனத் தெரிவது", "எனக்குக் குறைந்த சிரமம்"]),
    },
    "Would a voice note or a call-back be easier than typing?": {
        "Hindi": ("क्या लिखने के बजाय वॉइस नोट या कॉल-बैक आसान होगा?", ["वॉइस नोट", "कॉल-बैक", "लिखना ठीक है"]),
        "Kannada": ("ಬರೆಯುವುದಕ್ಕಿಂತ ಧ್ವನಿ ಸಂದೇಶ ಅಥವಾ ಮರು ಕರೆ ಸುಲಭವೇ?", ["ಧ್ವನಿ ಸಂದೇಶ", "ಮರು ಕರೆ", "ಬರೆಯುವುದು ಸರಿ"]),
        "Tamil": ("எழுதுவதைவிட குரல் செய்தி அல்லது திரும்ப அழைப்பு எளிதா?", ["குரல் செய்தி", "திரும்ப அழைப்பு", "எழுதுவது பரவாயில்லை"]),
    },
    "Would you give clothes to waste pickers if you could see where they go?": {
        "Hindi": ("अगर आपको पता चले कि कपड़े कहाँ जाते हैं, तो क्या आप उन्हें कचरा बीनने वालों को देंगे?", ["हाँ", "शायद", "नहीं"]),
        "Kannada": ("ಬಟ್ಟೆಗಳು ಎಲ್ಲಿಗೆ ಹೋಗುತ್ತವೆ ಎಂದು ನೋಡಲು ಸಾಧ್ಯವಾದರೆ, ಅವನ್ನು ತ್ಯಾಜ್ಯ ಆಯುವವರಿಗೆ ಕೊಡುತ್ತೀರಾ?", ["ಹೌದು", "ಬಹುಶಃ", "ಇಲ್ಲ"]),
        "Tamil": ("துணிகள் எங்கே போகின்றன என்று பார்க்க முடிந்தால், அவற்றைக் கழிவு சேகரிப்பாளர்களுக்குக் கொடுப்பீர்களா?", ["ஆம்", "இருக்கலாம்", "இல்லை"]),
    },
    "Would a reward or voucher bring you back to the service?": {
        "Hindi": ("क्या कोई इनाम या वाउचर आपको फिर से यह सेवा लेने के लिए प्रेरित करेगा?", ["हाँ", "शायद", "नहीं"]),
        "Kannada": ("ಬಹುಮಾನ ಅಥವಾ ವೋಚರ್ ನಿಮ್ಮನ್ನು ಮತ್ತೆ ಈ ಸೇವೆಗೆ ಕರೆತರುತ್ತದೆಯೇ?", ["ಹೌದು", "ಬಹುಶಃ", "ಇಲ್ಲ"]),
        "Tamil": ("பரிசு அல்லது வவுச்சர் உங்களை மீண்டும் இந்தச் சேவைக்குக் கொண்டுவருமா?", ["ஆம்", "இருக்கலாம்", "இல்லை"]),
    },
    "Who in your home decides what to throw away?": {
        "Hindi": ("आपके घर में कौन तय करता है कि क्या फेंकना है?", ["मैं", "परिवार का कोई और सदस्य", "घरेलू सहायक", "हमारा अपार्टमेंट ऑफ़िस"]),
        "Kannada": ("ನಿಮ್ಮ ಮನೆಯಲ್ಲಿ ಏನನ್ನು ಎಸೆಯಬೇಕೆಂದು ಯಾರು ನಿರ್ಧರಿಸುತ್ತಾರೆ?", ["ನಾನು", "ಕುಟುಂಬದ ಇನ್ನೊಬ್ಬ ಸದಸ್ಯ", "ಮನೆಗೆಲಸದವರು", "ನಮ್ಮ ಅಪಾರ್ಟ್‌ಮೆಂಟ್ ಕಚೇರಿ"]),
        "Tamil": ("உங்கள் வீட்டில் எதைத் தூக்கி எறிவது என்று யார் முடிவு செய்கிறார்கள்?", ["நான்", "குடும்பத்தின் வேறு ஒருவர்", "வீட்டு உதவியாளர்", "எங்கள் அடுக்குமாடி அலுவலகம்"]),
    },
    "Would a fair price per kg bring you to this service?": {
        "Hindi": ("क्या प्रति किलो सही दाम मिलने पर आप यह सेवा लेंगे?", ["हाँ", "शायद", "नहीं"]),
        "Kannada": ("ಕೆ.ಜಿಗೆ ನ್ಯಾಯಯುತ ಬೆಲೆ ಸಿಕ್ಕರೆ ನೀವು ಈ ಸೇವೆಗೆ ಬರುತ್ತೀರಾ?", ["ಹೌದು", "ಬಹುಶಃ", "ಇಲ್ಲ"]),
        "Tamil": ("ஒரு கிலோவுக்கு நியாயமான விலை கிடைத்தால் இந்தச் சேவைக்கு வருவீர்களா?", ["ஆம்", "இருக்கலாம்", "இல்லை"]),
    },
    "Did you clean out your home before Diwali this year?": {
        "Hindi": ("क्या इस साल दिवाली से पहले आपने घर की सफ़ाई की?", ["हाँ, बड़ी सफ़ाई", "थोड़ी", "नहीं"]),
        "Kannada": ("ಈ ವರ್ಷ ದೀಪಾವಳಿಗೆ ಮೊದಲು ಮನೆ ಸ್ವಚ್ಛಗೊಳಿಸಿದಿರಾ?", ["ಹೌದು, ದೊಡ್ಡ ಸ್ವಚ್ಛತೆ", "ಸ್ವಲ್ಪ", "ಇಲ್ಲ"]),
        "Tamil": ("இந்த ஆண்டு தீபாவளிக்கு முன் வீட்டைச் சுத்தம் செய்தீர்களா?", ["ஆம், பெரிய சுத்தம்", "கொஞ்சம்", "இல்லை"]),
    },
    "What did you clear out most for Diwali?": {
        "Hindi": ("दिवाली के लिए आपने सबसे ज़्यादा क्या निकाला?", ["पुराने कपड़े", "कागज़ और गत्ता", "बर्तन और धातु", "इलेक्ट्रॉनिक सामान"]),
        "Kannada": ("ದೀಪಾವಳಿಗಾಗಿ ನೀವು ಹೆಚ್ಚಾಗಿ ಏನನ್ನು ತೆರವುಗೊಳಿಸಿದಿರಿ?", ["ಹಳೆಯ ಬಟ್ಟೆಗಳು", "ಕಾಗದ ಮತ್ತು ರಟ್ಟು", "ಪಾತ್ರೆಗಳು ಮತ್ತು ಲೋಹ", "ಎಲೆಕ್ಟ್ರಾನಿಕ್ಸ್"]),
        "Tamil": ("தீபாவளிக்காக அதிகமாக எதை அகற்றினீர்கள்?", ["பழைய துணிகள்", "காகிதம் மற்றும் அட்டை", "பாத்திரங்கள் மற்றும் உலோகம்", "மின்னணுப் பொருட்கள்"]),
    },
    "Would you join a Christmas collection drive in your area?": {
        "Hindi": ("क्या आप अपने इलाके में क्रिसमस संग्रह अभियान में शामिल होंगे?", ["हाँ", "शायद", "नहीं"]),
        "Kannada": ("ನಿಮ್ಮ ಪ್ರದೇಶದಲ್ಲಿ ಕ್ರಿಸ್‌ಮಸ್ ಸಂಗ್ರಹ ಅಭಿಯಾನಕ್ಕೆ ಸೇರುತ್ತೀರಾ?", ["ಹೌದು", "ಬಹುಶಃ", "ಇಲ್ಲ"]),
        "Tamil": ("உங்கள் பகுதியில் கிறிஸ்துமஸ் சேகரிப்பு முகாமில் சேருவீர்களா?", ["ஆம்", "இருக்கலாம்", "இல்லை"]),
    },
    "After the rains, do you have damp cardboard or paper to give?": {
        "Hindi": ("बारिश के बाद, क्या आपके पास देने के लिए गीला गत्ता या कागज़ है?", ["हाँ", "कुछ", "नहीं"]),
        "Kannada": ("ಮಳೆಯ ನಂತರ, ಕೊಡಲು ತೇವವಾದ ರಟ್ಟು ಅಥವಾ ಕಾಗದ ಇದೆಯೇ?", ["ಹೌದು", "ಸ್ವಲ್ಪ", "ಇಲ್ಲ"]),
        "Tamil": ("மழைக்குப் பிறகு, கொடுக்க ஈரமான அட்டை அல்லது காகிதம் உள்ளதா?", ["ஆம்", "கொஞ்சம்", "இல்லை"]),
    },
    "During the rains, where do you keep dry waste until pickup?": {
        "Hindi": ("बारिश में, पिकअप तक आप सूखा कचरा कहाँ रखते हैं?", ["बालकनी", "स्टोर रूम", "रसोई", "हम जल्दी दे देते हैं"]),
        "Kannada": ("ಮಳೆಗಾಲದಲ್ಲಿ, ಪಿಕಪ್‌ವರೆಗೆ ಒಣ ತ್ಯಾಜ್ಯವನ್ನು ಎಲ್ಲಿ ಇಡುತ್ತೀರಿ?", ["ಬಾಲ್ಕನಿ", "ಉಗ್ರಾಣ ಕೊಠಡಿ", "ಅಡುಗೆಮನೆ", "ಬೇಗ ಕೊಟ್ಟುಬಿಡುತ್ತೇವೆ"]),
        "Tamil": ("மழைக்காலத்தில், பிக்கப் வரை உலர் கழிவை எங்கே வைக்கிறீர்கள்?", ["பால்கனி", "சேமிப்பு அறை", "சமையலறை", "சீக்கிரம் கொடுத்துவிடுவோம்"]),
    },
    "In the summer holidays, do you clear out school books and notebooks?": {
        "Hindi": ("गर्मी की छुट्टियों में, क्या आप स्कूल की किताबें और कॉपियाँ निकालते हैं?", ["हाँ", "कभी-कभी", "नहीं"]),
        "Kannada": ("ಬೇಸಿಗೆ ರಜೆಯಲ್ಲಿ ಶಾಲಾ ಪುಸ್ತಕಗಳು ಮತ್ತು ನೋಟ್‌ಬುಕ್‌ಗಳನ್ನು ತೆರವುಗೊಳಿಸುತ್ತೀರಾ?", ["ಹೌದು", "ಕೆಲವೊಮ್ಮೆ", "ಇಲ್ಲ"]),
        "Tamil": ("கோடை விடுமுறையில் பள்ளிப் புத்தகங்கள், நோட்டுகளை அகற்றுகிறீர்களா?", ["ஆம்", "சில நேரங்களில்", "இல்லை"]),
    },
    "Who helps you sort waste at home?": {
        "Hindi": ("घर पर कचरा छाँटने में आपकी मदद कौन करता है?", ["मैं खुद करती हूँ", "परिवार का सदस्य", "घरेलू सहायक", "कोई नहीं छाँटता"]),
        "Kannada": ("ಮನೆಯಲ್ಲಿ ತ್ಯಾಜ್ಯ ವಿಂಗಡಿಸಲು ನಿಮಗೆ ಯಾರು ಸಹಾಯ ಮಾಡುತ್ತಾರೆ?", ["ನಾನೇ ಮಾಡುತ್ತೇನೆ", "ಕುಟುಂಬದ ಸದಸ್ಯ", "ಮನೆಗೆಲಸದವರು", "ಯಾರೂ ವಿಂಗಡಿಸುವುದಿಲ್ಲ"]),
        "Tamil": ("வீட்டில் கழிவைப் பிரிக்க உங்களுக்கு யார் உதவுகிறார்கள்?", ["நானே செய்கிறேன்", "குடும்ப உறுப்பினர்", "வீட்டு உதவியாளர்", "யாரும் பிரிப்பதில்லை"]),
    },
    "Do you sell newspapers to a kabadiwala now?": {
        "Hindi": ("क्या आप अभी अख़बार कबाड़ीवाले को बेचते हैं?", ["हाँ, हर महीने", "कभी-कभी", "नहीं"]),
        "Kannada": ("ಈಗ ನೀವು ದಿನಪತ್ರಿಕೆಗಳನ್ನು ಗುಜರಿಯವರಿಗೆ ಮಾರುತ್ತೀರಾ?", ["ಹೌದು, ಪ್ರತಿ ತಿಂಗಳು", "ಕೆಲವೊಮ್ಮೆ", "ಇಲ್ಲ"]),
        "Tamil": ("இப்போது செய்தித்தாள்களைப் பழைய பொருள் வியாபாரிக்கு விற்கிறீர்களா?", ["ஆம், ஒவ்வொரு மாதமும்", "சில நேரங்களில்", "இல்லை"]),
    },
    "Would you like a reminder before a monthly pickup?": {
        "Hindi": ("क्या आप मासिक पिकअप से पहले याद दिलाना चाहेंगे?", ["व्हाट्सऐप संदेश", "फ़ोन कॉल", "याद नहीं दिलाना"]),
        "Kannada": ("ಮಾಸಿಕ ಪಿಕಪ್‌ಗೆ ಮೊದಲು ಜ್ಞಾಪನೆ ಬೇಕೇ?", ["ವಾಟ್ಸಾಪ್ ಸಂದೇಶ", "ಫೋನ್ ಕರೆ", "ಜ್ಞಾಪನೆ ಬೇಡ"]),
        "Tamil": ("மாதாந்திர பிக்கப்புக்கு முன் நினைவூட்டல் வேண்டுமா?", ["வாட்ஸ்அப் செய்தி", "தொலைபேசி அழைப்பு", "நினைவூட்டல் வேண்டாம்"]),
    },
    "Do you buy second-hand clothes or furniture?": {
        "Hindi": ("क्या आप पुराने (सेकंड-हैंड) कपड़े या फ़र्नीचर ख़रीदते हैं?", ["अक्सर", "कभी-कभी", "कभी नहीं"]),
        "Kannada": ("ನೀವು ಬಳಸಿದ ಬಟ್ಟೆ ಅಥವಾ ಪೀಠೋಪಕರಣ ಖರೀದಿಸುತ್ತೀರಾ?", ["ಆಗಾಗ", "ಕೆಲವೊಮ್ಮೆ", "ಎಂದಿಗೂ ಇಲ್ಲ"]),
        "Tamil": ("பயன்படுத்திய துணிகள் அல்லது தளவாடங்களை வாங்குகிறீர்களா?", ["அடிக்கடி", "சில நேரங்களில்", "ஒருபோதும் இல்லை"]),
    },
    "Before Diwali, do you give away old school books, toys or clothes?": {
        "Hindi": ("दिवाली से पहले, क्या तुम पुरानी स्कूल की किताबें, खिलौने या कपड़े दे देती हो?", ["हाँ, छोटे बच्चों को", "हाँ, किसी संस्था को", "हम रख लेते हैं", "पता नहीं"]),
        "Kannada": ("ದೀಪಾವಳಿಗೆ ಮೊದಲು ಹಳೆಯ ಶಾಲಾ ಪುಸ್ತಕ, ಆಟಿಕೆ ಅಥವಾ ಬಟ್ಟೆಗಳನ್ನು ಕೊಟ್ಟುಬಿಡುತ್ತೀಯಾ?", ["ಹೌದು, ಚಿಕ್ಕ ಮಕ್ಕಳಿಗೆ", "ಹೌದು, ಸಂಸ್ಥೆಗೆ", "ನಾವು ಇಟ್ಟುಕೊಳ್ಳುತ್ತೇವೆ", "ಗೊತ್ತಿಲ್ಲ"]),
        "Tamil": ("தீபாவளிக்கு முன், பழைய பள்ளிப் புத்தகங்கள், பொம்மைகள் அல்லது துணிகளைக் கொடுத்துவிடுவாயா?", ["ஆம், சிறு குழந்தைகளுக்கு", "ஆம், ஒரு அமைப்புக்கு", "நாங்கள் வைத்துக்கொள்வோம்", "தெரியாது"]),
    },
    "Would you like to help collect waste from your neighbours for a Diwali drive?": {
        "Hindi": ("क्या तुम दिवाली अभियान के लिए पड़ोसियों से कचरा इकट्ठा करने में मदद करना चाहोगे?", ["हाँ", "शायद", "नहीं"]),
        "Kannada": ("ದೀಪಾವಳಿ ಅಭಿಯಾನಕ್ಕಾಗಿ ನೆರೆಹೊರೆಯವರಿಂದ ತ್ಯಾಜ್ಯ ಸಂಗ್ರಹಿಸಲು ಸಹಾಯ ಮಾಡಲು ಬಯಸುತ್ತೀಯಾ?", ["ಹೌದು", "ಬಹುಶಃ", "ಇಲ್ಲ"]),
        "Tamil": ("தீபாவளி முகாமுக்காக அக்கம்பக்கத்தினரிடமிருந்து கழிவு சேகரிக்க உதவ விரும்புகிறாயா?", ["ஆம்", "இருக்கலாம்", "இல்லை"]),
    },
    "Does your school teach you how to sort waste?": {
        "Hindi": ("क्या तुम्हारा स्कूल कचरा छाँटना सिखाता है?", ["हाँ", "थोड़ा", "नहीं"]),
        "Kannada": ("ನಿಮ್ಮ ಶಾಲೆ ತ್ಯಾಜ್ಯ ವಿಂಗಡಿಸುವುದನ್ನು ಕಲಿಸುತ್ತದೆಯೇ?", ["ಹೌದು", "ಸ್ವಲ್ಪ", "ಇಲ್ಲ"]),
        "Tamil": ("உன் பள்ளி கழிவைப் பிரிப்பது எப்படி என்று கற்றுக்கொடுக்கிறதா?", ["ஆம்", "கொஞ்சம்", "இல்லை"]),
    },
    "Do you sort old sarees and dress material before Diwali?": {
        "Hindi": ("क्या आप दिवाली से पहले पुरानी साड़ियाँ और ड्रेस का कपड़ा छाँटती हैं?", ["हाँ, फिर से इस्तेमाल करती हूँ", "हाँ, दे देती हूँ", "नहीं"]),
        "Kannada": ("ದೀಪಾವಳಿಗೆ ಮೊದಲು ಹಳೆಯ ಸೀರೆಗಳು ಮತ್ತು ಉಡುಪಿನ ಬಟ್ಟೆಗಳನ್ನು ವಿಂಗಡಿಸುತ್ತೀರಾ?", ["ಹೌದು, ಮರುಬಳಸುತ್ತೇನೆ", "ಹೌದು, ಕೊಟ್ಟುಬಿಡುತ್ತೇನೆ", "ಇಲ್ಲ"]),
        "Tamil": ("தீபாவளிக்கு முன் பழைய புடவைகள், ஆடைத் துணிகளைப் பிரிக்கிறீர்களா?", ["ஆம், மீண்டும் பயன்படுத்துவேன்", "ஆம், கொடுத்துவிடுவேன்", "இல்லை"]),
    },
    "Do you replace kitchen utensils before Diwali? What happens to the old ones?": {
        "Hindi": ("क्या आप दिवाली से पहले रसोई के बर्तन बदलती हैं? पुराने बर्तनों का क्या होता है?", ["कबाड़ीवाले को बेचे", "दे दिए", "घर पर रखे हैं", "फेंक दिए"]),
        "Kannada": ("ದೀಪಾವಳಿಗೆ ಮೊದಲು ಅಡುಗೆಮನೆ ಪಾತ್ರೆಗಳನ್ನು ಬದಲಾಯಿಸುತ್ತೀರಾ? ಹಳೆಯವು ಏನಾಗುತ್ತವೆ?", ["ಗುಜರಿಯವರಿಗೆ ಮಾರಿದೆ", "ಕೊಟ್ಟುಬಿಟ್ಟೆ", "ಮನೆಯಲ್ಲೇ ಇವೆ", "ಎಸೆದೆ"]),
        "Tamil": ("தீபாவளிக்கு முன் சமையலறைப் பாத்திரங்களை மாற்றுகிறீர்களா? பழையவை என்ன ஆகின்றன?", ["பழைய பொருள் வியாபாரிக்கு விற்றோம்", "கொடுத்துவிட்டோம்", "வீட்டிலேயே உள்ளன", "தூக்கி எறிந்தோம்"]),
    },
    "Before Diwali, do you clear out old electronics or wires?": {
        "Hindi": ("दिवाली से पहले, क्या आप पुराने इलेक्ट्रॉनिक्स या तार निकालते हैं?", ["हाँ, बेच देता हूँ", "हाँ, फेंक देता हूँ", "घर पर ही रहते हैं", "मेरे पास नहीं हैं"]),
        "Kannada": ("ದೀಪಾವಳಿಗೆ ಮೊದಲು ಹಳೆಯ ಎಲೆಕ್ಟ್ರಾನಿಕ್ಸ್ ಅಥವಾ ತಂತಿಗಳನ್ನು ತೆರವುಗೊಳಿಸುತ್ತೀರಾ?", ["ಹೌದು, ಮಾರುತ್ತೇನೆ", "ಹೌದು, ಎಸೆಯುತ್ತೇನೆ", "ಮನೆಯಲ್ಲೇ ಇರುತ್ತವೆ", "ನನ್ನ ಬಳಿ ಇಲ್ಲ"]),
        "Tamil": ("தீபாவளிக்கு முன் பழைய மின்னணுப் பொருட்கள் அல்லது கம்பிகளை அகற்றுகிறீர்களா?", ["ஆம், விற்றுவிடுவேன்", "ஆம், தூக்கி எறிவேன்", "வீட்டிலேயே இருக்கும்", "என்னிடம் இல்லை"]),
    },
    "Do you sell old newspapers and metal before Diwali for extra cash?": {
        "Hindi": ("क्या आप दिवाली से पहले अतिरिक्त पैसों के लिए पुराने अख़बार और धातु बेचते हैं?", ["हाँ, हर साल", "कभी-कभी", "नहीं"]),
        "Kannada": ("ಹೆಚ್ಚುವರಿ ಹಣಕ್ಕಾಗಿ ದೀಪಾವಳಿಗೆ ಮೊದಲು ಹಳೆಯ ದಿನಪತ್ರಿಕೆ ಮತ್ತು ಲೋಹವನ್ನು ಮಾರುತ್ತೀರಾ?", ["ಹೌದು, ಪ್ರತಿ ವರ್ಷ", "ಕೆಲವೊಮ್ಮೆ", "ಇಲ್ಲ"]),
        "Tamil": ("கூடுதல் பணத்துக்காகத் தீபாவளிக்கு முன் பழைய செய்தித்தாள், உலோகத்தை விற்கிறீர்களா?", ["ஆம், ஒவ்வொரு ஆண்டும்", "சில நேரங்களில்", "இல்லை"]),
    },
    "Is carrying waste out before Diwali hard for you?": {
        "Hindi": ("क्या दिवाली से पहले कचरा बाहर ले जाना आपके लिए मुश्किल है?", ["हाँ, मदद चाहिए", "कभी-कभी", "नहीं"]),
        "Kannada": ("ದೀಪಾವಳಿಗೆ ಮೊದಲು ತ್ಯಾಜ್ಯವನ್ನು ಹೊರಗೆ ಸಾಗಿಸುವುದು ನಿಮಗೆ ಕಷ್ಟವೇ?", ["ಹೌದು, ಸಹಾಯ ಬೇಕು", "ಕೆಲವೊಮ್ಮೆ", "ಇಲ್ಲ"]),
        "Tamil": ("தீபாவளிக்கு முன் கழிவை வெளியே கொண்டுசெல்வது உங்களுக்குக் கடினமா?", ["ஆம், உதவி தேவை", "சில நேரங்களில்", "இல்லை"]),
    },
    "Would you post about a Diwali clean-out drive on social media?": {
        "Hindi": ("क्या आप दिवाली सफ़ाई अभियान के बारे में सोशल मीडिया पर पोस्ट करेंगे?", ["हाँ", "शायद", "नहीं"]),
        "Kannada": ("ದೀಪಾವಳಿ ಸ್ವಚ್ಛತಾ ಅಭಿಯಾನದ ಬಗ್ಗೆ ಸಾಮಾಜಿಕ ಮಾಧ್ಯಮದಲ್ಲಿ ಪೋಸ್ಟ್ ಮಾಡುತ್ತೀರಾ?", ["ಹೌದು", "ಬಹುಶಃ", "ಇಲ್ಲ"]),
        "Tamil": ("தீபாவளி சுத்தம் செய்யும் முகாம் பற்றிச் சமூக ஊடகத்தில் பதிவிடுவீர்களா?", ["ஆம்", "இருக்கலாம்", "இல்லை"]),
    },
    "After the rains, do you wash and store old clothes before giving them?": {
        "Hindi": ("बारिश के बाद, क्या आप पुराने कपड़े देने से पहले धोकर रखती हैं?", ["हाँ", "कभी-कभी", "नहीं"]),
        "Kannada": ("ಮಳೆಯ ನಂತರ, ಹಳೆಯ ಬಟ್ಟೆಗಳನ್ನು ಕೊಡುವ ಮೊದಲು ತೊಳೆದು ಇಡುತ್ತೀರಾ?", ["ಹೌದು", "ಕೆಲವೊಮ್ಮೆ", "ಇಲ್ಲ"]),
        "Tamil": ("மழைக்குப் பிறகு, பழைய துணிகளைக் கொடுக்கும் முன் துவைத்து வைக்கிறீர்களா?", ["ஆம்", "சில நேரங்களில்", "இல்லை"]),
    },
    "Do you give old decorations or gift wrapping for recycling after Christmas?": {
        "Hindi": ("क्या क्रिसमस के बाद आप पुरानी सजावट या गिफ़्ट रैपिंग रीसायकल के लिए देते हैं?", ["हाँ", "कभी-कभी", "नहीं"]),
        "Kannada": ("ಕ್ರಿಸ್‌ಮಸ್ ನಂತರ ಹಳೆಯ ಅಲಂಕಾರ ಅಥವಾ ಉಡುಗೊರೆ ಹೊದಿಕೆಗಳನ್ನು ಮರುಬಳಕೆಗೆ ಕೊಡುತ್ತೀರಾ?", ["ಹೌದು", "ಕೆಲವೊಮ್ಮೆ", "ಇಲ್ಲ"]),
        "Tamil": ("கிறிஸ்துமஸுக்குப் பிறகு பழைய அலங்காரங்கள் அல்லது பரிசுத் தாள்களை மறுசுழற்சிக்குக் கொடுக்கிறீர்களா?", ["ஆம்", "சில நேரங்களில்", "இல்லை"]),
    },
}

# Sample under-18 households: one whose parent agreed, one without a parent's consent.
YOUNG = [
    ("HH-Y001", "+91 98499 15001", "Ishita Rao", "Kannada", "Woman", True),
    ("HH-Y002", "+91 98499 15002", "Aarav Kumar", "English", "Man", False),
]

DOCUMENTS = [
    ("Approved chatbot answers", "Answers the WhatsApp chatbot may give, approved by the TSS team. Source for the AI knowledge base.",
     "published", "approved-chatbot-answers.txt", "text/plain",
     "What we collect: old clothes and textiles, plastics, paper and cardboard, metals, glass bottles, e-waste.\n"
     "What we don't collect: footwear, multi-layered wrappers, undergarments.\n"
     "When we collect: within 48 to 72 hours, at a time you choose.\n"
     "Payment: paper, cardboard and metal are paid at a monthly rate.\n"),
    ("Material rates, November 2026", "Draft monthly rates per kg. Not yet approved.", "draft",
     "material-rates-nov-2026.csv", "text/csv",
     "material,rate_per_kg_inr\nPaper and cardboard,8\nMetals,25\nPlastics,0\nOld clothes and textiles,0\n"),
]


def add_wishlist_samples(db):
    fest = {f.name: f for f in db.scalars(select(Festival))}
    questions = {q.text: q for q in db.scalars(select(Question))}
    for text, opts, trait, section, gender, ages, season, festival in CAMPAIGN_QUESTIONS:
        if text in questions or (festival and festival not in fest):
            continue
        q = Question(text=text, options=json.dumps(opts), trait=trait, section=section, gender=gender, age_bands=ages,
                     season=season, festival_id=fest[festival].id if festival else None, active=True, translations="{}")
        db.add(q)
        questions[text] = q
    for text, section in SECTIONS.items():
        q = questions.get(text)
        if q and (not q.section or q.section == "General"):
            q.section = section
    for text, langs in T.items():
        q = questions.get(text)
        if q is None:
            continue
        have = json.loads(q.translations or "{}")
        n = len(json.loads(q.options))
        for lang, (qt, qo) in langs.items():
            if lang not in have and len(qo) == n:
                have[lang] = {"text": qt, "options": qo}
        q.translations = json.dumps(have, ensure_ascii=False)
    now = S.now()
    for code, phone, name, lang, gender, guardian in YOUNG:
        if db.scalar(select(Household).where(Household.code == code)):
            continue
        jp = db.scalar(select(Household).where(Household.code == "HH-0003"))
        db.add(Household(code=code, phone=phone, name=name, language=lang, age_band="Under 18", gender=gender,
                         address=jp.address if jp else "", zone_id=jp.zone_id if jp else None, dwelling="Apartment",
                         consent_service_at=now - timedelta(days=10), consent_questions_at=now - timedelta(days=10),
                         guardian_consent_at=(now - timedelta(days=10)) if guardian else None,
                         created_at=now - timedelta(days=10), last_seen_at=now - timedelta(days=10), chat_state="menu"))
    db.flush()
    if not db.scalar(select(Campaign)) and "Diwali" in fest:
        d = fest["Diwali"]
        camp = Campaign(name="Diwali 2026", season=S.season_of(d.starts_on), festival_id=d.id, starts_on=d.starts_on,
                        ends_on=d.ends_on, max_questions=4, gap_days=1, status="draft", created_by="Asha (TSS Secretariat)",
                        created_at=now)
        db.add(camp)
        db.flush()
        S.plan_campaign(db, camp)
    if not db.scalar(select(Document)):
        folder = BASE_DIR / "documents"
        folder.mkdir(exist_ok=True)
        for title, desc, status, filename, mime, content in DOCUMENTS:
            data = content.encode()
            stored = f"{secrets.token_hex(12)}{filename[filename.rfind('.'):]}"
            (folder / stored).write_bytes(data)
            info = dict(filename=filename, mime=mime, size=len(data), sha256=hashlib.sha256(data).hexdigest(), stored_name=stored)
            doc = Document(title=title, description=desc, status=status, version=1, created_by="Asha (TSS Secretariat)",
                           created_at=now, updated_at=now, published_at=now if status == "published" else None, **info)
            doc.versions.append(DocumentVersion(version=1, uploaded_by="Asha (TSS Secretariat)", uploaded_at=now, **info))
            db.add(doc)
            db.flush()
            db.add(DocumentEvent(document_id=doc.id, at=now, actor="Asha (TSS Secretariat)", action=f"Uploaded {filename} as {status}"))
    db.commit()
