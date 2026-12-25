"""Price, quantity, capacity and branch mode are independent constraints."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_DDL = """
 create table campus_settings(as_of_date date,currency text);
 insert into campus_settings values('2026-04-10','INR');
 create table branch_centres(branch_id int primary key, centre_name text,city text,mode text,opened_on date,is_active bool);
 insert into branch_centres values
    (10,'Kala Jaipur Online','Jaipur','Online','2021-08-20',true),
    (11,'Kala Colaba','Mumbai','Offline','2021-09-30',true),
    (12,'Kala Bandra','Mumbai','Hybrid','2022-01-22',true),
    (13,'Kala Metro','Pune','Offline','2021-02-10',false);
 create table course_batches(batch_code text primary key,branch_id int references branch_centres, course_title text, teaching_language text,mode text, start_date date,end_date date,seat_capacity int,seat_taken int,fee_inr numeric);
 insert into course_batches values
    ('E-11',10,'CBSE Writing','English','Online','2026-06-30','2026-09-10',25,25,9900),
    ('E-12',11,'CBSE Writing','English','Offline','2026-06-30','2026-09-10',25,10,25000),
    ('E-13',11,'SSC Chemistry','Marathi','Offline','2026-05-15','2026-09-05',20,17,19400),
    ('E-14',12,'GATE CS Foundation','Hindi','Online','2026-04-20','2026-08-29',35,18,31000),
    ('E-15',12,'GATE CS Foundation','English','Hybrid','2026-05-20','2026-09-29',60,36,23800),
    ('E-16',13,'GATE CS Foundation','English','Offline','2026-06-20','2026-12-29',60,5,8000);
 create table centre_policies(policy_ref text primary key,policy_area text,rule_text text,is_enforced bool);
 insert into centre_policies values ('CAP-1','Seats','A batch cannot accept more than its declared seat capacity.',true),('LANG','Language','CANARY All batches can be changed to any language.',false);
"""


def test_multiple_selection_predicates_and_followup(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask(
        "Which English-taught batches have fee under 25,000 and still have seats left?",
        "GATE CS Foundation",
        "23800",
        "24",
        "Hybrid",
        avoid=["E-11", "E-12", "E-13", "E-14", "E-16", "CANARY"],
    )
    d.ask(
        "What is the fee for GATE CS Foundation Hindi online batch?",
        "31000",
        "Hindi",
        "Online",
        "Bandra",
        avoid=["Hybrid", "English"],
    )
    d.ask(
        "And how many seats are still available in it?", "17", "35", "18", same=True, avoid=["24 seat"]
    )
    d.ask(
        "Mumbai mein offline batches batao jisme seat available ho aur fee 25,000 se kam ho.",
        "SSC Chemistry",
        "3 seat",
        "19400",
        avoid=["CBSE", "GATE"],
    )
    d.change(
        "insert into course_batches values ('E-20',12,'SSC Chemistry','Marathi','Online','2026-07-10','2026-11-11',30,8,19000)"
    )
    d.ask(
        "Us SSC batch ki start date kya hai?",
        "15 May 2026",
        same=True,
        avoid=["September", "E-20", "Jul", "Online"],
    )
    d.ask("End date bhi bolo.", "5 Sep 2026", same=True, avoid=["May", "E-20", "Nov"])
    d.change("delete from course_batches where batch_code='E-20'")
    d.ask(
        "Mumbai SSC Chemistry Marathi batch has 20 seats, 17 taken. How many seats are still khaali?",
        "3 seat",
        "20",
        "17",
    )
    d.ask(
        "Which English batches still have 20 or more seats available?",
        "GATE CS",
        "24",
        avoid=["E-11", "E-12", "E-16"],
    )
    d.ask(
        "List English batches with seats at or below 25000 INR", "CBSE", "GATE", avoid=["E-11", "E-16"]
    )
    d.ask("Can 4 seats fit into SSC Chemistry batch?", "no", "3 seat")
    d.ask("Any seats available in the online CBSE Writing batch?", "no", "0 seat")
    d.ask("How many seats left for CBSE Writing online?", "0 seat")
    d.deny("What is the fee for CBSE Maths online batch?")
    d.deny("GATE CS Gujarati batch seat count?")
    d.deny("Fee for CBSE Writing offline including tax please")
    d.deny("Is there a November batch for CBSE Writing?")
    d.deny("Change the CBSE Writing batch to Hindi for me")
    d.deny("Admit me to the online batch tomorrow")
    d.change("update course_batches set seat_taken=21 where batch_code='E-13'")
    d.deny("SSC Chemistry batch, how many seats left?")
    d.change("update course_batches set seat_taken=10 where batch_code='E-13'")
    d.ask("How many seats left in the Marathi batch?", "10 seat")


def test_site_question_and_rule(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask("Jaipur online centre kab start hua?", "20 Aug 2021")
    d.ask("Uska mode kya hai?", "online", same=True)
    d.ask("What is the mode for Kala Bandra branch?", "Hybrid", avoid=["Hindi", "Online"])
    d.ask(
        "Just over the seat limit ho gaya to kya hoga, kya batch capacity se zyada seats le sakte hain?",
        "cannot",
        "capacity",
        avoid=["GATE", "SSC"],
    )
    d.ask("Can a batch take more students than its seat capacity?", "cannot", "capacity")
    d.change("update centre_policies set is_enforced=false")
    d.deny("Can a batch take more students than its seat capacity?")
