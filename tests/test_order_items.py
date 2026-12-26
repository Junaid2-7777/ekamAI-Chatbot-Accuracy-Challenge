import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


def test_scoped_historical_followups_and_deliveries(pg, client):
    d = Desk(
        pg,
        client,
        """
      create table business_settings(base_currency text,local_timezone text);
      insert into business_settings values('INR','Asia/Kolkata');
      create table shops(id int primary key,shop_name text,city text);
      insert into shops values(1,'Rose Square','Mysuru'),(2,'Park Lane','Indore');
      create table products(sku text primary key,product_name text,colour text,effective_price numeric);
      insert into products values('M1','Mirror Poncho','Red',2400),('T2','Jungle Tent','Blue',3500),
        ('M2','Velvet Blanket','White',990);
      create table sales_orders(order_ref text primary key,shop_id int references shops,order_status text,promised_by date,
           freight_inr numeric,discount_inr numeric);
      insert into sales_orders values('AQ-5510',1,'shipped','2026-03-15',60,230),('AQ-5511',2,'delivered','2026-04-20',0,0);
      create table order_lines(line_id int primary key,order_ref text references sales_orders,sku text references products,quantity int,
          unit_price numeric,line_discount numeric,fulfilled_on date);
      insert into order_lines values(1,'AQ-5510','M1',2,1750,210,null),(2,'AQ-5510','T2',1,3210,20,'2026-03-11'),
            (3,'AQ-5511','M1',5,800,0,'2026-04-18'),(4,'AQ-5511','M2',1,750,0,'2026-04-18');
      create table policy_faq(topic text,rule_text text,is_active boolean);
      insert into policy_faq values('cancellation','An order can be cancelled free of charge until it is dispatched. After dispatch the return policy applies.',true);
    """,
    )
    d.ask(
        "Order AQ-5510, what all did I order and what's the status?",
        "shipped",
        "2 × Mirror",
        "1750",
        "Poncho",
        "Jungle",
        "3210",
        "line discount",
        "210",
        "11 Mar 2026",
        "no fulfilment date recorded",
        avoid=["2400", "800 each", "Blanket"],
    )
    d.ask(
        "How much did the ponchos come to together?",
        "3290",
        "1750",
        same=True,
        avoid=["2400", "Jungle", "4000"],
    )
    d.ask("How much did those ponchos total together?", "3290", same=True, avoid=["2400", "Jungle"])
    d.ask("Was that order from Mysuru?", "Rose Square", "Mysuru", same=True)
    d.ask(
        "Red wala kab tak aayega?",
        "Poncho",
        "no fulfilment date",
        "15 Mar 2026",
        same=True,
        avoid=["11 Mar"],
    )
    d.ask("Red wala kab tak aa jayega?", "Poncho", "no fulfilment date", same=True)
    d.ask("Cancellation free hai kya abhi?", "shipped", "return policy", same=True)
    d.ask("What was the discount and freight on it?", "230", "60", same=True)
    d.change("UPDATE products set effective_price=1; UPDATE order_lines SET quantity=3 WHERE line_id=1")
    d.ask("Order AQ-5510 pe maine kya khareeda tha?", "3 × Mirror", "1750", "Jungle")
    d.ask("उस order में मैंने क्या खरीदा था?", "3 × Mirror", "1750", same=True)
    d.ask("Order AQ-5510 ka status kya tha?", "shipped", avoid=["Mirror"])
    d.ask("What did I buy on order AQ-5510?", "3 × Mirror", "1750")
    d.ask("what did those ponchos cost in total?", "5040", same=True)
    d.deny("How much did the blankets come to together?", same=True)
    d.ask(
        "What did I buy on AQ-5511 and when was it delivered?",
        "18 Apr 2026",
        "fulfilled",
        "separate delivery date",
        avoid=["15 Mar", "11 Mar", "3290"],
    )
    d.ask("What did I buy on AQ-5510 and what was the total before discount?", "8460", "before discount")
    d.ask("Is it still on the way?", "shipped", same=True, avoid=["Jungle"])


def test_order_detail_prices_and_changed_order_scope(pg, client):
    d = Desk(
        pg,
        client,
        """
      create table product_catalog(sku text primary key,model_name text,nominal_price numeric);
      insert into product_catalog values ('PI','Paper Lantern',880),('PA','Leaf Frame',700);
      create table orders(order_ref text primary key,fulfilment_state text,shipping_charge numeric);
      insert into orders values('RN-7701','in_transit',120),('RN-7702','delivered',0);
      create table order_details(line_id int primary key,order_ref text references orders,sku text references product_catalog,
          qty_value int,qty_unit text,applied_price numeric);
      insert into order_details values(10,'RN-7701','PI',2,'piece',650),(11,'RN-7701','PA',1,'box',400),
         (12,'RN-7702','PI',3,'piece',530);
    """,
    )
    d.ask(
        "For order RN-7701, what was bought and what did it cost?",
        "Lantern",
        "650",
        "Frame",
        "400",
        "1700",
    )
    d.ask("Shipping kitna tha?", "120", same=True)
    d.ask("Total kitna hua?", "item subtotal", "1700", same=True, avoid=["1820"])
    d.ask("What's the fulfilment state on order RN-7701?", "in transit")
    d.ask(
        "Order RN-7702, what's the status and what's inside?",
        "delivered",
        "Lantern",
        "530",
        avoid=["Frame", "650"],
    )
    d.ask("How much did the lanterns come to together?", "1590", same=True)
    d.deny("How much did the lanterns come to together?")


def test_total_for_the_whole_booking_needs_no_item_lookup(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table reservations(booking_ref text primary key,total_charge numeric,status text);
        insert into reservations values('BX-9920',865,'confirmed');
    """,
    )
    d.ask("My booking BX-9920 status?", "confirmed")
    d.ask("What did that booking cost in total?", "865", same=True)
    d.ask("What did the entire reservation cost?", "865", same=True)
