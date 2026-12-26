"""Only a reconciled schedule can establish what is paid and what is left."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_DDL = """
 create table terms_settings(currency_code text,as_of_date date);
 insert into terms_settings values('INR','2025-09-15');
 create table course_batches(batch_code text primary key,course_title text,teaching_language text, start_date date,end_date date,fee_inr numeric);
 insert into course_batches values ('CMP-04','Design Diploma','Tamil','2025-09-30','2026-03-10',34000),('CMP-07','Design Diploma','Malayalam','2025-09-15','2026-02-02',35000);
 create table enrolment_orders(order_ref text primary key,batch_code text references course_batches,
 student_ref text,booked_on date,enrolment_status text,fee_quoted numeric,discount_inr numeric,amount_payable numeric,referral_code text,transferred_from text);
 insert into enrolment_orders values
 ('FO-2025-7703','CMP-04','ST-000','2025-09-01','Confirmed',34000,2000,32000,'PROMO-555',null),
 ('FO-2025-7767','CMP-07','ST-200','2025-08-19','Confirmed',35000,0,35000,'PROMO-377',null),
 ('FO-2025-5588','CMP-04','ST-222','2025-09-03','Cancelled',34000,0,0,null,'FO-2025-7703');
 create table instalment_plans(plan_ref text primary key,order_ref text references enrolment_orders,
     instalment_no int, due_date date, planned_amount numeric,paid_amount numeric,paid_on date,plan_state text);
 insert into instalment_plans values
 ('RL-303','FO-2025-7703',3,'2025-11-01',10000,0,null,'Pending'),
 ('RL-302','FO-2025-7703',2,'2025-10-01',10000,3400,'2025-09-10','Part Paid'),
 ('RL-301','FO-2025-7703',1,'2025-09-01',12000,12000,'2025-09-01','Paid'),
 ('RL-401','FO-2025-7767',1,'2025-08-20',15000,15000,'2025-08-19','Paid'),
 ('RL-402','FO-2025-7767',2,'2025-09-20',10000,0,null,'Pending'),
 ('RL-403','FO-2025-7767',3,'2025-10-20',10000,0,null,'Pending');
 create table centre_policies (policy_ref text primary key,policy_area text,rule_text text,is_enforced boolean);
 insert into centre_policies values('R-1','Payment','Instalments are allowed only for confirmed enrolments.',true);
