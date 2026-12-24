"""Chatbot wording in English, Hindi, Kannada and Tamil.

Draft translations for the prototype. Native speakers must check them before
any real use. Buttons are matched back to their English meaning, so answers are
stored and reported the same way whatever the household's language.
"""
LANGS = ["English", "Kannada", "Hindi", "Tamil"]
LANG_LABELS = {"English": "English", "Kannada": "ಕನ್ನಡ", "Hindi": "हिन्दी", "Tamil": "தமிழ்"}

M = {
    "lang_ask": {
        "English": "Please choose your language.\nಭಾಷೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ.\nअपनी भाषा चुनें।\nஉங்கள் மொழியைத் தேர்ந்தெடுக்கவும்.",
    },
    "welcome": {
        "English": "Welcome to Saamuhika Shakti. Thank you for choosing Bengaluru's own waste pickers to dispose of your recyclable waste responsibly.",
        "Hindi": "सामूहिक शक्ति में आपका स्वागत है। अपना रीसायकल होने वाला कचरा ज़िम्मेदारी से देने के लिए बेंगलुरु के अपने कचरा बीनने वालों को चुनने के लिए धन्यवाद।",
        "Kannada": "ಸಾಮೂಹಿಕ ಶಕ್ತಿಗೆ ಸ್ವಾಗತ. ನಿಮ್ಮ ಮರುಬಳಕೆ ತ್ಯಾಜ್ಯವನ್ನು ಜವಾಬ್ದಾರಿಯಿಂದ ನೀಡಲು ಬೆಂಗಳೂರಿನ ನಮ್ಮದೇ ತ್ಯಾಜ್ಯ ಆಯುವವರನ್ನು ಆರಿಸಿದ್ದಕ್ಕೆ ಧನ್ಯವಾದಗಳು.",
        "Tamil": "சாமூஹிக சக்திக்கு வரவேற்கிறோம். உங்கள் மறுசுழற்சிக் கழிவுகளைப் பொறுப்புடன் கொடுக்க பெங்களூரின் சொந்தக் கழிவு சேகரிப்பாளர்களைத் தேர்ந்தெடுத்ததற்கு நன்றி.",
    },
    "consent_ask": {
        "English": "To arrange pickups we keep your phone number, name, address and the answers you give. We never share them for advertising. Do you agree?",
        "Hindi": "पिकअप की व्यवस्था के लिए हम आपका फ़ोन नंबर, नाम, पता और आपके जवाब रखते हैं। हम इन्हें विज्ञापन के लिए कभी साझा नहीं करते। क्या आप सहमत हैं?",
        "Kannada": "ಪಿಕಪ್ ಏರ್ಪಡಿಸಲು ನಾವು ನಿಮ್ಮ ಫೋನ್ ಸಂಖ್ಯೆ, ಹೆಸರು, ವಿಳಾಸ ಮತ್ತು ನಿಮ್ಮ ಉತ್ತರಗಳನ್ನು ಇಟ್ಟುಕೊಳ್ಳುತ್ತೇವೆ. ಜಾಹೀರಾತಿಗಾಗಿ ನಾವು ಅವನ್ನು ಎಂದಿಗೂ ಹಂಚಿಕೊಳ್ಳುವುದಿಲ್ಲ. ನೀವು ಒಪ್ಪುತ್ತೀರಾ?",
        "Tamil": "பிக்கப் ஏற்பாடு செய்ய உங்கள் தொலைபேசி எண், பெயர், முகவரி மற்றும் உங்கள் பதில்களை வைத்துக்கொள்கிறோம். விளம்பரத்திற்காக அவற்றை ஒருபோதும் பகிர மாட்டோம். ஒப்புக்கொள்கிறீர்களா?",
    },
    "consent_no": {
        "English": "No problem. Say Hi any time if you change your mind.",
        "Hindi": "कोई बात नहीं। मन बदले तो कभी भी Hi लिखें।",
        "Kannada": "ತೊಂದರೆಯಿಲ್ಲ. ಮನಸ್ಸು ಬದಲಾದರೆ ಯಾವಾಗ ಬೇಕಾದರೂ Hi ಎಂದು ಬರೆಯಿರಿ.",
        "Tamil": "பரவாயில்லை. மனம் மாறினால் எப்போது வேண்டுமானாலும் Hi என்று அனுப்புங்கள்.",
    },
    "tap_choice": {
        "English": "Please tap one of the choices.",
        "Hindi": "कृपया किसी एक विकल्प पर टैप करें।",
        "Kannada": "ದಯವಿಟ್ಟು ಒಂದು ಆಯ್ಕೆಯನ್ನು ಒತ್ತಿ.",
        "Tamil": "தயவுசெய்து ஒரு தேர்வைத் தட்டவும்.",
    },
    "name_ask": {
        "English": "Great. What is your name?",
        "Hindi": "बहुत अच्छा। आपका नाम क्या है?",
        "Kannada": "ಒಳ್ಳೆಯದು. ನಿಮ್ಮ ಹೆಸರೇನು?",
        "Tamil": "நல்லது. உங்கள் பெயர் என்ன?",
    },
    "name_retry": {
        "English": "Please type your name.",
        "Hindi": "कृपया अपना नाम लिखें।",
        "Kannada": "ದಯವಿಟ್ಟು ನಿಮ್ಮ ಹೆಸರನ್ನು ಬರೆಯಿರಿ.",
        "Tamil": "தயவுசெய்து உங்கள் பெயரை எழுதுங்கள்.",
    },
    "age_ask": {
        "English": "Which age group are you in?",
        "Hindi": "आप किस आयु वर्ग में हैं?",
        "Kannada": "ನೀವು ಯಾವ ವಯಸ್ಸಿನ ಗುಂಪಿನಲ್ಲಿದ್ದೀರಿ?",
        "Tamil": "நீங்கள் எந்த வயதுப் பிரிவில் உள்ளீர்கள்?",
    },
    "guardian_ask": {
        "English": "As you are under 18, a parent or guardian must agree before we send you any questions. Does your parent or guardian agree?",
        "Hindi": "आपकी उम्र 18 से कम है, इसलिए हम कोई सवाल भेजें उससे पहले माता-पिता या अभिभावक की सहमति ज़रूरी है। क्या आपके माता-पिता या अभिभावक सहमत हैं?",
        "Kannada": "ನಿಮಗೆ 18 ವರ್ಷಕ್ಕಿಂತ ಕಡಿಮೆ ಇರುವುದರಿಂದ, ನಾವು ಪ್ರಶ್ನೆಗಳನ್ನು ಕಳುಹಿಸುವ ಮೊದಲು ಪೋಷಕರು ಅಥವಾ ರಕ್ಷಕರ ಒಪ್ಪಿಗೆ ಬೇಕು. ನಿಮ್ಮ ಪೋಷಕರು ಅಥವಾ ರಕ್ಷಕರು ಒಪ್ಪುತ್ತಾರೆಯೇ?",
        "Tamil": "உங்களுக்கு 18 வயதுக்குக் குறைவாக இருப்பதால், கேள்விகளை அனுப்பும் முன் பெற்றோர் அல்லது பாதுகாவலரின் ஒப்புதல் தேவை. உங்கள் பெற்றோர் அல்லது பாதுகாவலர் ஒப்புக்கொள்கிறார்களா?",
    },
    "gender_ask": {
        "English": "And your gender?",
        "Hindi": "और आपका लिंग?",
        "Kannada": "ಮತ್ತು ನಿಮ್ಮ ಲಿಂಗ?",
        "Tamil": "உங்கள் பாலினம்?",
    },
    "q_consent_ask": {
        "English": "Now and then, may we send you a few short questions about how you deal with waste? It helps us improve the service. Reply STOP any time to end them.",
        "Hindi": "क्या हम कभी-कभी आपको कचरे के बारे में कुछ छोटे सवाल भेज सकते हैं? इससे हमें सेवा बेहतर करने में मदद मिलती है। बंद करने के लिए कभी भी STOP लिखें।",
        "Kannada": "ನೀವು ತ್ಯಾಜ್ಯವನ್ನು ಹೇಗೆ ನಿರ್ವಹಿಸುತ್ತೀರಿ ಎಂಬ ಬಗ್ಗೆ ಆಗಾಗ ಕೆಲವು ಸಣ್ಣ ಪ್ರಶ್ನೆಗಳನ್ನು ಕಳುಹಿಸಬಹುದೇ? ಇದು ಸೇವೆಯನ್ನು ಉತ್ತಮಗೊಳಿಸಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ. ನಿಲ್ಲಿಸಲು ಯಾವಾಗ ಬೇಕಾದರೂ STOP ಎಂದು ಬರೆಯಿರಿ.",
        "Tamil": "கழிவுகளை நீங்கள் எப்படிக் கையாளுகிறீர்கள் என்பது பற்றி அவ்வப்போது சில சிறிய கேள்விகளை அனுப்பலாமா? இது சேவையை மேம்படுத்த உதவும். நிறுத்த எப்போது வேண்டுமானாலும் STOP என்று அனுப்புங்கள்.",
    },
    "all_set": {
        "English": "Thank you! You're all set.",
        "Hindi": "धन्यवाद! सब तैयार है।",
        "Kannada": "ಧನ್ಯವಾದಗಳು! ಎಲ್ಲವೂ ಸಿದ್ಧವಾಗಿದೆ.",
        "Tamil": "நன்றி! எல்லாம் தயார்.",
    },
    "lang_changed": {
        "English": "Done. We'll write to you in English from now on.",
        "Hindi": "हो गया। अब से हम आपको हिन्दी में लिखेंगे।",
        "Kannada": "ಆಯಿತು. ಇನ್ನು ಮುಂದೆ ನಾವು ನಿಮಗೆ ಕನ್ನಡದಲ್ಲಿ ಬರೆಯುತ್ತೇವೆ.",
        "Tamil": "முடிந்தது. இனி உங்களுக்குத் தமிழில் எழுதுவோம்.",
    },
    "hello_back": {
        "English": "Hello{name}! Welcome back to Saamuhika Shakti.",
        "Hindi": "नमस्ते{name}! सामूहिक शक्ति में फिर से स्वागत है।",
        "Kannada": "ನಮಸ್ಕಾರ{name}! ಸಾಮೂಹಿಕ ಶಕ್ತಿಗೆ ಮತ್ತೆ ಸ್ವಾಗತ.",
        "Tamil": "வணக்கம்{name}! சாமூஹிக சக்திக்கு மீண்டும் வரவேற்கிறோம்.",
    },
    "menu_ask": {
        "English": "What would you like to do?",
        "Hindi": "आप क्या करना चाहेंगे?",
        "Kannada": "ನೀವು ಏನು ಮಾಡಲು ಬಯಸುತ್ತೀರಿ?",
        "Tamil": "நீங்கள் என்ன செய்ய விரும்புகிறீர்கள்?",
    },
    "type0": {
        "English": "Type 0 for the menu.",
        "Hindi": "मेनू के लिए 0 लिखें।",
        "Kannada": "ಮೆನುಗಾಗಿ 0 ಬರೆಯಿರಿ.",
        "Tamil": "மெனுவுக்கு 0 அனுப்புங்கள்.",
    },
    "stop_done": {
        "English": "Done. We won't send you any more questions. Your pickups are not affected.",
        "Hindi": "हो गया। अब हम आपको और सवाल नहीं भेजेंगे। आपके पिकअप पर कोई असर नहीं पड़ेगा।",
        "Kannada": "ಆಯಿತು. ಇನ್ನು ಪ್ರಶ್ನೆಗಳನ್ನು ಕಳುಹಿಸುವುದಿಲ್ಲ. ನಿಮ್ಮ ಪಿಕಪ್‌ಗಳಿಗೆ ತೊಂದರೆಯಿಲ್ಲ.",
        "Tamil": "முடிந்தது. இனி கேள்விகளை அனுப்ப மாட்டோம். உங்கள் பிக்கப்களுக்குப் பாதிப்பு இல்லை.",
    },
    "welcome_back_restart": {
        "English": "Welcome back! Your last request wasn't finished, so let's start again.",
        "Hindi": "फिर से स्वागत है! आपका पिछला अनुरोध पूरा नहीं हुआ था, इसलिए फिर से शुरू करते हैं।",
        "Kannada": "ಮತ್ತೆ ಸ್ವಾಗತ! ನಿಮ್ಮ ಹಿಂದಿನ ವಿನಂತಿ ಪೂರ್ಣಗೊಂಡಿರಲಿಲ್ಲ, ಆದ್ದರಿಂದ ಮತ್ತೆ ಆರಂಭಿಸೋಣ.",
        "Tamil": "மீண்டும் வரவேற்கிறோம்! உங்கள் முந்தைய கோரிக்கை முடியவில்லை, எனவே மீண்டும் தொடங்குவோம்.",
    },
    "no_requests": {
        "English": "You don't have any requests yet.",
        "Hindi": "आपका अभी तक कोई अनुरोध नहीं है।",
        "Kannada": "ನಿಮ್ಮ ಯಾವುದೇ ವಿನಂತಿಗಳು ಇನ್ನೂ ಇಲ್ಲ.",
        "Tamil": "உங்களிடம் இன்னும் எந்தக் கோரிக்கையும் இல்லை.",
    },
    "track_new": {
        "English": "{code} is received. We are finding a partner near you.",
        "Hindi": "{code} मिल गया है। हम आपके पास के पार्टनर को ढूँढ रहे हैं।",
        "Kannada": "{code} ಸ್ವೀಕರಿಸಲಾಗಿದೆ. ನಿಮ್ಮ ಹತ್ತಿರದ ಪಾಲುದಾರರನ್ನು ಹುಡುಕುತ್ತಿದ್ದೇವೆ.",
        "Tamil": "{code} பெறப்பட்டது. உங்கள் அருகிலுள்ள கூட்டாளரைத் தேடுகிறோம்.",
    },
    "track_partner": {
        "English": "{code} is with {partner}. They will assign a collector soon.",
        "Hindi": "{code} {partner} के पास है। वे जल्द ही एक संग्राहक तय करेंगे।",
        "Kannada": "{code} {partner} ಬಳಿ ಇದೆ. ಅವರು ಶೀಘ್ರದಲ್ಲೇ ಸಂಗ್ರಾಹಕರನ್ನು ನೇಮಿಸುತ್ತಾರೆ.",
        "Tamil": "{code} {partner} இடம் உள்ளது. விரைவில் ஒரு சேகரிப்பாளரை நியமிப்பார்கள்.",
    },
    "track_assigned": {
        "English": "{code}: {collector} will come on {when}.",
        "Hindi": "{code}: {collector} {when} को आएँगे।",
        "Kannada": "{code}: {collector} {when} ರಂದು ಬರುತ್ತಾರೆ.",
        "Tamil": "{code}: {collector} {when} அன்று வருவார்.",
    },
    "track_done": {
        "English": "{code} was collected on {when}: {kg} kg. Thank you!",
        "Hindi": "{code} {when} को लिया गया: {kg} किलो। धन्यवाद!",
        "Kannada": "{code} {when} ರಂದು ಸಂಗ್ರಹಿಸಲಾಯಿತು: {kg} ಕೆ.ಜಿ. ಧನ್ಯವಾದಗಳು!",
        "Tamil": "{code} {when} அன்று சேகரிக்கப்பட்டது: {kg} கிலோ. நன்றி!",
    },
    "track_cancelled": {
        "English": "{code} was cancelled.",
        "Hindi": "{code} रद्द कर दिया गया।",
        "Kannada": "{code} ರದ್ದಾಗಿದೆ.",
        "Tamil": "{code} ரத்து செய்யப்பட்டது.",
    },
    "ask_prompt": {
        "English": "Please type your question. Our team will reply here, usually within a day.",
        "Hindi": "कृपया अपना सवाल लिखें। हमारी टीम आमतौर पर एक दिन में यहीं जवाब देगी।",
        "Kannada": "ದಯವಿಟ್ಟು ನಿಮ್ಮ ಪ್ರಶ್ನೆಯನ್ನು ಬರೆಯಿರಿ. ನಮ್ಮ ತಂಡ ಸಾಮಾನ್ಯವಾಗಿ ಒಂದು ದಿನದಲ್ಲಿ ಇಲ್ಲೇ ಉತ್ತರಿಸುತ್ತದೆ.",
        "Tamil": "தயவுசெய்து உங்கள் கேள்வியை எழுதுங்கள். எங்கள் குழு பொதுவாக ஒரு நாளுக்குள் இங்கேயே பதில் அளிக்கும்.",
    },
    "ask_short": {
        "English": "Please type your question in a few words.",
        "Hindi": "कृपया अपना सवाल कुछ शब्दों में लिखें।",
        "Kannada": "ದಯವಿಟ್ಟು ನಿಮ್ಮ ಪ್ರಶ್ನೆಯನ್ನು ಕೆಲವು ಪದಗಳಲ್ಲಿ ಬರೆಯಿರಿ.",
        "Tamil": "தயவுசெய்து உங்கள் கேள்வியைச் சில சொற்களில் எழுதுங்கள்.",
    },
    "ask_thanks": {
        "English": "Thank you! Your question {code} is with our team. They'll reply here, usually within a day.",
        "Hindi": "धन्यवाद! आपका सवाल {code} हमारी टीम के पास है। आमतौर पर एक दिन में यहीं जवाब मिलेगा।",
        "Kannada": "ಧನ್ಯವಾದಗಳು! ನಿಮ್ಮ ಪ್ರಶ್ನೆ {code} ನಮ್ಮ ತಂಡದ ಬಳಿ ಇದೆ. ಸಾಮಾನ್ಯವಾಗಿ ಒಂದು ದಿನದಲ್ಲಿ ಇಲ್ಲೇ ಉತ್ತರ ಸಿಗುತ್ತದೆ.",
        "Tamil": "நன்றி! உங்கள் கேள்வி {code} எங்கள் குழுவிடம் உள்ளது. பொதுவாக ஒரு நாளுக்குள் இங்கேயே பதில் கிடைக்கும்.",
    },
    "passed": {
        "English": "I've passed your question to our team ({code}). They'll reply here, usually within a day.",
        "Hindi": "मैंने आपका सवाल हमारी टीम को भेज दिया है ({code})। आमतौर पर एक दिन में यहीं जवाब मिलेगा।",
        "Kannada": "ನಿಮ್ಮ ಪ್ರಶ್ನೆಯನ್ನು ನಮ್ಮ ತಂಡಕ್ಕೆ ಕಳುಹಿಸಿದ್ದೇನೆ ({code}). ಸಾಮಾನ್ಯವಾಗಿ ಒಂದು ದಿನದಲ್ಲಿ ಇಲ್ಲೇ ಉತ್ತರ ಸಿಗುತ್ತದೆ.",
        "Tamil": "உங்கள் கேள்வியை எங்கள் குழுவுக்கு அனுப்பிவிட்டேன் ({code}). பொதுவாக ஒரு நாளுக்குள் இங்கேயே பதில் கிடைக்கும்.",
    },
    "faq_more": {
        "English": "Not what you asked? Tap Ask a question.",
        "Hindi": "यह आपका सवाल नहीं था? 'सवाल पूछें' पर टैप करें।",
        "Kannada": "ನೀವು ಕೇಳಿದ್ದು ಇದಲ್ಲವೇ? 'ಪ್ರಶ್ನೆ ಕೇಳಿ' ಒತ್ತಿ.",
        "Tamil": "நீங்கள் கேட்டது இதுவல்லவா? 'கேள்வி கேளுங்கள்' என்பதைத் தட்டுங்கள்.",
    },
    "faq_not_collect": {
        "English": "We don't collect footwear, multi-layered wrappers (chips and chocolate packets) or undergarments. Torn, greasy clothes, socks and dusters also can't be reused.",
        "Hindi": "हम जूते-चप्पल, कई परतों वाले रैपर (चिप्स और चॉकलेट के पैकेट) या अंडरगारमेंट नहीं लेते। फटे, तेल लगे कपड़े, मोज़े और झाड़न भी दोबारा इस्तेमाल नहीं हो सकते।",
        "Kannada": "ನಾವು ಪಾದರಕ್ಷೆ, ಬಹುಪದರದ ಹೊದಿಕೆಗಳು (ಚಿಪ್ಸ್, ಚಾಕೊಲೇಟ್ ಪ್ಯಾಕೆಟ್‌ಗಳು) ಅಥವಾ ಒಳಉಡುಪುಗಳನ್ನು ಸಂಗ್ರಹಿಸುವುದಿಲ್ಲ. ಹರಿದ, ಎಣ್ಣೆಯಾದ ಬಟ್ಟೆಗಳು, ಸಾಕ್ಸ್ ಮತ್ತು ಒರೆಸುವ ಬಟ್ಟೆಗಳನ್ನೂ ಮರುಬಳಸಲು ಆಗುವುದಿಲ್ಲ.",
        "Tamil": "காலணிகள், பல அடுக்கு உறைகள் (சிப்ஸ், சாக்லேட் பாக்கெட்டுகள்) அல்லது உள்ளாடைகளை நாங்கள் சேகரிப்பதில்லை. கிழிந்த, எண்ணெய் படிந்த துணிகள், காலுறைகள், துடைக்கும் துணிகளையும் மீண்டும் பயன்படுத்த முடியாது.",
    },
    "faq_recycled": {
        "English": "Waste pickers sort what they collect at a dry waste collection centre. Paper, plastic and metal go to recyclers. Wearable clothes are reused, and the rest is turned into rags and fibre.",
        "Hindi": "कचरा बीनने वाले इकट्ठा किया गया सामान सूखा कचरा केंद्र में छाँटते हैं। कागज़, प्लास्टिक और धातु रीसायकल करने वालों के पास जाते हैं। पहनने लायक कपड़े फिर से इस्तेमाल होते हैं, बाकी से चिथड़े और रेशे बनते हैं।",
        "Kannada": "ತ್ಯಾಜ್ಯ ಆಯುವವರು ಸಂಗ್ರಹಿಸಿದ್ದನ್ನು ಒಣ ತ್ಯಾಜ್ಯ ಸಂಗ್ರಹ ಕೇಂದ್ರದಲ್ಲಿ ವಿಂಗಡಿಸುತ್ತಾರೆ. ಕಾಗದ, ಪ್ಲಾಸ್ಟಿಕ್ ಮತ್ತು ಲೋಹ ಮರುಬಳಕೆದಾರರಿಗೆ ಹೋಗುತ್ತವೆ. ತೊಡಬಹುದಾದ ಬಟ್ಟೆಗಳನ್ನು ಮರುಬಳಸಲಾಗುತ್ತದೆ, ಉಳಿದವು ಚಿಂದಿ ಮತ್ತು ನಾರಾಗುತ್ತವೆ.",
        "Tamil": "கழிவு சேகரிப்பாளர்கள் சேகரித்தவற்றை உலர் கழிவு சேகரிப்பு மையத்தில் பிரிக்கிறார்கள். காகிதம், பிளாஸ்டிக், உலோகம் மறுசுழற்சியாளர்களுக்குச் செல்கின்றன. அணியக்கூடிய துணிகள் மீண்டும் பயன்படுகின்றன, மீதி கந்தல் மற்றும் நாராக மாறுகின்றன.",
    },
    "faq_payment": {
        "English": "We pay for some items, such as paper, cardboard and metal, at a rate fixed each month. Other items are collected free, and your waste supports waste pickers' livelihoods.",
        "Hindi": "हम कुछ चीज़ों के पैसे देते हैं, जैसे कागज़, गत्ता और धातु, हर महीने तय दर पर। बाकी चीज़ें मुफ़्त ली जाती हैं, और आपका कचरा कचरा बीनने वालों की रोज़ी-रोटी में मदद करता है।",
        "Kannada": "ಕಾಗದ, ರಟ್ಟು ಮತ್ತು ಲೋಹದಂತಹ ಕೆಲವು ವಸ್ತುಗಳಿಗೆ ಪ್ರತಿ ತಿಂಗಳು ನಿಗದಿಪಡಿಸಿದ ದರದಲ್ಲಿ ಹಣ ನೀಡುತ್ತೇವೆ. ಉಳಿದವುಗಳನ್ನು ಉಚಿತವಾಗಿ ಸಂಗ್ರಹಿಸುತ್ತೇವೆ, ಮತ್ತು ನಿಮ್ಮ ತ್ಯಾಜ್ಯ ತ್ಯಾಜ್ಯ ಆಯುವವರ ಜೀವನೋಪಾಯಕ್ಕೆ ನೆರವಾಗುತ್ತದೆ.",
        "Tamil": "காகிதம், அட்டை, உலோகம் போன்ற சில பொருட்களுக்கு ஒவ்வொரு மாதமும் நிர்ணயிக்கப்படும் விலையில் பணம் தருகிறோம். மற்றவை இலவசமாகச் சேகரிக்கப்படுகின்றன, உங்கள் கழிவு சேகரிப்பாளர்களின் வாழ்வாதாரத்திற்கு உதவுகிறது.",
    },
    "faq_time": {
        "English": "We aim to collect within 48 to 72 hours of your request, at a time you choose.",
        "Hindi": "हम आपके अनुरोध के 48 से 72 घंटे में, आपके चुने समय पर, कचरा लेने की कोशिश करते हैं।",
        "Kannada": "ನಿಮ್ಮ ವಿನಂತಿಯ 48 ರಿಂದ 72 ಗಂಟೆಗಳೊಳಗೆ, ನೀವು ಆರಿಸಿದ ಸಮಯದಲ್ಲಿ ಸಂಗ್ರಹಿಸುವುದು ನಮ್ಮ ಗುರಿ.",
        "Tamil": "உங்கள் கோரிக்கைக்கு 48 முதல் 72 மணி நேரத்திற்குள், நீங்கள் தேர்ந்தெடுக்கும் நேரத்தில் சேகரிக்க முயல்கிறோம்.",
    },
    "mat_ask": {
        "English": "What would you like picked up? Choose one type first, then you can add more.",
        "Hindi": "आप क्या उठवाना चाहेंगे? पहले एक प्रकार चुनें, फिर और जोड़ सकते हैं।",
        "Kannada": "ನೀವು ಏನನ್ನು ಸಂಗ್ರಹಿಸಬೇಕೆಂದು ಬಯಸುತ್ತೀರಿ? ಮೊದಲು ಒಂದು ಬಗೆ ಆಯ್ಕೆಮಾಡಿ, ನಂತರ ಇನ್ನಷ್ಟು ಸೇರಿಸಬಹುದು.",
        "Tamil": "எதைச் சேகரிக்க வேண்டும்? முதலில் ஒரு வகையைத் தேர்ந்தெடுங்கள், பிறகு மேலும் சேர்க்கலாம்.",
    },
    "mat_retry": {
        "English": "Please choose a type of waste from the list.",
        "Hindi": "कृपया सूची में से कचरे का प्रकार चुनें।",
        "Kannada": "ದಯವಿಟ್ಟು ಪಟ್ಟಿಯಿಂದ ತ್ಯಾಜ್ಯದ ಪ್ರಕಾರವನ್ನು ಆಯ್ಕೆಮಾಡಿ.",
        "Tamil": "தயவுசெய்து பட்டியலிலிருந்து கழிவு வகையைத் தேர்ந்தெடுங்கள்.",
    },
    "mat_button": {
        "English": "Choose waste",
        "Hindi": "कचरा चुनें",
        "Kannada": "ತ್ಯಾಜ್ಯ ಆರಿಸಿ",
        "Tamil": "கழிவைத் தேர்க",
    },
    "mat_more": {
        "English": "Added: {added}. Add another type, or tap Done.",
        "Hindi": "जोड़ा गया: {added}। एक और प्रकार जोड़ें, या 'हो गया' दबाएँ।",
        "Kannada": "ಸೇರಿಸಲಾಗಿದೆ: {added}. ಇನ್ನೊಂದು ಬಗೆ ಸೇರಿಸಿ, ಅಥವಾ 'ಮುಗಿಯಿತು' ಒತ್ತಿ.",
        "Tamil": "சேர்க்கப்பட்டது: {added}. மற்றொரு வகையைச் சேர்க்கவும், அல்லது 'முடிந்தது' என்பதைத் தட்டவும்.",
    },
    "qty_ask_for": {
        "English": "Roughly how much {material} is it?",
        "Hindi": "{material} लगभग कितना है?",
        "Kannada": "{material} ಸುಮಾರು ಎಷ್ಟು ಇದೆ?",
        "Tamil": "{material} தோராயமாக எவ்வளவு?",
    },
    "menu_button": {"English": "Menu", "Hindi": "मेनू", "Kannada": "ಮೆನು", "Tamil": "மெனு"},
    "choose_button": {"English": "Choose", "Hindi": "चुनें", "Kannada": "ಆರಿಸಿ", "Tamil": "தேர்வு செய்"},
    "qty_ask": {
        "English": "Roughly how much is it?",
        "Hindi": "लगभग कितना है?",
        "Kannada": "ಸುಮಾರು ಎಷ್ಟು ಇದೆ?",
        "Tamil": "தோராயமாக எவ்வளவு?",
    },
    "too_little": {
        "English": "Sorry, this is too little to cover the cost of a doorstep pickup. Would you like to join our next collection drive near you instead?",
        "Hindi": "माफ़ कीजिए, यह घर से पिकअप का खर्च निकालने के लिए बहुत कम है। क्या आप इसके बजाय अपने पास के अगले संग्रह अभियान में शामिल होना चाहेंगे?",
        "Kannada": "ಕ್ಷಮಿಸಿ, ಮನೆ ಬಾಗಿಲಿನ ಪಿಕಪ್ ವೆಚ್ಚಕ್ಕೆ ಇದು ತುಂಬಾ ಕಡಿಮೆ. ಬದಲಿಗೆ ನಿಮ್ಮ ಹತ್ತಿರದ ಮುಂದಿನ ಸಂಗ್ರಹ ಅಭಿಯಾನಕ್ಕೆ ಸೇರುತ್ತೀರಾ?",
        "Tamil": "மன்னிக்கவும், வீட்டு வாசலில் பிக்கப் செலவுக்கு இது மிகக் குறைவு. அதற்குப் பதிலாக உங்கள் அருகிலுள்ள அடுத்த சேகரிப்பு முகாமில் சேர விரும்புகிறீர்களா?",
    },
    "drive_yes": {
        "English": "Thank you! We'll message you when a collection drive is planned near you. Please keep your waste ready.",
        "Hindi": "धन्यवाद! आपके पास संग्रह अभियान तय होने पर हम आपको संदेश भेजेंगे। कृपया अपना कचरा तैयार रखें।",
        "Kannada": "ಧನ್ಯವಾದಗಳು! ನಿಮ್ಮ ಹತ್ತಿರ ಸಂಗ್ರಹ ಅಭಿಯಾನ ಯೋಜಿಸಿದಾಗ ಸಂದೇಶ ಕಳುಹಿಸುತ್ತೇವೆ. ದಯವಿಟ್ಟು ತ್ಯಾಜ್ಯವನ್ನು ಸಿದ್ಧವಾಗಿಡಿ.",
        "Tamil": "நன்றி! உங்கள் அருகில் சேகரிப்பு முகாம் திட்டமிடப்படும்போது செய்தி அனுப்புவோம். உங்கள் கழிவுகளைத் தயாராக வைத்திருங்கள்.",
    },
    "drive_no": {
        "English": "Okay. Please consider collecting a little more, or organising a drive with your neighbours, and message us again.",
        "Hindi": "ठीक है। थोड़ा और इकट्ठा करें, या पड़ोसियों के साथ अभियान आयोजित करें, और फिर हमें संदेश भेजें।",
        "Kannada": "ಸರಿ. ಸ್ವಲ್ಪ ಹೆಚ್ಚು ಸಂಗ್ರಹಿಸಿ, ಅಥವಾ ನೆರೆಹೊರೆಯವರೊಂದಿಗೆ ಅಭಿಯಾನ ಆಯೋಜಿಸಿ, ಮತ್ತೆ ನಮಗೆ ಸಂದೇಶ ಕಳುಹಿಸಿ.",
        "Tamil": "சரி. இன்னும் கொஞ்சம் சேர்த்து வையுங்கள், அல்லது அக்கம்பக்கத்தினருடன் ஒரு முகாம் ஏற்பாடு செய்து, மீண்டும் எங்களுக்குச் செய்தி அனுப்புங்கள்.",
    },
    "saved_addr": {
        "English": "Shall we pick up from your saved address?\n{address}",
        "Hindi": "क्या हम आपके सहेजे गए पते से उठाएँ?\n{address}",
        "Kannada": "ನಿಮ್ಮ ಉಳಿಸಿದ ವಿಳಾಸದಿಂದ ಸಂಗ್ರಹಿಸೋಣವೇ?\n{address}",
        "Tamil": "உங்கள் சேமித்த முகவரியிலிருந்து எடுக்கலாமா?\n{address}",
    },
    "location_ask": {
        "English": "Please share your exact house location on the map so our collector can find your home easily.\n\nTap the link below and press Confirm Location:\n{url}\n\nIf the link expires, reply NEW LINK. Type 0 for the menu.",
        "Hindi": "कृपया मानचित्र पर अपने घर का सटीक स्थान चुनें ताकि हमारे संग्राहक आसानी से आपके घर पहुँच सकें।\n\nनीचे दिए गए लिंक को खोलें और Confirm Location दबाएँ:\n{url}\n\nयदि लिंक समाप्त हो जाए, तो NEW LINK लिखें। मेनू के लिए 0 लिखें।",
        "Kannada": "ದಯವಿಟ್ಟು ನಕ್ಷೆಯಲ್ಲಿ ನಿಮ್ಮ ಮನೆಯ ನಿಖರ ಸ್ಥಳವನ್ನು ಹಂಚಿಕೊಳ್ಳಿ, ಇದರಿಂದ ನಮ್ಮ ಸಂಗ್ರಾಹಕರು ಸುಲಭವಾಗಿ ನಿಮ್ಮ ಮನೆಗೆ ಬರಬಹುದು.\n\nಕೆಳಗಿನ ಲಿಂಕ್ ತೆರೆದು Confirm Location ಒತ್ತಿ:\n{url}\n\nಲಿಂಕ್ ಅವಧಿ ಮುಗಿದರೆ NEW LINK ಎಂದು ಬರೆಯಿರಿ. ಮೆನುಗಾಗಿ 0 ಬರೆಯಿರಿ.",
        "Tamil": "எங்கள் சேகரிப்பாளர் உங்கள் வீட்டை எளிதாகக் கண்டறிய வரைபடத்தில் உங்கள் சரியான வீட்டு இருப்பிடத்தைப் பகிரவும்.\n\nகீழே உள்ள இணைப்பைத் திறந்து Confirm Location அழுத்தவும்:\n{url}\n\nஇணைப்பு காலாவதியானால் NEW LINK என அனுப்பவும். மெனுவுக்கு 0 அனுப்பவும்.",
    },
    "location_pending": {
        "English": "We are waiting for your house location on the map. Please open the link sent above and tap Confirm Location.\n\nNeed a fresh link? Reply NEW LINK, or type 0 for the menu.",
        "Hindi": "हम मानचित्र पर आपके घर के स्थान की प्रतीक्षा कर रहे हैं। कृपया ऊपर भेजा गया लिंक खोलें और Confirm Location दबाएँ।\n\nनया लिंक चाहिए? NEW LINK लिखें, या मेनू के लिए 0 लिखें।",
        "Kannada": "ನಕ್ಷೆಯಲ್ಲಿ ನಿಮ್ಮ ಮನೆಯ ಸ್ಥಳಕ್ಕಾಗಿ ಕಾಯುತ್ತಿದ್ದೇವೆ. ದಯವಿಟ್ಟು ಮೇಲೆ ಕಳುಹಿಸಿದ ಲಿಂಕ್ ತೆರೆದು Confirm Location ಒತ್ತಿ.\n\nಹೊಸ ಲಿಂಕ್ ಬೇಕೇ? NEW LINK ಎಂದು ಬರೆಯಿರಿ, ಅಥವಾ ಮೆನುಗಾಗಿ 0 ಬರೆಯಿರಿ.",
        "Tamil": "வரைபடத்தில் உங்கள் வீட்டு இருப்பிடத்திற்காகக் காத்திருக்கிறோம். மேலே அனுப்பிய இணைப்பைத் திறந்து Confirm Location அழுத்தவும்.\n\nபுதிய இணைப்பு வேண்டுமா? NEW LINK என அனுப்பவும், அல்லது மெனுவுக்கு 0 அனுப்பவும்.",
    },
    "location_saved_addr": {
        "English": "We have your saved map location. Would you like to use it or update your pin?",
        "Hindi": "हमारे पास आपका सहेजा गया मानचित्र स्थान है। क्या आप इसका उपयोग करना चाहेंगे या पिन बदलना चाहेंगे?",
        "Kannada": "ನಿಮ್ಮ ಉಳಿಸಿದ ನಕ್ಷೆ ಸ್ಥಳ ನಮ್ಮಲ್ಲಿದೆ. ಅದನ್ನು ಬಳಸಬೇಕೇ ಅಥವಾ ಪಿನ್ ಬದಲಾಯಿಸಬೇಕೇ?",
        "Tamil": "உங்கள் சேமித்த வரைபட இருப்பிடம் எங்களிடம் உள்ளது. அதைப் பயன்படுத்தலாமா அல்லது பின்னை மாற்றலாமா?",
    },
    "location_confirmed": {
        "English": "Thank you! Your house location is saved.",
        "Hindi": "धन्यवाद! आपके घर का स्थान सहेजा गया है।",
        "Kannada": "ಧನ್ಯವಾದಗಳು! ನಿಮ್ಮ ಮನೆಯ ಸ್ಥಳವನ್ನು ಉಳಿಸಲಾಗಿದೆ.",
        "Tamil": "நன்றி! உங்கள் வீட்டு இருப்பிடம் சேமிக்கப்பட்டது.",
    },
    "addr_ask": {
        "English": "Please type the pickup address, with a landmark.",
        "Hindi": "कृपया पिकअप का पता किसी पहचान वाली जगह के साथ लिखें।",
        "Kannada": "ದಯವಿಟ್ಟು ಹೆಗ್ಗುರುತಿನೊಂದಿಗೆ ಪಿಕಪ್ ವಿಳಾಸ ಬರೆಯಿರಿ.",
        "Tamil": "தயவுசெய்து அடையாளத்துடன் பிக்கப் முகவரியை எழுதுங்கள்.",
    },
    "addr_retry": {
        "English": "Please type the full address, with a landmark.",
        "Hindi": "कृपया पूरा पता पहचान वाली जगह के साथ लिखें।",
        "Kannada": "ದಯವಿಟ್ಟು ಹೆಗ್ಗುರುತಿನೊಂದಿಗೆ ಪೂರ್ಣ ವಿಳಾಸ ಬರೆಯಿರಿ.",
        "Tamil": "தயவுசெய்து அடையாளத்துடன் முழு முகவரியை எழுதுங்கள்.",
    },
    "area_ask": {
        "English": "Which area is this in?",
        "Hindi": "यह किस इलाके में है?",
        "Kannada": "ಇದು ಯಾವ ಪ್ರದೇಶದಲ್ಲಿದೆ?",
        "Tamil": "இது எந்தப் பகுதியில் உள்ளது?",
    },
    "area_retry": {
        "English": "Sorry, we're only in these areas for now.",
        "Hindi": "माफ़ कीजिए, अभी हम केवल इन इलाकों में हैं।",
        "Kannada": "ಕ್ಷಮಿಸಿ, ಸದ್ಯಕ್ಕೆ ನಾವು ಈ ಪ್ರದೇಶಗಳಲ್ಲಿ ಮಾತ್ರ ಇದ್ದೇವೆ.",
        "Tamil": "மன்னிக்கவும், தற்போது இந்தப் பகுதிகளில் மட்டுமே இருக்கிறோம்.",
    },
    "slot_ask": {
        "English": "When should we come? Pick a time.",
        "Hindi": "हम कब आएँ? कोई समय चुनें।",
        "Kannada": "ನಾವು ಯಾವಾಗ ಬರಬೇಕು? ಒಂದು ಸಮಯ ಆರಿಸಿ.",
        "Tamil": "எப்போது வர வேண்டும்? ஒரு நேரத்தைத் தேர்ந்தெடுக்கவும்.",
    },
    "date_ask": {
        "English": "Which day should we come? Tap the button and pick a date from the calendar.",
        "Hindi": "हम किस दिन आएँ? बटन दबाकर कैलेंडर से तारीख चुनें।",
        "Kannada": "ನಾವು ಯಾವ ದಿನ ಬರಬೇಕು? ಬಟನ್ ಒತ್ತಿ ಕ್ಯಾಲೆಂಡರ್‌ನಿಂದ ದಿನಾಂಕ ಆರಿಸಿ.",
        "Tamil": "எந்த நாள் வர வேண்டும்? பொத்தானைத் தட்டி நாட்காட்டியில் தேதியைத் தேர்ந்தெடுக்கவும்.",
    },
    "date_button": {
        "English": "Pick a date",
        "Hindi": "तारीख चुनें",
        "Kannada": "ದಿನಾಂಕ ಆರಿಸಿ",
        "Tamil": "தேதியைத் தேர்க",
    },
    "date_retry": {
        "English": "Sorry, we can only pick up from {first} to {last}. Please pick a date in that range.",
        "Hindi": "माफ़ कीजिए, हम {first} से {last} के बीच ही आ सकते हैं। कृपया इस दायरे में तारीख चुनें।",
        "Kannada": "ಕ್ಷಮಿಸಿ, ನಾವು {first} ರಿಂದ {last} ರವರೆಗೆ ಮಾತ್ರ ಬರಬಹುದು. ಆ ವ್ಯಾಪ್ತಿಯಲ್ಲಿ ದಿನಾಂಕ ಆರಿಸಿ.",
        "Tamil": "மன்னிக்கவும், {first} முதல் {last} வரை மட்டுமே வர முடியும். அந்த வரம்பில் தேதியைத் தேர்ந்தெடுக்கவும்.",
    },
    "time_ask": {
        "English": "Pickup on {day}. What time suits you? Pick a time.",
        "Hindi": "{day} को पिकअप। कौन सा समय ठीक रहेगा? कोई समय चुनें।",
        "Kannada": "{day} ರಂದು ಪಿಕಪ್. ಯಾವ ಸಮಯ ಸರಿ? ಒಂದು ಸಮಯ ಆರಿಸಿ.",
        "Tamil": "{day} அன்று பிக்அப். எந்த நேரம் வசதி? ஒரு நேரத்தைத் தேர்ந்தெடுக்கவும்.",
    },
    "photo_ask": {
        "English": "Please upload a clear photo of your waste material. This helps our collection team understand what equipment and vehicle to bring.\n\nTap the attachment (\U0001F4CE) or camera icon in WhatsApp to select or capture a photo.",
        "Hindi": "कृपया अपने कचरे की एक साफ़ फ़ोटो अपलोड करें। इससे हमारी संग्रह टीम को यह समझने में मदद मिलती है कि कौन-सा उपकरण और वाहन लाना है।\n\nफ़ोटो चुनने या खींचने के लिए WhatsApp में अटैचमेंट (\U0001F4CE) या कैमरा आइकन दबाएँ।",
        "Kannada": "ದಯವಿಟ್ಟು ನಿಮ್ಮ ತ್ಯಾಜ್ಯದ ಸ್ಪಷ್ಟ ಫೋಟೋವನ್ನು ಅಪ್‌ಲೋಡ್ ಮಾಡಿ. ಯಾವ ಉಪಕರಣ ಮತ್ತು ವಾಹನ ತರಬೇಕೆಂದು ತಿಳಿಯಲು ಇದು ನಮ್ಮ ಸಂಗ್ರಹ ತಂಡಕ್ಕೆ ಸಹಾಯ ಮಾಡುತ್ತದೆ.\n\nಫೋಟೋ ಆಯ್ಕೆಮಾಡಲು ಅಥವಾ ತೆಗೆಯಲು WhatsApp ನಲ್ಲಿ ಅಟ್ಯಾಚ್‌ಮೆಂಟ್ (\U0001F4CE) ಅಥವಾ ಕ್ಯಾಮೆರಾ ಐಕಾನ್ ಒತ್ತಿ.",
        "Tamil": "தயவுசெய்து உங்கள் கழிவுப் பொருளின் தெளிவான புகைப்படத்தைப் பதிவேற்றவும். எந்தக் கருவி மற்றும் வாகனத்தைக் கொண்டுவர வேண்டும் என்பதை அறிய இது எங்கள் சேகரிப்புக் குழுவுக்கு உதவுகிறது.\n\nபுகைப்படத்தைத் தேர்ந்தெடுக்க அல்லது எடுக்க WhatsApp-இல் இணைப்பு (\U0001F4CE) அல்லது கேமரா ஐகானைத் தட்டவும்.",
    },
    "photo_retry": {
        "English": "Please send a valid photo (JPG, PNG, or WebP, up to 10 MB) using WhatsApp's attachment (\U0001F4CE) or camera button. Type 0 for the menu.",
        "Hindi": "कृपया WhatsApp के अटैचमेंट (\U0001F4CE) या कैमरा बटन का उपयोग करके एक मान्य फ़ोटो (JPG, PNG या WebP, अधिकतम 10 MB) भेजें। मेनू के लिए 0 लिखें।",
        "Kannada": "ದಯವಿಟ್ಟು WhatsApp ನ ಅಟ್ಯಾಚ್‌ಮೆಂಟ್ (\U0001F4CE) ಅಥವಾ ಕ್ಯಾಮೆರಾ ಬಟನ್ ಬಳಸಿ ಮಾನ್ಯವಾದ ಫೋಟೋ (JPG, PNG ಅಥವಾ WebP, ಗರಿಷ್ಠ 10 MB) ಕಳುಹಿಸಿ. ಮೆನುಗಾಗಿ 0 ಬರೆಯಿರಿ.",
        "Tamil": "தயவுசெய்து WhatsApp-இன் இணைப்பு (\U0001F4CE) அல்லது கேமரா பொத்தானைப் பயன்படுத்தி சரியான புகைப்படத்தை (JPG, PNG அல்லது WebP, அதிகபட்சம் 10 MB) அனுப்பவும். மெனுவுக்கு 0 என்று எழுதுங்கள்.",
    },
    "photo_failed_retry": {
        "English": "We couldn't receive your photo successfully. Please try uploading it again using WhatsApp's attachment or camera button.",
        "Hindi": "हम आपकी फ़ोटो सफलतापूर्वक प्राप्त नहीं कर सके। कृपया WhatsApp के अटैचमेंट या कैमरा बटन का उपयोग करके इसे फिर से अपलोड करने का प्रयास करें।",
        "Kannada": "ನಿಮ್ಮ ಫೋಟೋವನ್ನು ಯಶಸ್ವಿಯಾಗಿ ಸ್ವೀಕರಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು WhatsApp ನ ಅಟ್ಯಾಚ್‌ಮೆಂಟ್ ಅಥವಾ ಕ್ಯಾಮೆರಾ ಬಟನ್ ಬಳಸಿ ಮತ್ತೆ ಅಪ್‌ಲೋಡ್ ಮಾಡಲು ಪ್ರಯತ್ನಿಸಿ.",
        "Tamil": "உங்கள் புகைப்படத்தை வெற்றிகரமாகப் பெற முடியவில்லை. WhatsApp-இன் இணைப்பு அல்லது கேமரா பொத்தானைப் பயன்படுத்தி மீண்டும் பதிவேற்ற முயற்சிக்கவும்.",
    },
    "photo_added": {
        "English": "Photo added to your pickup request. Please continue with the step above.",
        "Hindi": "फ़ोटो आपके पिकअप अनुरोध में जोड़ दी गई है। कृपया ऊपर दिए गए चरण को जारी रखें।",
        "Kannada": "ನಿಮ್ಮ ಪಿಕಪ್ ವಿನಂತಿಗೆ ಫೋಟೋ ಸೇರಿಸಲಾಗಿದೆ. ದಯವಿಟ್ಟು ಮೇಲಿನ ಹಂತವನ್ನು ಮುಂದುವರಿಸಿ.",
        "Tamil": "உங்கள் பிக்கப் கோரிக்கையில் புகைப்படம் சேர்க்கப்பட்டது. மேலே உள்ள படியைத் தொடரவும்.",
    },
    "check": {
        "English": "Please check your request:\n{lines}",
        "Hindi": "कृपया अपना अनुरोध जाँच लें:\n{lines}",
        "Kannada": "ದಯವಿಟ್ಟು ನಿಮ್ಮ ವಿನಂತಿಯನ್ನು ಪರಿಶೀಲಿಸಿ:\n{lines}",
        "Tamil": "தயவுசெய்து உங்கள் கோரிக்கையைச் சரிபாருங்கள்:\n{lines}",
    },
    "about_kg": {"English": "about {kg} kg", "Hindi": "लगभग {kg} किलो", "Kannada": "ಸುಮಾರು {kg} ಕೆ.ಜಿ", "Tamil": "சுமார் {kg} கிலோ"},
    "photo_attached": {"English": "Photo attached", "Hindi": "फ़ोटो लगी है", "Kannada": "ಫೋಟೋ ಲಗತ್ತಿಸಲಾಗಿದೆ", "Tamil": "புகைப்படம் இணைக்கப்பட்டது"},
    "cancelled_nothing": {
        "English": "Cancelled. Nothing was booked.",
        "Hindi": "रद्द किया गया। कुछ बुक नहीं हुआ।",
        "Kannada": "ರದ್ದಾಯಿತು. ಏನನ್ನೂ ಬುಕ್ ಮಾಡಿಲ್ಲ.",
        "Tamil": "ரத்து செய்யப்பட்டது. எதுவும் பதிவு செய்யப்படவில்லை.",
    },
    "req_thanks": {
        "English": "Thank you! Your request {code} is received. We'll send you the collector's name, photo and time soon.",
        "Hindi": "धन्यवाद! आपका अनुरोध {code} मिल गया है। हम जल्द ही संग्राहक का नाम, फ़ोटो और समय भेजेंगे।",
        "Kannada": "ಧನ್ಯವಾದಗಳು! ನಿಮ್ಮ ವಿನಂತಿ {code} ಸ್ವೀಕರಿಸಲಾಗಿದೆ. ಶೀಘ್ರದಲ್ಲೇ ಸಂಗ್ರಾಹಕರ ಹೆಸರು, ಫೋಟೋ ಮತ್ತು ಸಮಯ ಕಳುಹಿಸುತ್ತೇವೆ.",
        "Tamil": "நன்றி! உங்கள் கோரிக்கை {code} பெறப்பட்டது. விரைவில் சேகரிப்பாளரின் பெயர், புகைப்படம், நேரத்தை அனுப்புவோம்.",
    },
    "rate_retry": {
        "English": "Please tap a number from 1 to 5.",
        "Hindi": "कृपया 1 से 5 तक कोई नंबर चुनें।",
        "Kannada": "ದಯವಿಟ್ಟು 1 ರಿಂದ 5 ರವರೆಗಿನ ಸಂಖ್ಯೆಯನ್ನು ಒತ್ತಿ.",
        "Tamil": "தயவுசெய்து 1 முதல் 5 வரை ஒரு எண்ணைத் தட்டுங்கள்.",
    },
    "behaviour_ask": {
        "English": "And how was {collector}'s behaviour?",
        "Hindi": "और {collector} का व्यवहार कैसा था?",
        "Kannada": "ಮತ್ತು {collector} ಅವರ ವರ್ತನೆ ಹೇಗಿತ್ತು?",
        "Tamil": "{collector} அவர்களின் நடத்தை எப்படி இருந்தது?",
    },
    "rate_thanks": {
        "English": "Thank you for your feedback! It helps waste pickers earn trust and more work.",
        "Hindi": "आपकी राय के लिए धन्यवाद! इससे कचरा बीनने वालों को भरोसा और ज़्यादा काम मिलता है।",
        "Kannada": "ನಿಮ್ಮ ಅಭಿಪ್ರಾಯಕ್ಕೆ ಧನ್ಯವಾದಗಳು! ಇದು ತ್ಯಾಜ್ಯ ಆಯುವವರಿಗೆ ನಂಬಿಕೆ ಮತ್ತು ಹೆಚ್ಚು ಕೆಲಸ ಗಳಿಸಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ.",
        "Tamil": "உங்கள் கருத்துக்கு நன்றி! இது கழிவு சேகரிப்பாளர்களுக்கு நம்பிக்கையும் அதிக வேலையும் பெற உதவுகிறது.",
    },
    "q_intro": {
        "English": "Hello{name}! We have {n} quick question(s) to help us serve you better. You can skip any of them.",
        "Hindi": "नमस्ते{name}! आपको बेहतर सेवा देने के लिए हमारे पास {n} छोटे सवाल हैं। आप कोई भी सवाल छोड़ सकते हैं।",
        "Kannada": "ನಮಸ್ಕಾರ{name}! ನಿಮಗೆ ಉತ್ತಮ ಸೇವೆ ನೀಡಲು ನಮ್ಮ ಬಳಿ {n} ಸಣ್ಣ ಪ್ರಶ್ನೆ(ಗಳು) ಇವೆ. ಯಾವುದನ್ನಾದರೂ ಬಿಟ್ಟುಬಿಡಬಹುದು.",
        "Tamil": "வணக்கம்{name}! உங்களுக்குச் சிறப்பாகச் சேவை செய்ய {n} சிறிய கேள்வி(கள்) உள்ளன. எதையும் தவிர்க்கலாம்.",
    },
    "q_thanks": {
        "English": "Thank you for your answers!",
        "Hindi": "आपके जवाबों के लिए धन्यवाद!",
        "Kannada": "ನಿಮ್ಮ ಉತ್ತರಗಳಿಗೆ ಧನ್ಯವಾದಗಳು!",
        "Tamil": "உங்கள் பதில்களுக்கு நன்றி!",
    },
    "ack_wa": {
        "English": "{collector} ({ccode}) from {partner} will come to collect your waste on {when}.\nYour OTP is {otp}. Please give it to {first} when they arrive.\nLook for the ID card and safety kit.",
        "Hindi": "{partner} से {collector} ({ccode}) {when} को आपका कचरा लेने आएँगे।\nआपका OTP {otp} है। पहुँचने पर यह {first} को बताएँ।\nपहचान पत्र और सुरक्षा किट देखें।",
        "Kannada": "{partner} ನಿಂದ {collector} ({ccode}) {when} ರಂದು ನಿಮ್ಮ ತ್ಯಾಜ್ಯ ಸಂಗ್ರಹಿಸಲು ಬರುತ್ತಾರೆ.\nನಿಮ್ಮ OTP {otp}. ಅವರು ಬಂದಾಗ {first} ಅವರಿಗೆ ತಿಳಿಸಿ.\nಗುರುತಿನ ಚೀಟಿ ಮತ್ತು ಸುರಕ್ಷತಾ ಕಿಟ್ ಗಮನಿಸಿ.",
        "Tamil": "{partner} இலிருந்து {collector} ({ccode}) {when} அன்று உங்கள் கழிவை சேகரிக்க வருவார்.\nஉங்கள் OTP {otp}. அவர் வந்ததும் {first} இடம் சொல்லுங்கள்.\nஅடையாள அட்டை மற்றும் பாதுகாப்புக் கருவியைப் பாருங்கள்.",
    },
    "collector_photo_caption": {
        "English": "Your collector: {collector} ({ccode}), {partner}. Scheduled for {when}.",
        "Hindi": "आपके संग्रहकर्ता: {collector} ({ccode}), {partner}। समय: {when}।",
        "Kannada": "ನಿಮ್ಮ ಸಂಗ್ರಹಕಾರರು: {collector} ({ccode}), {partner}. ಸಮಯ: {when}.",
        "Tamil": "உங்கள் சேகரிப்பாளர்: {collector} ({ccode}), {partner}. நேரம்: {when}.",
    },
    "newotp_wa": {
        "English": "Your new OTP for pickup {code} is {otp}. Please give it to {first} when they arrive.",
        "Hindi": "पिकअप {code} के लिए आपका नया OTP {otp} है। पहुँचने पर यह {first} को बताएँ।",
        "Kannada": "ಪಿಕಪ್ {code} ಗಾಗಿ ನಿಮ್ಮ ಹೊಸ OTP {otp}. ಅವರು ಬಂದಾಗ {first} ಅವರಿಗೆ ತಿಳಿಸಿ.",
        "Tamil": "பிக்கப் {code} க்கான உங்கள் புதிய OTP {otp}. அவர் வந்ததும் {first} இடம் சொல்லுங்கள்.",
    },
    "onway_wa": {
        "English": "{collector} is on the way to you now for pickup {code}. Expected in about {eta} minutes. Please keep your OTP ready.",
        "Hindi": "{collector} पिकअप {code} के लिए अभी आपके पास आ रहे हैं। लगभग {eta} मिनट में पहुँचेंगे। कृपया अपना OTP तैयार रखें।",
        "Kannada": "{collector} ಪಿಕಪ್ {code} ಗಾಗಿ ಈಗ ನಿಮ್ಮ ಬಳಿ ಬರುತ್ತಿದ್ದಾರೆ. ಸುಮಾರು {eta} ನಿಮಿಷಗಳಲ್ಲಿ ತಲುಪುತ್ತಾರೆ. ನಿಮ್ಮ OTP ಸಿದ್ಧವಾಗಿಡಿ.",
        "Tamil": "{collector} பிக்கப் {code} க்காக இப்போது உங்களிடம் வந்து கொண்டிருக்கிறார். சுமார் {eta} நிமிடங்களில் வருவார். உங்கள் OTP ஐ தயாராக வைத்திருங்கள்.",
    },
    "onway_wa_noeta": {
        "English": "{collector} is on the way to you now for pickup {code}. Please keep your OTP ready.",
        "Hindi": "{collector} पिकअप {code} के लिए अभी आपके पास आ रहे हैं। कृपया अपना OTP तैयार रखें।",
        "Kannada": "{collector} ಪಿಕಪ್ {code} ಗಾಗಿ ಈಗ ನಿಮ್ಮ ಬಳಿ ಬರುತ್ತಿದ್ದಾರೆ. ನಿಮ್ಮ OTP ಸಿದ್ಧವಾಗಿಡಿ.",
        "Tamil": "{collector} பிக்கப் {code} க்காக இப்போது உங்களிடம் வந்து கொண்டிருக்கிறார். உங்கள் OTP ஐ தயாராக வைத்திருங்கள்.",
    },
    "otp_later": {
        "English": "Your OTP is sent once a collector accepts your pickup. You don't have one waiting right now.",
        "Hindi": "जब संग्राहक आपका पिकअप स्वीकार करेंगे तब आपका OTP भेजा जाएगा। अभी कोई OTP बाकी नहीं है।",
        "Kannada": "ಸಂಗ್ರಾಹಕರು ನಿಮ್ಮ ಪಿಕಪ್ ಒಪ್ಪಿಕೊಂಡ ನಂತರ ನಿಮ್ಮ OTP ಕಳುಹಿಸಲಾಗುತ್ತದೆ. ಈಗ ಯಾವುದೇ OTP ಬಾಕಿ ಇಲ್ಲ.",
        "Tamil": "சேகரிப்பாளர் உங்கள் பிக்கப்பை ஏற்றவுடன் உங்கள் OTP அனுப்பப்படும். இப்போது எந்த OTP யும் நிலுவையில் இல்லை.",
    },
    "track_waiting": {
        "English": "{code}: {partner} has given your pickup to {collector}. You'll get the visit time and your OTP here once they accept it.",
        "Hindi": "{code}: {partner} ने आपका पिकअप {collector} को दिया है। उनके स्वीकार करते ही आपको समय और OTP यहाँ मिलेगा।",
        "Kannada": "{code}: {partner} ನಿಮ್ಮ ಪಿಕಪ್ ಅನ್ನು {collector} ಅವರಿಗೆ ನೀಡಿದೆ. ಅವರು ಒಪ್ಪಿಕೊಂಡ ನಂತರ ಸಮಯ ಮತ್ತು OTP ಇಲ್ಲಿ ಬರುತ್ತದೆ.",
        "Tamil": "{code}: {partner} உங்கள் பிக்கப்பை {collector} இடம் கொடுத்துள்ளது. அவர் ஏற்றவுடன் நேரமும் OTP யும் இங்கே வரும்.",
    },
    "track_onway": {
        "English": "{code}: {collector} is on the way to you now. Please keep your OTP ready. Type OTP if you need it again.",
        "Hindi": "{code}: {collector} अभी आपके पास आ रहे हैं। अपना OTP तैयार रखें। दोबारा चाहिए तो OTP लिखें।",
        "Kannada": "{code}: {collector} ಈಗ ನಿಮ್ಮ ಬಳಿ ಬರುತ್ತಿದ್ದಾರೆ. ನಿಮ್ಮ OTP ಸಿದ್ಧವಾಗಿಡಿ. ಮತ್ತೆ ಬೇಕಾದರೆ OTP ಎಂದು ಟೈಪ್ ಮಾಡಿ.",
        "Tamil": "{code}: {collector} இப்போது உங்களிடம் வந்து கொண்டிருக்கிறார். உங்கள் OTP ஐ தயாராக வைத்திருங்கள். மீண்டும் வேண்டுமெனில் OTP என தட்டச்சு செய்யுங்கள்.",
    },
    "assigned_wa": {
        "English": "Your pickup {code} is confirmed for {when}.\nYour collector: {collector} ({ccode}), {partner}.\nLook for the ID card and safety kit.",
        "Hindi": "आपका पिकअप {code} {when} के लिए पक्का है।\nआपके संग्राहक: {collector} ({ccode}), {partner}।\nपहचान पत्र और सुरक्षा किट देखें।",
        "Kannada": "ನಿಮ್ಮ ಪಿಕಪ್ {code} {when} ಕ್ಕೆ ಖಚಿತವಾಗಿದೆ.\nನಿಮ್ಮ ಸಂಗ್ರಾಹಕರು: {collector} ({ccode}), {partner}.\nಗುರುತಿನ ಚೀಟಿ ಮತ್ತು ಸುರಕ್ಷತಾ ಕಿಟ್ ಗಮನಿಸಿ.",
        "Tamil": "உங்கள் பிக்கப் {code} {when} அன்று உறுதி செய்யப்பட்டது.\nஉங்கள் சேகரிப்பாளர்: {collector} ({ccode}), {partner}.\nஅடையாள அட்டை மற்றும் பாதுகாப்புக் கருவியைப் பாருங்கள்.",
    },
    "collected_wa": {
        "English": "Thank you! {kg} kg collected for {code}.\nHow punctual was {collector}?",
        "Hindi": "धन्यवाद! {code} के लिए {kg} किलो लिया गया।\n{collector} कितने समय के पाबंद थे?",
        "Kannada": "ಧನ್ಯವಾದಗಳು! {code} ಗಾಗಿ {kg} ಕೆ.ಜಿ ಸಂಗ್ರಹಿಸಲಾಗಿದೆ.\n{collector} ಸಮಯಕ್ಕೆ ಎಷ್ಟು ಸರಿಯಾಗಿ ಬಂದರು?",
        "Tamil": "நன்றி! {code} க்கு {kg} கிலோ சேகரிக்கப்பட்டது.\n{collector} நேரத்திற்கு எவ்வளவு சரியாக வந்தார்?",
    },
    "missed_wa": {
        "English": "Sorry, the pickup for {code} on {when} couldn't happen ({reason}). We'll send you a new time soon.",
        "Hindi": "माफ़ कीजिए, {code} का {when} का पिकअप नहीं हो सका ({reason})। हम जल्द ही नया समय भेजेंगे।",
        "Kannada": "ಕ್ಷಮಿಸಿ, {when} ರ {code} ಪಿಕಪ್ ಆಗಲಿಲ್ಲ ({reason}). ಶೀಘ್ರದಲ್ಲೇ ಹೊಸ ಸಮಯ ಕಳುಹಿಸುತ್ತೇವೆ.",
        "Tamil": "மன்னிக்கவும், {when} அன்று {code} பிக்கப் நடக்கவில்லை ({reason}). விரைவில் புதிய நேரத்தை அனுப்புவோம்.",
    },
    "cancel_wa": {
        "English": "Your request {code} was cancelled: {reason}.",
        "Hindi": "आपका अनुरोध {code} रद्द कर दिया गया: {reason}।",
        "Kannada": "ನಿಮ್ಮ ವಿನಂತಿ {code} ರದ್ದಾಗಿದೆ: {reason}.",
        "Tamil": "உங்கள் கோரிக்கை {code} ரத்து செய்யப்பட்டது: {reason}.",
    },
    "query_reply": {
        "English": "Reply to your question ({code}):\n{text}",
        "Hindi": "आपके सवाल ({code}) का जवाब:\n{text}",
        "Kannada": "ನಿಮ್ಮ ಪ್ರಶ್ನೆಗೆ ({code}) ಉತ್ತರ:\n{text}",
        "Tamil": "உங்கள் கேள்விக்கான ({code}) பதில்:\n{text}",
    },
}

