"""Public language equivalents for matching and action screening.

Only listed tokens are translated. Preserve other words and literal references
for later matching. In particular, do not transliterate unknown names.
"""

_HINDI = """
ka का
ki की
ke के
kis किस
kin किन
par पर
pe पे
ko को
liye लिए लिये
aur और
ya या
mein मे में
ho हो
hai है
hain हैं
hoon हूं हूँ
kya क्या
jahan जहाँ जहां
wahan वहाँ वहां
khulta खुलता
khulti खुलती
khulte खुलते
khulne खुलने
rehte रहते
naye नए नये
dusre दूसरे
dusri दूसरी
jinke जिनके
jisme जिसमें
jiska जिसका
jiske जिसके
jin जिन
jinhe जिन्हें
sab सब
unki उनकी
unme उनमें
dono दोनों
rahe रहे
karte करते
karta करता
karti करती
jab जब
lena लेना
leta लेता
leti लेती
loon लूं लूँ
lekar लेकर
banega बनेगा
banegi बनेगी
banta बनता
banti बनती
lagti लगती
lagte लगते
waise वैसे
main मैं
hum हम हमें हमको
maine मैंने मैने
hamne हमने
mera मेरा
mere मेरे
meri मेरी
mujhe मुझे
aap आप
aapke आपके
apna अपना
apni अपनी
apne अपने
aapka आपका
bhi भी
sakte सकते
sakta सकता
sakti सकती
please कृपया
kaun कौन
kaise कैसे
sa सा
si सी
koi कोई
kuch कुछ
aisa ऐसा
aise ऐसे
aisi ऐसी
andar अंदर अन्दर
yaani यानी
kahi कहीं
milakar मिलाकर
milake मिलाके
padega पड़ेगा पड़ेगा
padegi पड़ेगी पड़ेगी
buy खरीदूँ खरीदूं खरीदू खरीदना
jagah जगह
ispe इसपे
sirf सिर्फ सिर्फ़ केवल
hon हों
isse इससे
usse उससे
kisi किसी
us उस
usi उसी
uska उसका
uski उसकी
uske उसके
unka उनका
unke उनके
jinme जिनमें
jinki जिनकी
jo जो
ne ने
wo वो वह
ye ये यह
is इस
iska इसका
iski इसकी
isme इसमें
usme उसमें
inme इनमें
saath साथ
tak तक
paas पास
agar अगर
toh तो
remaining बचा बचे बाकी बची ख़ाली
all सारे सभी सारी सारा
most सबसे
cheapest सस्ता सस्ते सस्ती
kam कम
neeche नीचे
zyada ज्यादा ज़्यादा ज़्यादा
baad बाद
day दिन
hour घंटा घंटे घण्टे
min मिनट
month महीना महीने
week हफ्ते हफ़्ते
year साल
time समय वक़्त वक्त बजे
now अभी फिलहाल
oldest पुरानी पुराना
kitna कितनी कितना कितने
where कहां कहाँ किधर
when कब
price कीमत क़ीमत दाम
rupee रुपया
rs रुपये रुपए
bata बता
batao बताओ बताना बताइए बताइये
dikhao दिखाओ दिखाइए
mila मिला
mil मिल
milta मिलता
milega मिलेगा
milegi मिलेगी
milte मिलते
people लोग
nahi नहीं नही
na ना न
naya नया
nayi नई नयी
wala वाला
wale वाले
wali वाली
kiya किया
kiye किये किए
hui हुई
hua हुआ
hoga होगा
hogi होगी
hote होते
hota होता
hoti होती
raha रहा
rahi रही
gaya गया
gayi गई गयी
kar कर
karun करूं करूँ
karna करना
karni करनी
karne करने
karo करो
do दो
de दे
dena देना
dein दें
dijiye दीजिए
chahte चाहते
chahta चाहता
chahti चाहती
want चाहिए चाहिये
bina बिना
le ले
pehle पहले
pehli पहली
pehla पहला
dusra दूसरा
teesri तीसरी
teesra तीसरा
ghatane घटाने
jod जोड़ जोड
jodo जोड़ो जोडो
badal बदल
lagta लगता
lagega लगेगा
dost दोस्त
naam नाम
kisne किसने
kyun क्यों क्यूँ
hue हुए हुये
hone होने
the थे
kharida खरीदा खरीदी खरीदे
khol खोल
liya लिया
diya दिया
poora पूरा पूरी
khatam खत्म ख़त्म
khoya खोया
kho खो
pahunchega पहुंचेगा पहुँचेगा
jaye जाए
tum तुम
wapas वापस वापिस
paise पैसे
pay भुगतान
refund रिफंड
cancel रद्द कैंसल
order ऑर्डर आर्डर
booking बुकिंग
charge शुल्क
phone फोन फ़ोन
number नंबर नम्बर
customer ग्राहक
status स्थिति
total कुल
available उपलब्ध
open खुला
closed बंद
one एक
three तीन
four चार
five पांच पाँच
six छह
seven सात
eight आठ
nine नौ
ten दस
"""
EQUIVALENTS = {
    word: english
    for line in _HINDI.splitlines()
    if line
    for english, *words in [line.split()]
    for word in words
}

