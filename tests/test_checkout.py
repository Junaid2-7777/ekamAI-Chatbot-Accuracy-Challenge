"""A changing basket is a quote. A paid order is historical evidence."""

import pytest

from evaluation.desk import Desk
from support.checkout import _decision
from support.evidence import Missing, number
from support.language import Limit


@pytest.mark.parametrize("at", ["gt", "ge"])
@pytest.mark.parametrize("op", ["gt", "ge", "eq", "le", "lt"])
@pytest.mark.parametrize("amount", [4, 5, 6])
def test_all_values_of_spend_range_agree(op, at, amount):
    spend = Limit(op, number(amount))
    threshold = Limit(at, number(5))
    # Every open region between adjacent integer cutoffs has a sample.
    values = {threshold.accepts(number(i) / 2) for i in range(18) if spend.accepts(number(i) / 2)}
    if len(values) > 1:
        with pytest.raises(Missing):
            _decision(spend, threshold)
    else:
        assert _decision(spend, threshold) in values


DDL = """
create table business_settings(currency_code text,as_of_reference timestamptz,timezone_name text,
     free_shipping_threshold numeric);
insert into business_settings values ('INR','2026-10-05T18:40Z','Asia/Kolkata',1300);
create table products(product_id text primary key,product_name text,unit_price numeric,active bool);
insert into products values ('G1','Marble Coaster',149.50,true),('G2','Ash Tray',305,true),
   ('G3','Copper Pan',635,true),('G4','White Box',15,false);
create table policy_faq(policy_id int primary key,topic text,rule_text text,exception_clause text,applies_from date,is_current bool);
insert into policy_faq values
   (1,'Shipping','Online orders of INR 1300 or more before discount qualify for free standard delivery.',
   'Remote islands always pay a flat INR 120 fee.','2026-10-06',true),
   (2,'Shipping','Orders below INR 1300 incur a flat shipping charge of INR 71 per order.',null,null,true),
   (3,'Shipping','Orders of INR 990 or more ship free.',null,'2026-10-07',true),
   (4,'Exchange policy','If the requested replacement is out of stock, exchange is denied and store credit is offered.',null,null,true),
   (5,'Returns','Unworn items may be returned within 11 days of delivery.',null,null,true),
   (6,'Personalised products','Personalised mugs cannot be returned once name printing has begun.',null,null,true);
"""


@pytest.mark.postgres
def test_one_quote_for_every_line_and_changed_rates(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("Agar main 3 Marble Coasters loon toh total kitna hoga?", "448.5")
    d.ask("Aur agar do le loon toh?", "299", same=True)
    d.ask("Shipping charge kitna lagega?", "299", "71", same=True)
    d.ask("Agar total 1301 hota toh?", "1301", "meets", same=True, avoid=["each", "149.5"])
    d.ask("If I buy 2 Marble Coasters, what is the total?", "299")
    d.ask("Add 2 Ash Trays also.", "coaster", "610", "909", same=True)
    d.ask("Is that enough for free delivery?", "909", "does not meet", "1300", "remote", "71", same=True)
    d.change("update products set unit_price=222 where product_id='G1'")
    d.ask("How much more to reach it?", "1054", "246", "before discount", same=True, avoid=("909",))
    d.ask("Plus one Copper Pan", "1689", "444", "635", same=True)
    d.ask("Delivery charge kitna lagega?", "1689", "meets", "remote", same=True)
    d.ask("Total with 10% GST?", "1689", "168.9", "1857.9", same=True)
    d.ask("And the final price?", "1857.9", same=True)
    d.ask("Total before tax?", "1689", avoid=("1857",), same=True)
    d.change("update products set active=false where product_id='G2'")
    d.deny("Combined total now?", same=True)
    d.deny("Add that to my cart", same=True)
    d.ask("What's the price for two Copper Pans?", "1270")
    d.deny("Add one White Box", same=True)
    d.deny("Add 2 Ash Trays and a Copper Pan", same=True)
    d.deny("Add 2 Blue Widgets", same=True)


@pytest.mark.postgres
def test_order_value_threshold_boundaries_and_conflicts(pg, client):
    d = Desk(pg, client, DDL)
    d.ask(
        "If my online order is exactly ₹1,300, is delivery free?",
        "meets",
        "remote",
        "before discount",
        avoid=("990",),
    )
    d.ask("What if the total was 1299.99?", "does not meet", "71", same=True)
    d.ask("How much more do I need?", "0.01 more", same=True)
    d.ask("My order comes to just over INR 1300, is shipping free?", "meets", "1300")
    d.deny("Does an order above ₹600 get free delivery?")
    d.deny("Is shipping free if my order is USD 1400?")
    d.change("""
    update policy_faq set rule_text='Free shipping for orders above 1300 INR.' where policy_id=1;
    """)
    d.ask("For an order of 1300 rupees, is shipping free?", "does not meet", "above")
    d.ask("For an order of 1300.01 rupees, is shipping free?", "meets", "above")
    d.change("update business_settings set free_shipping_threshold=1250")
    d.deny("Is shipping free if my order is INR 1275?")
    d.change(
        "update business_settings set free_shipping_threshold=1300; update policy_faq set is_current=false where policy_id=1"
    )
    d.ask("Free delivery for an order of INR 1400?", "meets", "1300")
    d.deny("Free delivery for an order of INR 1300?")


@pytest.mark.postgres
def test_personalisation_and_out_of_stock_exchange_policy(pg, client):
    d = Desk(pg, client, DDL)
    d.ask(
        "What happens if the item I want to exchange for is out of stock?",
        "exchange is denied",
        "credit",
        avoid=("unworn",),
    )
    d.ask(
        "I got a personalised mug with my name printed. Can I return it?",
        "cannot be returned",
        "printing",
        avoid=("unworn",),
    )
    d.deny("Can you return my personalised mug and send me a refund?")