# Buttons: the English list is what the code works with; the others are shown to the household.
OPTIONS = {
    "consent": {
        "English": ["I agree", "No thanks"],
        "Hindi": ["मैं सहमत हूँ", "नहीं, धन्यवाद"],
        "Kannada": ["ನಾನು ಒಪ್ಪುತ್ತೇನೆ", "ಬೇಡ, ಧನ್ಯವಾದ"],
        "Tamil": ["ஒப்புக்கொள்கிறேன்", "வேண்டாம், நன்றி"],
    },
    "yesno": {
        "English": ["Yes", "No"],
        "Hindi": ["हाँ", "नहीं"],
        "Kannada": ["ಹೌದು", "ಇಲ್ಲ"],
        "Tamil": ["ஆம்", "இல்லை"],
    },
    "ages": {
        "English": ["Under 18", "18–24", "25–30", "31–35", "36–40", "41–45", "46–50", "51–60", "Above 60", "Prefer not to say"],
        "Hindi": ["18 से कम", "18–24", "25–30", "31–35", "36–40", "41–45", "46–50", "51–60", "60 से ऊपर", "नहीं बताना चाहते"],
        "Kannada": ["18 ಕ್ಕಿಂತ ಕಡಿಮೆ", "18–24", "25–30", "31–35", "36–40", "41–45", "46–50", "51–60", "60 ಕ್ಕಿಂತ ಹೆಚ್ಚು", "ಹೇಳಲು ಇಷ್ಟವಿಲ್ಲ"],
        "Tamil": ["18 க்குக் கீழ்", "18–24", "25–30", "31–35", "36–40", "41–45", "46–50", "51–60", "60 க்கு மேல்", "சொல்ல விரும்பவில்லை"],
    },
    "genders": {
        "English": ["Male", "Female", "Other", "Prefer not to say"],
        "Hindi": ["पुरुष", "महिला", "अन्य", "नहीं बताना चाहते"],
        "Kannada": ["ಪುರುಷ", "ಮಹಿಳೆ", "ಇತರೆ", "ಹೇಳಲು ಇಷ್ಟವಿಲ್ಲ"],
        "Tamil": ["ஆண்", "பெண்", "மற்றவை", "சொல்ல விரும்பவில்லை"],
    },
    "menu": {
        "English": ["Request a pickup", "Track my request", "Ask a question", "What we don't collect",
                    "How waste is recycled", "Payment and rates", "Change language"],
        "Hindi": ["पिकअप बुक करें", "मेरा अनुरोध देखें", "सवाल पूछें", "हम क्या नहीं लेते",
                  "कचरा रीसायकल प्रक्रिया", "भुगतान और दरें", "भाषा बदलें"],
        "Kannada": ["ಪಿಕಪ್ ವಿನಂತಿಸಿ", "ನನ್ನ ವಿನಂತಿ ನೋಡಿ", "ಪ್ರಶ್ನೆ ಕೇಳಿ", "ಸಂಗ್ರಹಿಸದ ತ್ಯಾಜ್ಯಗಳು",
                    "ಮರುಬಳಕೆ ಹೇಗೆ ಆಗುತ್ತದೆ", "ಪಾವತಿ ಮತ್ತು ದರಗಳು", "ಭಾಷೆ ಬದಲಿಸಿ"],
        "Tamil": ["பிக்கப் கோருங்கள்", "என் கோரிக்கையைப் பார்க்க", "கேள்வி கேளுங்கள்", "நாங்கள் சேகரிக்காதவை",
                  "கழிவு மறுசுழற்சி முறை", "கட்டணம் மற்றும் விலைகள்", "மொழியை மாற்று"],
    },
    "faq_more": {
        "English": ["Ask a question", "Menu"],
        "Hindi": ["सवाल पूछें", "मेनू"],
        "Kannada": ["ಪ್ರಶ್ನೆ ಕೇಳಿ", "ಮೆನು"],
        "Tamil": ["கேள்வி கேளுங்கள்", "மெனு"],
    },
    "qty": {
        "English": ["Under 5 kg", "5–10 kg", "10–25 kg", "More than 25 kg"],
        "Hindi": ["5 किलो से कम", "5–10 किलो", "10–25 किलो", "25 किलो से ज़्यादा"],
        "Kannada": ["5 ಕೆ.ಜಿ ಗಿಂತ ಕಡಿಮೆ", "5–10 ಕೆ.ಜಿ", "10–25 ಕೆ.ಜಿ", "25 ಕೆ.ಜಿ ಗಿಂತ ಹೆಚ್ಚು"],
        "Tamil": ["5 கிலோவுக்குக் கீழ்", "5–10 கிலோ", "10–25 கிலோ", "25 கிலோவுக்கு மேல்"],
    },
    "saved_addr": {
        "English": ["Yes", "Use a new address"],
        "Hindi": ["हाँ", "नया पता दें"],
        "Kannada": ["ಹೌದು", "ಹೊಸ ವಿಳಾಸ ನೀಡಿ"],
        "Tamil": ["ஆம்", "புதிய முகவரி"],
    },
    "saved_location": {
        "English": ["Use saved pin", "Update location"],
        "Hindi": ["सहेजा पिन चुनें", "स्थान बदलें"],
        "Kannada": ["ಉಳಿಸಿದ ಪಿನ್ ಬಳಸಿ", "ಸ್ಥಳ ಬದಲಿಸಿ"],
        "Tamil": ["சேமித்த பின்", "இருப்பிடம் மாற்று"],
    },
    "mat_done": {"English": ["Done"], "Hindi": ["हो गया"], "Kannada": ["ಮುಗಿಯಿತು"], "Tamil": ["முடிந்தது"]},
    "skip": {"English": ["Skip"], "Hindi": ["छोड़ें"], "Kannada": ["ಬಿಟ್ಟುಬಿಡಿ"], "Tamil": ["தவிர்"]},
    "rating": {  # the 1 to 5 answers for the punctuality and behaviour questions, shown as words only
        "English": ["Poor", "Fair", "Good", "Very good", "Excellent"],
        "Hindi": ["खराब", "ठीक-ठाक", "अच्छा", "बहुत अच्छा", "उत्कृष्ट"],
        "Kannada": ["ಕಳಪೆ", "ಸಾಧಾರಣ", "ಒಳ್ಳೆಯದು", "ತುಂಬಾ ಒಳ್ಳೆಯದು", "ಅತ್ಯುತ್ತಮ"],
        "Tamil": ["மோசம்", "சுமார்", "நன்று", "மிக நன்று", "மிகச் சிறப்பு"],
    },
    "confirm": {
        "English": ["Confirm", "Cancel"],
        "Hindi": ["पक्का करें", "रद्द करें"],
        "Kannada": ["ಖಚಿತಪಡಿಸಿ", "ರದ್ದುಮಾಡಿ"],
        "Tamil": ["உறுதிசெய்", "ரத்துசெய்"],
    },
}