"""


def test_partial_amounts_and_followups(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask(
        "For order FO-2025-7703 how much have I actually paid so far, and what is still pending?",
        "32000",
        "15400",
        "16600",
        "3400",
        "6600",
        avoid=["20000", "35000", "ST-000", "PROMO", "canary"],
    )
    d.ask("Pehli instalment pay ho gayi?", "12000", "1 Sep", "paid", same=True)
    d.ask("Is my 2nd installment paid?", "partly paid", "3400", "10 Sep", "6600", same=True)
    d.ask("How much was paid on it?", "3400", "6600", same=True, avoid=["15400"])
    d.ask("Third instalment due date?", "10000", "1 Nov", "unpaid", same=True)
    d.ask(
        "My order FO-2025-7767 — what batch and how much did I pay?",
        "Design Diploma",
        "Malayalam",
        "CMP-07",
        "15000",
        "35000",
        "20000",
        avoid=["Tamil", "34000"],
    )
    d.ask(
        "Mera order FO-2025-7767 tha. Kaunsa batch tha aur maine kitna pay kiya?",
        "Malayalam",
        "15000",
        "20000",
        avoid=["Tamil"],
    )
    d.ask("Kitna discount mila tha?", "discount", "0", same=True)
    d.ask("First instalment kab due thi?", "20 Aug", "19 Aug", "15000", same=True)
    d.ask(
        "Mera order FO-2025-7703 hai. Fee 34,000, discount 2,000. Teen instalments hain — pehla 12,000, baaki do 10,000 each. Total kitna payable hai?",
        "32000",
        "2000",
        "12000",
        "10000",
    )
    d.ask("Pehli instalment pay ho gayi?", "paid", "12000", "1 Sep", same=True)
    d.ask("Abhi kitna pending hai?", "16600", "15400", same=True)
    d.change("update instalment_plans set paid_amount=3900 where plan_ref='RL-302'")
    d.ask(
        "What is the outstanding balance now?",
        "15900",
        "16100",
        "6100",
        same=True,
        avoid=["16600", "3400"],
    )
    d.deny("How much did my friend pay on order FO-2025-7703?")
    d.deny("Which student is on order FO-2025-7703?")
    d.deny("What's my referral code for order FO-2025-7703?")
    d.deny("Is order PROMO-555 confirmed?")
    d.deny("What is the status of order ST-000?")
    d.deny("Reschedule the next instalment on FO-2025-7703")
    d.deny("What if I pay the first instalment late for order FO-2025-7767?")
    d.deny("Is my fourth installment paid for FO-2025-7767?")
    d.deny("How much interest on instalments on order FO-2025-7767?")
    d.deny("When will I be charged the first instalment on order FO-2025-7703?")
    d.deny("How much did I pay on order FO-2025-5588?")
    d.deny("How much do I still owe on order FO-2025-7768?")


def test_strict_reconciliation(pg, client):
    d = Desk(pg, client, _DDL)
    q = "What's the remaining balance on order FO-2025-7703?"
    d.ask(q, "16600")
    d.change("update enrolment_orders set enrolment_status = 'Cancelled' where order_ref='FO-2025-7703'")
    d.deny(q)
    d.change("update enrolment_orders set enrolment_status = 'Confirmed' where order_ref='FO-2025-7703'")
    d.change("update instalment_plans set paid_amount=4000,plan_state='Paid' where plan_ref='RL-302'")
    d.deny(q)
    d.change("update instalment_plans set plan_state='Partial',instalment_no=1 where plan_ref='RL-302'")
    d.deny(q)
    d.change("update instalment_plans set instalment_no=2,paid_amount=12000 where plan_ref='RL-302'")
    d.deny(q)
    d.change("update instalment_plans set paid_amount=4000 where plan_ref='RL-302'")
    d.ask(q, "16000", avoid=["16600"])
    d.change("update enrolment_orders set amount_payable=36000 where order_ref='FO-2025-7703'")
    d.deny(q)
    d.change(
        "update enrolment_orders set amount_payable=32000 where order_ref='FO-2025-7703'; delete from instalment_plans where plan_ref='RL-303'"
    )
    d.deny(q)
    d.ask("Which installment is paid on order FO-2025-7767?", "15000", "19 Aug", "paid")


def test_numbered_exact_keys_need_independent_reconciliation(pg, client):
    d = Desk(
        pg,
        client,
        _DDL.replace(" references enrolment_orders", "")
        + """
        create table referral_credits(credit_ref text primary key, order_ref text, credit_inr numeric, credited_on date);
        insert into referral_credits values ('CR-801','FO-2025-7703',214,'2025-09-10');
        create table reward_ledger(entry_id text primary key,order_ref text,points_earned numeric,balance_after numeric);
        insert into reward_ledger values('RW-57','FO-2025-7703',414,702);
        """,
    )
    d.ask("How much is pending on order FO-2025-7703?", "16600", "15400", avoid=["214", "414", "702"])
    d.ask("First instalment kab due thi?", "1 Sep", "12000", same=True)
    d.deny("First instalment kab due thi?")
    d.deny("Pehli instalment pay ho gayi?")
    d.change("delete from instalment_plans where plan_ref='RL-303'")
    d.deny("How much have I paid on order FO-2025-7703?")
    d.deny("First instalment due for order FO-2025-7703?")
    d.change(
        "insert into instalment_plans values ('RH-33','FO-2025-7703',3,'2025-11-01',30000,0,null,'Pending')"
    )
    d.deny("How much do I owe for order FO-2025-7703?")
