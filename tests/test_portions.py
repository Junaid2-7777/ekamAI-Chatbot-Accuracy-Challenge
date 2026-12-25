"""Options with additive prices. Parent, portion, historical line and quantity are different."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_MENU = """
 create table restaurant_settings(currency_code text, timezone text, gst_rate_pct int);
 insert into restaurant_settings values ('INR','Asia/Kolkata',5);
 create table menu_items(item_id int primary key,item_name text,category text,base_price numeric,is_veg bool,
    is_available bool,spice_level int,description text);
 insert into menu_items values
   (1,'Garden Wrap','Lunch',90,true,true,2,'Beans and greens in a wrap'),
   (2,'Tuna Wrap','Lunch',110,false,true,3,'Tuna and house sauce'),
   (3,'Onion Crisps','Sides',70,true,true,1,'Toasted in the oven'),
   (4,'Pepper Puffs','Sides',40,true,false,4,'Crisp pastry'),
   (5,'Millet Pilaf','Lunch',90,true,true,2,'Steamed with herbs');
 create table item_variations(variation_id int primary key,item_id int references menu_items,
   variant_label text, extra_charge numeric,portion_size_g int,is_default boolean,is_active boolean);
 insert into item_variations values
    (11,1,'Two Pieces',0,180,true,true),(12,1,'Four Pieces',65,360,false,true),(13,1,'Six Pieces',130,540,false,false),
    (21,2,'Two Pieces',0,200,true,true),(22,2,'Four Pieces',95,400,false,true),
    (31,3,'Regular 150g',0,150,true,true),(32,3,'Sharing Box 500g',145,500,false,true),
    (33,3,'Bulk 1kg',350,1000,false,true);