MATERIALS = {
    "Old clothes and textiles": {"Hindi": "पुराने कपड़े", "Kannada": "ಹಳೆಯ ಬಟ್ಟೆಗಳು", "Tamil": "பழைய துணிகள்"},
    "Plastics": {"Hindi": "प्लास्टिक", "Kannada": "ಪ್ಲಾಸ್ಟಿಕ್", "Tamil": "பிளாஸ்டிக்"},
    "Paper and cardboard": {"Hindi": "कागज़ और गत्ता", "Kannada": "ಕಾಗದ ಮತ್ತು ರಟ್ಟು", "Tamil": "காகிதம் மற்றும் அட்டை"},
    "Metals": {"Hindi": "धातु", "Kannada": "ಲೋಹಗಳು", "Tamil": "உலோகங்கள்"},
    "Glass bottles": {"Hindi": "काँच की बोतलें", "Kannada": "ಗಾಜಿನ ಬಾಟಲಿಗಳು", "Tamil": "கண்ணாடி பாட்டில்கள்"},
    "E-waste": {"Hindi": "ई-कचरा", "Kannada": "ಇ-ತ್ಯಾಜ್ಯ", "Tamil": "மின்னணுக் கழிவு"},
}


def lang_of(lang: str | None) -> str:
    return lang if lang in LANGS else "English"


