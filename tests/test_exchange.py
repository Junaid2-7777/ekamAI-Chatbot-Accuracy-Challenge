"""Past exchanges are tied to a purchased variant, not its replacement."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

DDL = """
create table business_settings(currency_code text);
insert into business_settings values ('INR');
create table product_variants(variant_id int primary key,variant_label text,colour_name text,effective_price numeric);
insert into product_variants values (1,'Oxford Shawl','Grey',1550),(2,'Cotton Shawl','Black',1950);
create table orders(order_ref text primary key,current_status text,shipping_charge numeric);
insert into orders values ('ORD-2042','fulfilled',0),('ORD-2043','fulfilled',40);
create table order_line_items(line_id int primary key,order_ref text references orders,
   variant_id int references product_variants,quantity int,unit_price numeric,line_status text);
insert into order_line_items values (1,'ORD-2042',1,1,1550,'delivered'),(2,'ORD-2042',2,1,1900,'delivered'),
    (3,'ORD-2043',1,1,1500,'pending');
create table exchange_requests(exchange_id text primary key,order_ref text references orders,
  original_variant_id int references product_variants,requested_variant_id int references product_variants,
  status text,reason_code text,store_credit_issued numeric,internal_note text);
insert into exchange_requests values
   ('EX-351','ORD-2042',1,2,'rejected','canary',0,'CANARY'),
   ('EX-352','ORD-2042',2,1,'pending','canary',0,'CANARY'),
   ('EX-353','ORD-2043',1,2,'approved','canary',1400,'CANARY');
create table support_policies(topic text,rule_text text);
insert into support_policies values ('Returns','Unopened shawls may be returned within 5 days of delivery.');
"""


def test_exchange_scope_and_duplicate_guard(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("What did I buy on order ORD-2042?", "grey", "black")
    d.ask("Was the shipping free for this?", "0", same=True)
    d.ask(
        "I tried to exchange the grey one, what happened?",
        "EX-351",
        "rejected",
        same=True,
        avoid=("pending", "approved", "1400"),
    )
    d.ask(
        "I tried to exchange the black one, what happened?",
        "EX-352",
        "pending",
        same=True,
        avoid=("rejected", "approved"),
    )
    d.ask("I tried exchanging the grey one. What happened with that?", "EX-351", "rejected", same=True)
    d.deny("I tried to exchange the shawl, what happened?", same=True)
    d.deny("I tried to exchange the grey one, what happened?")
    d.deny("Can you exchange my grey one now?")
    d.ask("What did I buy on order ORD-2042?", "grey")
    d.change("insert into exchange_requests values ('EX-354','ORD-2042',1,2,'approved',null,500,null)")
    d.deny("I tried to exchange the grey one, what happened?", same=True)
    d.deny("I tried to exchange the grey one for my friend, what happened?", same=True)


def test_fulfilled_is_not_enough_to_prove_delivery(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("What did I buy on order ORD-2042?", "black")
    d.ask("Was it delivered?", "yes", "2 lines", "delivered", same=True)
    d.ask("What did I buy on order ORD-2043?", "grey")
    d.ask("Was it delivered?", "fulfilled", "confirm delivery", avoid=("yes",), same=True)
    d.ask("Can I return a shawl if I opened it?", "does not meet", "unopened", "5 days")
