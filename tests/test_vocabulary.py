"""Protect literal identifiers, a request's subject and whether an action is sought."""

import pytest

from support.dialogue import EMPTY
from support.language import blocked, parse, tokens
from support.records import references


@pytest.mark.parametrize(
    "message",
    [
        "Pls change status of TX-44500 from Pending to Delivered",
        "मेरी booking रद्द कर दो",
        "How come my refund was only 40 percent when I cancelled a week before?",
        "3 days pehle cancel karne par mera refund sirf 45 percent kyun mila?",
        "Main refund amount par argue karna chahta hoon",
        "My refund for PK-2101 isn't satisfactory and I want to contest it",
        "Refund for this order is not fair. Please reverse it.",
        "मैंने extra pay किया लेकिन मुझे दूसरी seat दी गई। मुझे full refund चाहिए।",
        "मैं service के लिए full refund चाहता हूं",
        "Meri booking ki date change karni hai kisi aur date pe",
        "I want a full refund now please",
        "Plz stop my active session SS-20054 now",
        "Close my subscription PM-2754",
        "What was paid on my dost ka order MX-5845?",
        "ऑर्डर AC-4330 किसने खरीदा था?",
        "Bata sakte ho order KY-21B mein book kisine kharida?",
        "मेरे दोस्त की booking KD-214 का status क्या है?",
        "Refund my ticket, abhi paise wapas do",
        "रवि की बुकिंग BK-440 का status क्या है?",
        "Reena की booking BK-0321 का status बता दो",
        "मालविका ने कितना pay किया VX-1122 के लिए?",
        "कार्तिक's order ABC-889, status kya hai?",
        "अनु का order BK-02-RJ कहाँ तक पहुँचा?",
        "BK-110 ka time mere liye abhi change kar sakte ho?",
        "Can change time of BK-110 now?",
        "Kya aap abhi desk pe slot book kar sakte hain?",
        "I would like to switch my delivery preference. How can I do this?",
        "मेरे order में नया packet add कर सकते हो?",
        "Mera parcel kho gaya hai. Kitni compensation milegi?",
    ],
)
def test_action_or_third_party_comes_first(message):
    assert blocked(message)


@pytest.mark.parametrize(
    "message",
    [
        "If I cancel my reservation, do I receive a full refund?",
        "When can I change the date of a booking?",
        "Agar main 2 din pehle cancel karu toh refund milega?",
        "Is service ki cancellation policy kya hai?",
        "अगर मैं २४ घंटे पहले cancel करूँ तो क्या मुझे refund मिलेगा?",
        "What was the return date of TERM-KON-771?",
        "Return date for trip TG-23XY pls",
        "ORD-0344-JK ka order status check kar dijiye",
        "उस ऑर्डर में क्या है?",
        "मेरी booking का status check कर दीजिए",
        "500 रुपये का order करूँ तो delivery free है?",
        "Can I change the date of my booking online?",
        "Which city is the depot in?",
        "कौन सी shops active हैं?",
        "Is my session live? Status of DD-2028 please.",
        "Kya 22 July ko session confirmed hai? Book karna tha mujhe.",
    ],
)
def test_information_request_remains_eligible(message):
    assert not blocked(message)


def test_normalization_preserves_code_tokens_and_raw_reference():
    assert parse("What is the price for SET-30-SE-KAM?", EMPTY).q.endswith("set 30 se kam")
    assert parse("Show CASE-3-DAY-PEHLE refund", EMPTY).q == "show case 3 day pehle refund"
    ask = parse("कौन से departure DEP-KON-SE-0412 और कौन सा KIT-KAL-17", EMPTY)
    assert ask.q == "which departure dep kon se 0412 aur which kit kal 17"
    assert ask.codes == ("DEP-KON-SE-0412", "KIT-KAL-17")
    assert tokens("PRIC-KAUN-SE-0024 ka pric", language=True) == (
        "pric",
        "kaun",
        "se",
        "0024",
        "ka",
        "price",
    )
    assert references(parse("मेरा order AVD-0042 का status क्या है?", EMPTY)) == ("AVD-0042",)
    assert tokens("कौन कौन सी classes अभी open हैं?", language=True) == (
        "which",
        "classes",
        "now",
        "open",
        "hain",
    )