def t(lang: str | None, key: str, **kw) -> str:
    texts = M[key]
    s = texts.get(lang_of(lang)) or texts["English"]
    return s.format(**kw) if kw else s


def opts(lang: str | None, key: str) -> list[str]:
    o = OPTIONS[key]
    return o.get(lang_of(lang)) or o["English"]


def material(lang: str | None, name: str) -> str:
    return MATERIALS.get(name, {}).get(lang_of(lang), name)


def choose(text: str, key_or_lists, lang: str | None) -> str | None:
    """Match a reply (a number, the shown label, or the English label) to the English option."""
    if isinstance(key_or_lists, str):
        english, shown = OPTIONS[key_or_lists]["English"], opts(lang, key_or_lists)
    else:
        english, shown = key_or_lists
    t_ = (text or "").strip()
    if t_.isdigit() and 1 <= int(t_) <= len(english):
        return english[int(t_) - 1]
    for i, label in enumerate(shown):
        if label.lower() == t_.lower():
            return english[i]
    for e in english:
        if e.lower() == t_.lower():
            return e
    return None


# ---------------------------------------------------------------- dates and times in each language

DAYS = {  # Monday first
    "Hindi": ["सोम", "मंगल", "बुध", "गुरु", "शुक्र", "शनि", "रवि"],
    "Kannada": ["ಸೋಮ", "ಮಂಗಳ", "ಬುಧ", "ಗುರು", "ಶುಕ್ರ", "ಶನಿ", "ಭಾನು"],
    "Tamil": ["திங்கள்", "செவ்வாய்", "புதன்", "வியாழன்", "வெள்ளி", "சனி", "ஞாயிறு"],
}
MONTHS = {
    "Hindi": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "Kannada": ["ಜನವರಿ", "ಫೆಬ್ರವರಿ", "ಮಾರ್ಚ್", "ಏಪ್ರಿಲ್", "ಮೇ", "ಜೂನ್", "ಜುಲೈ", "ಆಗಸ್ಟ್", "ಸೆಪ್ಟೆಂಬರ್", "ಅಕ್ಟೋಬರ್", "ನವೆಂಬರ್", "ಡಿಸೆಂಬರ್"],
    "Tamil": ["ஜனவரி", "பிப்ரவரி", "மார்ச்", "ஏப்ரல்", "மே", "ஜூன்", "ஜூலை", "ஆகஸ்ட்", "செப்டம்பர்", "அக்டோபர்", "நவம்பர்", "டிசம்பர்"],
}
# Part of the day, said before the time: morning (to 12), afternoon (to 4 pm), evening (to 8 pm), night.
PERIODS = {
    "Hindi": ["सुबह", "दोपहर", "शाम", "रात"],
    "Kannada": ["ಬೆಳಿಗ್ಗೆ", "ಮಧ್ಯಾಹ್ನ", "ಸಂಜೆ", "ರಾತ್ರಿ"],
    "Tamil": ["காலை", "மதியம்", "மாலை", "இரவு"],
}
OCLOCK = {"Hindi": " बजे", "Kannada": "", "Tamil": ""}