"""


def test_option_scope(pg, client):
    d = Desk(pg, client, _MENU)
    d.ask("Tuna Wrap kitna spicy hota hai, aur ye veg hai kya?", "spice level", "3", "non-vegetarian")
    d.ask(
        "What is the weight and extra charge for the Onion Crisps sharing box?",
        "500 g",
        "145",
        "70",
        "215",
    )
    d.ask("And the bulk pack?", "1000 g", "350", "420", avoid=["500 g", "145"], same=True)
    d.ask(
        "Garden Wrap mein kitna pieces milta hai default mein aur price?",
        "Two Pieces",
        "90",
        "180 g",
        avoid=["Four"],
    )
    d.ask("Aur four pieces?", "155", "65", "360 g", same=True)
    d.ask("Is the six pieces option available?", "unavailable", same=True)
    d.deny("Can I get Garden Wrap in Eight Pieces?")
    d.deny("Do you sell the Onion Crisps 750g?")
    d.deny("Are the Garden Wraps halal?")
    d.deny("Which wraps are vegan?")
    d.deny("Which of the wraps are safe if I have a nut allergy?")
    d.ask("Is Millet Pilaf available?", "available", "90")
    d.ask("Pepper Puffs abhi order kar sakte hain?", "unavailable")
    d.ask("What are your available Sides?", "Onion Crisps", avoid=["Pepper Puffs", "Tuna"])
    d.ask("Sides category mein kaun sa item available nahi hai?", "Pepper Puffs", avoid=["Onion Crisps"])
    d.ask("Lunch category mein kaun sa item non-veg hai?", "Tuna Wrap", avoid=["Garden", "Millet"])
    d.ask("Which Lunch items are vegetarian?", "Garden", "Millet", avoid=["Tuna"])
    d.ask(
        "Sabse sasta Lunch item kaun sa hai aur uska price kya hai?",
        "Garden",
        "Millet",
        "90",
        avoid=["Tuna"],
    )
    d.ask(
        "Onion Crisps se mehnga aur 110 rupees se kam wale kaun se items available hain?",
        "Garden",
        "Millet",
        avoid=["Tuna", "Pepper"],
    )
    d.ask(
        "Which items are costlier than Onion Crisps and cost at most INR 110?",
        "Millet",
        "Garden",
        "Tuna",
        avoid=["Pepper"],
    )
    d.ask(
        "Which vegetarian item has the highest spice level?",
        "Garden",
        "Millet",
        avoid=["Tuna", "Pepper"],
    )
    d.ask("Which non-veg Lunch items cost below INR 130?", "Tuna Wrap", avoid=["Garden"])
    d.ask("Which of those is the cheapest?", "Tuna Wrap", avoid=["Garden"], same=True)
    d.change("update menu_items set base_price=142 where item_id=2")
    d.ask("What is the cheapest of those?", "No items", avoid=["Garden", "Tuna"], same=True)
    d.deny("Total of -2 Garden Wrap Four Pieces and one Millet Pilaf?")
    d.change("update menu_items set base_price=105 where item_id=1")
    d.ask("Cheapest vegetarian item for Lunch?", "Millet", "90", avoid=["Garden"])
    d.change("update item_variations set is_default=true where variation_id=12")
    d.deny("What is the default Garden Wrap price?")


def test_mixed_cart(pg, client):
    d = Desk(pg, client, _MENU)
    d.ask(
        "Agar main 3 Onion Crisps Regular 150g le aur 2 Garden Wrap Four Pieces lu toh total kitna banega before GST?",
        "210",
        "310",
        "520",
        avoid=["546"],
    )
    d.ask(
        "Total for two Garden Wrap Four Pieces and 1 Tuna Wrap Two Pieces including GST?",
        "310",
        "110",
        "21",
        "441",
    )
    d.ask("How much are 3 Millet Pilaf and two Onion Crisps Sharing Box 500g?", "270", "430", "700")
    d.ask(
        "Price of 2 Garden Wrap (Two Pieces each) and 3 Onion Crisps (Regular 150g)?",
        "180",
        "210",
        "390",
    )
    d.deny("Total for 2 Onion Crisps Regular 150g and 3 Pepper Puffs?")
    d.deny("Total for three Tuna Wrap and four Missing Dish?")
    d.deny("Price of 2 Garden Wrap Six Pieces and one Millet Pilaf?")
    d.deny("Place an order for two Garden Wrap and four Tuna Wrap")
    d.deny("Total for 2 Tuna Wrap Two Pieces and one Millet Pilaf after my discount?")
    d.change("update item_variations set extra_charge=105 where variation_id=12")
    d.ask(
        "Total for two Garden Wrap Four Pieces and 1 Tuna Wrap Two Pieces including GST?",
        "390",
        "110",
        "25",
        "525",
        avoid=["441"],
    )


def test_historical_order_changes(pg, client):
    d = Desk(
        pg,
        client,
        _MENU
        + """
        create table orders(order_id int primary key,order_code text unique,order_datetime timestamptz,
           pickup_scheduled_for timestamptz,pickup_completed_at timestamptz,status text,subtotal numeric,grand_total numeric);
        insert into orders values
           (90,'MX-20260722-9081','2026-07-22 08:50+05:30','2026-07-23 10:10+05:30','2026-07-23 10:13+05:30','completed',334,342.5),
           (91,'MX-20260722-9082','2026-07-22 09:23+05:30','2026-07-23 12:10+05:30',null,'ready_for_pickup',225,242);
        create table order_line_items(line_id int primary key,order_id int references orders,variation_id int references item_variations,
             quantity int,unit_price numeric,line_total numeric,special_instruction text);
        insert into order_line_items values
           (1,90,31,2,64,128,'CANARY'),(2,90,22,1,198,198,'CANARY'),(3,91,12,1,225,225,'CANARY');
    """,
    )
    d.ask(
        "Order MX-20260722-9081 me exactly kya kya items the aur pickup kab hua tha?",
        "Onion Crisps",
        "Regular",
        "128",
        "Tuna Wrap",
        "Four Pieces",
        "198",
        "10:13",
        "326",
        "334",
        "differs",
        "342.5",
        avoid=["10:23", "12:10"],
    )
    d.ask("And when did I order it?", "22 Jul 2026", "08:50", same=True)
    d.change("update menu_items set base_price=999 where item_id=3")
    d.ask("What items were in order MX-20260722-9081?", "128", "198", avoid=["999", "205", "CANARY"])
    d.ask(
        "Mera order MX-20260722-9082 abhi kis status pe hai?",
        "ready for pickup",
        "12:10",
        "no actual pickup",
    )
    d.deny("Can you mark the order as collected?", same=True)
    d.deny("Who collected my order MX-20260722-9081?")
    d.deny("What special instructions were supplied for order MX-20260722-9081?")
    d.deny("Mere dost ka order MX-20260722-9081 kab collect kiya?")
    d.change(
        "update orders set pickup_completed_at='2026-07-23 11:55+05:30',status='completed' where order_id=91"
    )
    d.ask("Order MX-20260722-9082 status?", "completed", "11:55")