EQUIVALENTS.update(
    {
        "plz": "please",
        "pls": "please",
        "plse": "please",
        "kindly": "please",
        "btao": "batao",
        "bta": "bata",
        "bataiye": "batao",
        "bataye": "batao",
        "batana": "batao",
        "dikhaiye": "dikhao",
        "dikhaao": "dikhao",
        "kahaan": "where",
        "kaha": "where",
        "idhar": "here",
        "donon": "dono",
        "doosri": "dusri",
        "doosre": "dusre",
        "doosray": "dusre",
        "wahaan": "wahan",
        "nayee": "nayi",
        "rehati": "rehti",
        "rehate": "rehte",
        "unmein": "unme",
        "inmein": "inme",
        "usmein": "usme",
        "ismein": "isme",
        "jinmein": "jinme",
        "jismein": "jisme",
        "humein": "hum",
        "mujhko": "mujhe",
        "milaake": "milake",
        "lu": "loon",
        "lelu": "loon",
        "leluu": "loon",
        "leloon": "loon",
        "milke": "milake",
        "milaakar": "milakar",
        "khareedu": "buy",
        "kharidu": "buy",
        "kharidun": "buy",
        "khareedun": "buy",
        "kharidhu": "buy",
        "kharidna": "buy",
        "khareedna": "buy",
        "kharidne": "buying",
        "sare": "all",
        "saarey": "all",
        "waale": "wale",
        "waali": "wali",
        "waalaa": "wala",
        "mehngi": "costlier",
        "mehgi": "costlier",
        "mehangi": "costlier",
        "mahengi": "costlier",
        "sastaa": "cheapest",
        "sabsay": "most",
        "sabase": "most",
        "muje": "mujhe",
        "mujhey": "mujhe",
        "kyaaa": "kya",
        "kisine": "kisne",
        "kyu": "kyun",
        "khareeda": "kharida",
        "khareede": "kharida",
        "kharide": "kharida",
        "kharidi": "kharida",
        "kharidaa": "kharida",
        "resched": "reschedule",
        "pahuchega": "pahunchega",
        "pohochega": "pahunchega",
        "pohnchega": "pahunchega",
        "khatm": "khatam",
        "khtm": "khatam",
        "pehleh": "pehle",
        "phele": "pehle",
        "kyon": "kyun",
        "kyaa": "kya",
        "kyaah": "kya",
        "kaunsee": "which",
        "kaunsaa": "which",
        "koun": "kaun",
        "krna": "karna",
        "krni": "karni",
        "kro": "karo",
        "krdo": "karo",
        "kr": "kar",
        "chaiye": "want",
        "chahie": "want",
        "chahiyeh": "want",
        "nahiin": "nahi",
        "hainnn": "hain",
        "saare": "all",
        "saari": "all",
        "sabhi": "all",
        "ghanton": "hour",
        "ghantein": "hour",
        "kitney": "kitna",
        "kitnee": "kitna",
        "jyaada": "zyada",
        "avbl": "available",
        "avlble": "available",
        "availabe": "available",
        "avlblty": "availability",
        "availibility": "availability",
        "availbl": "available",
        "totl": "total",
        "pric": "price",
        "amnt": "amount",
        "amt": "amount",
        "tym": "time",
        "timng": "timing",
        "chrge": "charge",
        "chrg": "charge",
        "chrgs": "charges",
        "ordr": "order",
        "bkng": "booking",
        "refnd": "refund",
        "paymnt": "payment",
        "statuz": "status",
        "statsus": "status",
        "sttus": "status",
        "cancle": "cancel",
        "cancell": "cancel",
        "cancelation": "cancellation",
        "cancelltion": "cancellation",
        "cancelld": "cancelled",
        "delivry": "delivery",
        "delvery": "delivery",
        "shippng": "shipping",
        "discnt": "discount",
        "tmrw": "tomorrow",
        "tmr": "tomorrow",
        "tmrow": "tomorrow",
        "tday": "today",
    }
)