def _period(lang, hour):
    return PERIODS[lang][0 if hour < 12 else 1 if hour < 16 else 2 if hour < 20 else 3]


def _h12(hour):
    return hour % 12 or 12


def day_label(lang, d) -> str:
    """e.g. Mon 9 Nov, or सोम 9 नवंबर."""
    if lang not in DAYS:
        return f"{d.strftime('%a')} {d.day} {d.strftime('%b')}"
    return f"{DAYS[lang][d.weekday()]} {d.day} {MONTHS[lang][d.month - 1]}"


def when(lang, dt) -> str:
    """A date and time in the household's language, e.g. Mon 9 Nov, 10:30 AM or सोम 9 नवंबर, सुबह 10:30 बजे."""
    if not dt:
        return ""
    if lang not in DAYS:
        return f"{dt.strftime('%a')} {dt.day} {dt.strftime('%b')}, {_h12(dt.hour)}:{dt.minute:02d} {dt.strftime('%p')}"
    return f"{day_label(lang, dt)}, {_period(lang, dt.hour)} {_h12(dt.hour)}:{dt.minute:02d}{OCLOCK[lang]}"


def window_label(lang, start, end) -> str:
    """Just the time window, e.g. 10 AM–12 PM or सुबह 10–12 बजे."""
    if lang not in DAYS:
        a = f"{_h12(start)}" + ("" if (start < 12) == (end < 12) else (" AM" if start < 12 else " PM"))
        return f"{a}–{_h12(end)} {'AM' if end < 12 else 'PM'}"
    return f"{_period(lang, start)} {_h12(start)}–{_h12(end)}{OCLOCK[lang]}"


def slot_label(lang, d, start, end) -> str:
    """A pickup window, e.g. Mon 9 Nov, 10 AM–12 PM or सोम 9 नवंबर, सुबह 10–12 बजे."""
    if lang not in DAYS:
        a = f"{_h12(start)}" + ("" if (start < 12) == (end < 12) else (" AM" if start < 12 else " PM"))
        return f"{day_label(lang, d)}, {a}–{_h12(end)} {'AM' if end < 12 else 'PM'}"
    return f"{day_label(lang, d)}, {_period(lang, start)} {_h12(start)}–{_h12(end)}{OCLOCK[lang]}"